# GeneLens v0.2

An open-source, research-oriented DNA sequence analysis starter platform.

## Working features
- Browser interface and FastAPI JSON API
- FASTA upload with multiple records
- IUPAC DNA validation (ACGT plus ambiguity symbols)
- Nucleotide counts and GC percentage (ambiguous bases excluded)
- Reverse complement and DNA-to-RNA transcription
- Six-frame translation using the standard nuclear genetic code
- Basic ATG-to-stop ORF candidate scan on both strands
- Unit tests and Docker setup

## Not implemented yet
NCBI/Ensembl/UniProt retrieval, BLAST, MAFFT, production-grade variant annotation,
protein property analysis, user accounts, persistent projects, cloud storage,
background workers, and clinical interpretation. These are roadmap items, not current features.

## Run locally
Python 3.10+:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn genelens.main:app --reload
```
Open http://127.0.0.1:8000

Run tests: `pytest`

## Docker
`docker compose up --build` then open http://localhost:8000.

## API
- `GET /api/health`
- `POST /api/analyze` JSON: `{"sequence":"ATGGCTTAA"}`
- `POST /api/fasta/analyze` multipart file upload

## Scientific scope
GeneLens analyzes sequence text supplied by the user. It does not extract DNA,
verify sample identity, diagnose disease, or infer clinical significance.
See `docs/SCIENTIFIC_NOTES.md`.

## License
MIT. See LICENSE.
