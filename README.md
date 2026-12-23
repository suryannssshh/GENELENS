# GeneLens — DNA Sequence Analyzer

GeneLens is a small, open-source Python project for learning and performing a few
basic operations on DNA sequences. It is designed as an approachable starting point
for students exploring biotechnology, bioinformatics, and Python.

> **Scope:** GeneLens is an educational utility. It is not intended for clinical,
> diagnostic, medical, or research-grade conclusions.

## Features

- Validate and normalize DNA sequences (A, C, G, T).
- Calculate GC content as a percentage.
- Generate a reverse complement.
- Transcribe a DNA coding-strand sequence to RNA (T → U).
- Translate a sequence from its first base using the standard genetic code.
- Provide a JSON command-line output.
- Run a small automated test suite using Python's built-in `unittest`.

## Requirements

- Python 3.9 or newer
- No third-party dependencies

## Quick start

Clone the repository, then run from its root directory:

```bash
python -m genelens --sequence ATGGCTTAA
```

You can also provide a text file containing one sequence:

```bash
python -m genelens --file sequence.txt
```

To stop protein translation at the first stop codon:

```bash
python -m genelens --sequence ATGGCTTAA --stop-at-stop
```

## Example output

For `ATGGCTTAA`, GeneLens reports the sequence length, GC percentage,
reverse complement, RNA transcript, and translated amino-acid sequence.

## Use as a Python library

```python
from genelens import gc_content, reverse_complement, transcribe, translate

sequence = "ATGGCTTAA"

print(gc_content(sequence))
print(reverse_complement(sequence))
print(transcribe(sequence))
print(translate(sequence))
```

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Current limitations

- Only unambiguous DNA bases A, C, G, and T are accepted.
- Translation begins at the first base; reading-frame detection is not performed.
- An incomplete final codon is ignored.
- Translation uses the standard genetic code.
- FASTA headers and multi-record FASTA files are not parsed yet.

These are possible areas for future contributions.

## Contributing

Bug reports, tests, documentation improvements, and feature proposals are welcome.
Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

MIT. See [LICENSE](LICENSE).
