# Contributing

Open an issue before substantial changes. Keep pull requests focused, add tests for algorithmic
changes, and document assumptions and coordinate conventions. Do not claim unimplemented
features are available.

```bash
pip install -e ".[dev]"
pytest
uvicorn genelens.main:app --reload
```

For scientific algorithms, include a trusted reference or independently verified expected result.
