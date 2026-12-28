from fastapi.testclient import TestClient
from genelens.main import app

def test_headers_and_privacy():
    c=TestClient(app)
    r=c.get("/")
    assert r.headers["x-frame-options"]=="DENY"
    assert "object-src 'none'" in r.headers["content-security-policy"]
    r=c.post("/api/workspace",json={"sequence":{"private":"DO_NOT_ECHO"}})
    assert r.status_code==422
    assert "DO_NOT_ECHO" not in r.text
    assert r.headers["cache-control"]=="no-store"

def test_body_limit_and_consent():
    c=TestClient(app)
    assert c.post("/api/workspace",content=b"x"*100001).status_code==413
    assert c.post("/api/structure-matches",json={"sequence":"ATGTAA"}).status_code==422
    assert c.post("/api/blast",json={"sequence":"ATGTAA"}).status_code==422


def test_outbound_allowlist():
    import pytest
    from urllib.error import URLError
    from genelens.network import validate
    validate("https://data.rcsb.org/rest/v1/core/entry/1CRN")
    for url in ("file:///etc/passwd","http://data.rcsb.org/","https://localhost/","https://data.rcsb.org.evil.example/","https://user@data.rcsb.org/"):
        with pytest.raises(URLError): validate(url)

def test_xml_entities_denied():
    import pytest
    from defusedxml.common import EntitiesForbidden
    from genelens.advanced import ET
    with pytest.raises(EntitiesForbidden):
        ET.fromstring('<!DOCTYPE x [<!ENTITY a "test">]><x>&a;</x>')
