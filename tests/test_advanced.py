import json
from unittest.mock import patch
from fastapi.testclient import TestClient
from genelens.main import app
from genelens.advanced import blast_submit,blast_status,variants,structure
import pytest

def test_blast_submission():
    with patch("genelens.advanced.fetch",return_value="RID = ABC123\nRTOE = 30"):
        assert blast_submit("ACGT"*20)["rid"]=="ABC123"

def test_blast_waiting():
    with patch("genelens.advanced.fetch",return_value="Status=WAITING"):
        assert blast_status("ABC123")["status"]=="WAITING"

def test_blast_consent():
    assert TestClient(app).post("/api/blast",json={"sequence":"ACGT"*20}).status_code==422

def test_blast_invalid():
    with pytest.raises(ValueError): blast_submit("ACGT")

def test_variants():
    data=[json.dumps({"esearchresult":{"idlist":["1"]}}),json.dumps({"result":{"1":{"title":"Example","germline_classification":{"description":"Benign","review_status":"reviewed"}}}})]
    with patch("genelens.advanced.ncbi",side_effect=data):
        assert variants("BRCA1")[0]["significance"]=="Benign"

def test_structure():
    with patch("genelens.advanced.fetch",return_value=json.dumps({"struct":{"title":"Crambin"},"exptl":[{"method":"X-RAY DIFFRACTION"}]})):
        assert structure("1crn")["id"]=="1CRN"
