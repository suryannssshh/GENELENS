"""GeneLens FastAPI website and analysis endpoints."""

from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictBool
from .analysis import analyze, parse_fasta
from .security import PublicGuard
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse

app = FastAPI(
    docs_url=None,
    redoc_url=None,
    title="GeneLens",
    version="0.6.0",
    description="Research-use DNA analysis API",
)
app.add_middleware(PublicGuard)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse(
        {"detail": "Invalid request or input exceeds allowed limits."}, status_code=422
    )


@app.exception_handler(StarletteHTTPException)
async def public_http_error(request, exc):
    # Parsing failures may carry input taken from multipart field names.
    if exc.status_code == 400:
        return JSONResponse({"detail": "Malformed request."}, status_code=400)
    return JSONResponse(
        {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers
    )


STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class SequenceInput(BaseModel):
    sequence: str = Field(..., max_length=20000)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/about", include_in_schema=False)
def about():
    return FileResponse(STATIC / "about.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "0.6.0"}


@app.post("/api/analyze")
def analyze_sequence(payload: SequenceInput):
    try:
        return analyze(payload.sequence)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid input. Check the sequence, file format and length limits.",
        ) from exc


@app.post("/api/fasta/analyze")
async def analyze_fasta(file: UploadFile = File(...)):
    data = await file.read()  # PublicGuard bounds the entire multipart request.
    try:
        content = data.decode("utf-8")
    except UnicodeError as exc:
        raise HTTPException(
            status_code=422, detail="FASTA file must be UTF-8 text."
        ) from exc
    try:
        records = parse_fasta(content, max_records=10)
        if sum(len(seq) for _, seq in records) > 20000:
            raise ValueError("Maximum 20,000 total bases.")
        return {
            "filename": file.filename,
            "total_records": len(records),
            "records": [{"name": name, **analyze(seq)} for name, seq in records],
        }
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid input. Check the sequence, file format and length limits.",
        ) from exc


from .compare import compare


class CompareInput(BaseModel):
    reference: str = Field(..., max_length=10000)
    query: str = Field(..., max_length=10000)


@app.post("/api/compare")
def compare_sequences(payload: CompareInput):
    try:
        return compare(payload.reference, payload.query)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid input. Check the sequence, file format and length limits.",
        ) from exc


from .research import search_genes, reference, protein, gc_windows
from urllib.error import URLError
from fastapi import Query, Path as PathParam


@app.get("/api/genes")
def genes(q: str = Query(..., min_length=2, max_length=200)):
    try:
        return {"results": search_genes(q)}
    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        raise HTTPException(502, "NCBI lookup unavailable; try again later.") from exc


@app.get("/api/reference")
def get_reference(accession: str = Query(..., max_length=60)):
    try:
        return reference(accession)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(502, "NCBI retrieval unavailable.") from exc


@app.post("/api/protein")
def get_protein(payload: SequenceInput):
    try:
        return protein(payload.sequence)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc


@app.post("/api/gc-profile")
def get_gc_profile(payload: SequenceInput, window: int = Query(50, ge=10, le=1000)):
    try:
        return {"windows": gc_windows(payload.sequence, window)}
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc


from .research import publications


@app.get("/api/publications")
def literature(q: str = Query(..., min_length=2, max_length=200)):
    try:
        return {"results": publications(q)}
    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        raise HTTPException(502, "PubMed lookup unavailable; try again later.") from exc


from .advanced import blast_submit, blast_status, variants, structure, validate_blast
from defusedxml.ElementTree import ParseError
from defusedxml.common import DefusedXmlException
from threading import Lock
from time import monotonic

_blast_lock = Lock()
_last_submit = float("-inf")
_poll_times = {}


class BlastInput(BaseModel):
    sequence: str = Field(..., max_length=10000)
    consent: StrictBool = False


@app.post("/api/blast")
def submit_blast(payload: BlastInput):
    global _last_submit
    if not payload.consent:
        raise HTTPException(422, "Consent to send sequence to NCBI is required.")
    try:
        validate_blast(payload.sequence)
    except ValueError as exc:
        raise HTTPException(422, "Use 30–5000 unambiguous DNA bases.") from exc
    with _blast_lock:
        now = monotonic()
        if now - _last_submit < 10:
            raise HTTPException(
                429, "Wait 10 seconds before submitting another search."
            )
        _last_submit = now
    try:
        return blast_submit(payload.sequence)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc
    except (URLError, TimeoutError, RuntimeError) as exc:
        raise HTTPException(502, "NCBI BLAST submission unavailable.") from exc


@app.get("/api/blast/{rid}")
def check_blast(rid: str = PathParam(pattern=r"^[A-Z0-9-]{5,40}$")):
    with _blast_lock:
        now = monotonic()
        for key in list(_poll_times):
            if now - _poll_times[key] > 86400:
                del _poll_times[key]
        if now - _poll_times.get(rid, -1000) < 60:
            raise HTTPException(429, "Poll each BLAST request at most once per minute.")
        if rid not in _poll_times and len(_poll_times) >= 10000:
            raise HTTPException(503, "Too many active searches.")
        _poll_times[rid] = now
    try:
        return blast_status(rid)
    except (URLError, TimeoutError, ParseError, DefusedXmlException, ValueError) as exc:
        raise HTTPException(502, "NCBI BLAST results unavailable.") from exc


@app.get("/api/variants")
def get_variants(q: str = Query(..., min_length=2, max_length=200)):
    try:
        return {"results": variants(q)}
    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        raise HTTPException(502, "ClinVar unavailable.") from exc


@app.get("/api/structure/{pdb}")
def get_structure(pdb: str):
    try:
        return structure(pdb)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc
    except (URLError, TimeoutError, KeyError) as exc:
        raise HTTPException(502, "PDB entry unavailable.") from exc


from .unified import profile, paired, structure_matches


class UnifiedInput(BaseModel):
    sequence: str = Field(..., max_length=20000)
    other: str | None = Field(None, max_length=20000)
    consent: StrictBool = False


@app.post("/api/workspace")
def workspace(payload: UnifiedInput):
    try:
        return (
            paired(payload.sequence, payload.other)
            if payload.other is not None
            else {"profiles": [profile(payload.sequence)]}
        )
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc


@app.post("/api/structure-matches")
def match_structures(payload: UnifiedInput):
    if not payload.consent:
        raise HTTPException(422, "External RCSB lookup consent required.")
    try:
        return structure_matches(payload.sequence)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc
    except (URLError, TimeoutError, RuntimeError, KeyError) as exc:
        raise HTTPException(502, "Experimental structure lookup unavailable.") from exc


from .unified import linked_variants, structure_difference


class LinkedInput(BaseModel):
    sequence: str = Field(..., max_length=20000)
    accession: str = Field(..., max_length=60)
    start: int = Field(..., ge=1, le=2_147_483_647)
    consent: StrictBool = False


@app.post("/api/linked-variants")
def linked(payload: LinkedInput):
    if not payload.consent:
        raise HTTPException(422, "External lookup consent required.")
    try:
        return linked_variants(payload.sequence, payload.accession, payload.start)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc
    except (URLError, TimeoutError, KeyError) as exc:
        raise HTTPException(502, "Reference evidence unavailable.") from exc


class StructurePair(BaseModel):
    a: str = Field(..., max_length=3000000)
    b: str = Field(..., max_length=3000000)


@app.post("/api/structure-difference")
def compare_structure(payload: StructurePair):
    try:
        return structure_difference(payload.a, payload.b)
    except ValueError as exc:
        raise HTTPException(
            422, "Invalid input. Check the requested format and limits."
        ) from exc
