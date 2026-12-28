"""Give each test a fresh middleware instance, including real rate limits."""
import pytest
from genelens.main import app


@pytest.fixture(autouse=True)
def isolated_guard(monkeypatch):
    monkeypatch.setattr(app, "middleware_stack", None)
