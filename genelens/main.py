"""GeneLens FastAPI website and analysis endpoints."""
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .analysis import analyze, parse_fasta

app = FastAPI(title="GeneLens", version="0.2.0", description="Research-use DNA analysis API")
STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

class SequenceInput(BaseModel):
    sequence: str = Field(..., max_length=1_100_000)

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")

@app.get("/api/health")
def health():
    return {"status":"ok", "version":"0.2.0"}

@app.post("/api/analyze")
def analyze_sequence(payload: SequenceInput):
    try:
        return analyze(payload.sequence)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/api/fasta/analyze")
async def analyze_fasta(file: UploadFile = File(...)):
    data = await file.read(2_000_001)
    if len(data) > 2_000_000:
        raise HTTPException(status_code=413, detail="File must be 2 MB or smaller.")
    try:
        content = data.decode("utf-8")
    except UnicodeError as exc:
        raise HTTPException(status_code=422, detail="FASTA file must be UTF-8 text.") from exc
    try:
        records = parse_fasta(content)
        return {"filename":file.filename, "total_records":len(records),
                "records":[{"name":name, **analyze(seq)} for name,seq in records]}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

from .compare import compare

class CompareInput(BaseModel):
    reference: str = Field(..., max_length=10000)
    query: str = Field(..., max_length=10000)

@app.post("/api/compare")
def compare_sequences(payload: CompareInput):
    try:
        return compare(payload.reference,payload.query)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
