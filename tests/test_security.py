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
