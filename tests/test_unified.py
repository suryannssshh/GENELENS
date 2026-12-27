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

from unittest.mock import patch
from io import BytesIO
from genelens.unified import structure_difference,linked_variants
def atom(i,aa,x):
    return f"ATOM  {i:5d}  CA  {aa} A{i:4d}    {x:8.3f}{0:8.3f}{0:8.3f}{1:6.2f}{90:6.2f}\n"

def test_fold_provenance():
    dna="ATG"+"GCT"*19+"TAA"
    pdb=atom(1,"MET",0)+"".join(atom(i,"ALA",i) for i in range(2,21))
    with patch("genelens.unified.urlopen",return_value=BytesIO(pdb.encode())):
        assert fold(dna)["protein"]=="M"+"A"*19
    with patch("genelens.unified.urlopen",return_value=BytesIO(pdb.replace("MET","ALA").encode())):
        with pytest.raises(RuntimeError): fold(dna)

def test_distance():
    a=atom(1,"MET",0)+atom(2,"ALA",2)
    b=atom(1,"MET",10)+atom(2,"ALA",13)
    assert structure_difference(a,b)["distance_rmsd_angstrom"]==1

def test_reference_mismatch():
    with patch("genelens.research.ncbi",return_value=">ref\nAAAA"):
        assert linked_variants("CCCC","NC_000001.11",1)["results"]==[]
