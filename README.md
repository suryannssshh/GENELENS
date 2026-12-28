# GeneLens v0.6 research beta

[Open the free beta](https://genelens-v02.onrender.com/) · [Security and privacy](SECURITY.md) · [Scientific notes](docs/SCIENTIFIC_NOTES.md)

Use public examples only. Never submit patient information, private DNA, identifying file names or confidential data. GeneLens provides educational results. It cannot diagnose disease or determine a sample's identity or structure.

## Try it

1. Select **Analyze DNA** or **Compare DNA**, then **Try public ubiquitin example**. This synthetic example encodes a public ubiquitin sequence.
2. Leave external search unchecked to run the calculations on the GeneLens server. The server receives the input. Each sample has its own base profile, reading frames and candidate protein. A pair also produces a global alignment and a visual map of differences.
3. For public data only, consent to optional searches before running. BLAST receives DNA and RCSB searches the candidate protein. A 3D reference is shown only for a returned experimental match with usable chain coordinates. Similarity does not establish identity. Input edits clear previous results and reset consent.
4. Download reports only to a trusted device. The file includes your sequence and any results available at download time.

Single analysis accepts up to 5,000 bases. Comparison accepts 2,000 unambiguous bases per sequence. A candidate needs at least 25 residues for structure search. The ORF scan uses the standard genetic code and gives priority to complete ATG-to-stop ORFs. The alignment counts identical columns over all alignment columns including gaps. ClinVar records describe known changes in an exact reference interval. A record does not demonstrate a variant in the sample.

## Local development

Use Python 3.12 for parity with the hosted beta. The viewer setup verifies the pinned npm archive and script without running npm install scripts.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/prepare_viewer.py
python -m pytest -q
python -m uvicorn genelens.main:app --no-access-log --no-server-header
```

Open http://127.0.0.1:8000. The Docker build uses the hashed Linux x86-64 Python 3.12 lock. Run `docker compose up --build` on that platform. The API schema is at `/openapi.json`. Interactive docs that load third-party scripts are disabled.

## API overview

| Routes under /api | Data flow |
| --- | --- |
| GET health | Service readiness and version |
| POST analyze, fasta/analyze, compare, workspace, protein, gc-profile, structure-difference | Server calculations with no provider requests |
| GET genes, reference, publications, variants, structure/{pdb} | Sends public search terms or identifiers to NCBI or RCSB |
| POST blast, linked-variants, structure-matches | Requires literal JSON `"consent": true` for external research |
| GET blast/{rid} | Retrieves the referenced NCBI job. Treat identifiers as sensitive. |

For a local comparison, POST `{"sequence":"ATGGCTTAA","other":"ATGGTTTAA"}` as JSON to `/api/workspace`. The candidate proteins are MA and MV. See [SECURITY.md](SECURITY.md) for limits, operations and verification. The MIT license covers GeneLens. 3Dmol.js has separate notices served at `/static/3dmol-license.txt`.
