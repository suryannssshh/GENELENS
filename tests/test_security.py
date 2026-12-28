from fastapi.testclient import TestClient
from genelens.main import app


def test_headers_and_privacy():
    c = TestClient(app)
    r = c.get("/")
    assert r.headers["x-frame-options"] == "DENY"
    assert "object-src 'none'" in r.headers["content-security-policy"]
    r = c.post("/api/workspace", json={"sequence": {"private": "DO_NOT_ECHO"}})
    assert r.status_code == 422
    assert "DO_NOT_ECHO" not in r.text
    assert r.headers["cache-control"] == "no-store"


def test_body_limit_and_consent():
    c = TestClient(app)
    assert c.post("/api/workspace", content=b"x" * 100001).status_code == 413
    assert (
        c.post("/api/structure-matches", json={"sequence": "ATGTAA"}).status_code == 422
    )
    assert c.post("/api/blast", json={"sequence": "ATGTAA"}).status_code == 422


def test_outbound_allowlist():
    import pytest
    from urllib.error import URLError
    from genelens.network import validate

    validate("https://data.rcsb.org/rest/v1/core/entry/1CRN")
    for url in (
        "file:///etc/passwd",
        "http://data.rcsb.org/",
        "https://localhost/",
        "https://data.rcsb.org.evil.example/",
        "https://user@data.rcsb.org/",
    ):
        with pytest.raises(URLError):
            validate(url)


def test_xml_entities_denied():
    import pytest
    from defusedxml.common import EntitiesForbidden
    from genelens.advanced import ET

    with pytest.raises(EntitiesForbidden):
        ET.fromstring('<!DOCTYPE x [<!ENTITY a "test">]><x>&a;</x>')


import asyncio
from unittest.mock import patch
import pytest
from starlette.responses import Response
from genelens import main, security
from genelens.security import PublicGuard


@pytest.mark.parametrize(
    "path", ["/api/structure-matches", "/api/linked-variants", "/api/blast"]
)
@pytest.mark.parametrize("consent", ["yes", "true", 1, False])
def test_external_consent_is_literal_boolean(path, consent):
    with (
        patch("genelens.main.structure_matches") as matches,
        patch("genelens.main.linked_variants") as linked,
        patch("genelens.main.blast_submit") as blast,
    ):
        r = TestClient(app).post(
            path,
            json={
                "sequence": "A" * 40,
                "consent": consent,
                "accession": "NC_000001.11",
                "start": 1,
            },
        )
    assert r.status_code == 422
    assert not any(fn.called for fn in (matches, linked, blast))


def test_no_input_or_exception_in_error(caplog):
    c = TestClient(app)
    for error, code in [(ValueError, 422), (RuntimeError, 502), (ArithmeticError, 500)]:
        with patch(
            "genelens.main.structure_matches", side_effect=error("REDACTION_MARKER")
        ):
            r = c.post(
                "/api/structure-matches", json={"sequence": "ACGT", "consent": True}
            )
        assert r.status_code == code
        assert "REDACTION_MARKER" not in r.text + caplog.text
        assert r.headers["cache-control"] == "no-store"
        assert r.headers["x-frame-options"] == "DENY"


def test_invalid_search_requests_do_not_consume_blast_slots(monkeypatch):
    monkeypatch.setattr(main, "_poll_times", {})
    monkeypatch.setattr(main, "_last_submit", float("-inf"))
    c = TestClient(app)
    assert c.get("/api/blast/invalid").status_code == 422
    assert main._poll_times == {}
    assert (
        c.post("/api/blast", json={"sequence": "ACGT", "consent": True}).status_code
        == 422
    )
    assert main._last_submit == float("-inf")


def test_invalid_coordinates():
    def atom(x):
        return f"ATOM      1  CA  ALA A   1    {x:8}{0:8.3f}{0:8.3f}\n"

    sample = atom("nan") + atom("0")
    assert (
        TestClient(app)
        .post("/api/structure-difference", json={"a": sample, "b": sample})
        .status_code
        == 422
    )


def test_no_third_party_script_at_entry():
    r = TestClient(app).get("/")
    assert "script-src 'self';" in r.headers["content-security-policy"]
    assert '<script src="https:' not in r.text
    assert r.headers["cache-control"] == "no-store"
    assert 'spellcheck="false"' in r.text


def test_safe_redirect():
    from urllib.error import URLError
    from urllib.request import Request
    from genelens.network import SafeRedirect

    req = Request("https://data.rcsb.org/old")
    for new in ("https://search.rcsb.org/new", "http://data.rcsb.org/new"):
        with pytest.raises(URLError):
            SafeRedirect().redirect_request(req, None, 302, "", {}, new)


async def exercise(guard, path, method="GET", parts=()):
    queue = iter(parts)
    messages = []

    async def receive():
        return next(queue, {"type": "http.disconnect"})

    async def send(message):
        messages.append(message)

    await guard({"type": "http", "path": path, "method": method}, receive, send)
    assert messages[0]["type"] == "http.response.start"
    return messages[0]["status"]


def test_rate_budgets_are_separate_and_recover(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(security, "monotonic", lambda: clock[0])
    guard = PublicGuard(Response("OK"))

    async def run():
        for _ in range(20):
            assert await exercise(guard, "/api/genes") == 200
        assert await exercise(guard, "/api/blast/ABCDE") == 429
        assert await exercise(guard, "/api/structure-difference") == 200
        for _ in range(99):
            assert await exercise(guard, "/api/workspace") == 200
        assert await exercise(guard, "/api/workspace") == 429
        assert await exercise(guard, "/api/health") == 200
        clock[0] += 60
        assert await exercise(guard, "/api/genes") == 200

    asyncio.run(run())


def test_concurrency_limits_and_release():
    async def run():
        release = asyncio.Event()

        async def hold(scope, receive, send):
            await release.wait()
            await Response("ok")(scope, receive, send)

        guard = PublicGuard(hold)
        tasks = [asyncio.create_task(exercise(guard, "/api/genes")) for _ in range(3)]
        await asyncio.sleep(0)
        assert await exercise(guard, "/api/reference") == 429
        tasks.extend(
            asyncio.create_task(exercise(guard, "/api/workspace")) for _ in range(3)
        )
        await asyncio.sleep(0)
        assert await exercise(guard, "/api/compare") == 429
        release.set()
        assert await asyncio.gather(*tasks) == [200] * 6
        assert guard.active == guard.active_external == 0

    asyncio.run(run())


def test_total_deadline_disconnect_and_stream_size(monkeypatch):
    guard = PublicGuard(Response("ok"))
    first = {"type": "http.request", "more_body": True, "body": b"x" * 60000}
    last = {"type": "http.request", "more_body": False, "body": b"x" * 40001}

    async def run():
        assert await exercise(guard, "/api/workspace", "POST", [first, last]) == 413
        assert (
            await exercise(guard, "/api/structure-difference", "POST", [first, last])
            == 200
        )
        assert (
            await exercise(guard, "/api/structure-difference", "POST", [first] * 17)
            == 413
        )
        with patch.object(security, "monotonic", side_effect=[1, 1, 2, 12]):
            assert await exercise(guard, "/api/workspace", "POST", [first, last]) == 408

        async def disconnect():
            return {"type": "http.disconnect"}

        await guard(
            {"type": "http", "method": "POST", "path": "/api/structure-matches"},
            disconnect,
            None,
        )
        assert guard.active == guard.active_external == 0

    asyncio.run(run())


def test_viewer_fails_closed(tmp_path):
    from scripts.prepare_viewer import prepare

    with pytest.raises(ValueError, match="checksum"):
        prepare(b"unverified", tmp_path)
    assert not list(tmp_path.iterdir())


def test_browser_limits_preserve_other_tabs_and_expire(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(security, "monotonic", lambda: now[0])
    client = TestClient(PublicGuard(Response("ok")))
    first = {"X-GeneLens-Tab": "a" * 32}
    second = {"X-GeneLens-Tab": "b" * 32}
    for _ in range(8):
        assert client.get("/api/genes", headers=first).status_code == 200
    assert client.get("/api/genes", headers=first).status_code == 429
    assert client.get("/api/genes", headers=second).status_code == 200
    for _ in range(22):
        assert client.get("/api/workspace", headers=first).status_code == 200
    assert client.get("/api/workspace", headers=first).status_code == 429
    assert client.get("/api/workspace", headers=second).status_code == 200
    now[0] = 61.0
    assert client.get("/api/genes", headers=first).status_code == 200
