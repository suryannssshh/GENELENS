from genelens.compare import compare
from fastapi.testclient import TestClient
from genelens.main import app

def test_identical():
    assert compare("ACGT","ACGT")["identity_percent"]==100

def test_substitution():
    assert compare("ACGT","ACAT")["counts"]["substitution"]==1

def test_insertion():
    assert compare("ACGT","ACGGT")["counts"]["insertion"]==1

def test_deletion():
    assert compare("ACGT","AGT")["counts"]["deletion"]==1

def test_endpoint():
    r=TestClient(app).post("/api/compare",json={"reference":"ACGT","query":"ACAT"})
    assert r.status_code==200
    assert r.json()["identity_percent"]==75

def test_ambiguous():
    assert TestClient(app).post("/api/compare",json={"reference":"NN","query":"AA"}).status_code==422
