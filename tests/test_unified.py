from genelens.unified import profile,paired,fold
from fastapi.testclient import TestClient
from genelens.main import app
import pytest

def test_profile():
    p=profile(">test\nATGGCTTAA")
    assert p["protein"]=="MA"
    assert not p["fold_eligible"]

def test_pair():
    p=paired("ATGGCTTAA","ATGGTTTAA")
    assert [x["protein"] for x in p["profiles"]]==["MA","MV"]
    assert p["profiles"][0]["sequence_id"]!=p["profiles"][1]["sequence_id"]

def test_no_orf():
    assert profile("CCCCCCCC")["candidate"] is None
    with pytest.raises(ValueError): fold("CCCCCCCC")

def test_consent():
    assert TestClient(app).post("/api/fold",json={"sequence":"ATGGCTTAA"}).status_code==422
