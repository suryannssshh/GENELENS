from genelens.unified import profile,paired,structure_matches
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
    with pytest.raises(ValueError): structure_matches("CCCCCCCC")

def test_consent():
    assert TestClient(app).post("/api/structure-matches",json={"sequence":"ATGGCTTAA"}).status_code==422

from unittest.mock import patch
from io import BytesIO
from genelens.unified import structure_difference,linked_variants
def atom(i,aa,x):
    return f"ATOM  {i:5d}  CA  {aa} A{i:4d}    {x:8.3f}{0:8.3f}{0:8.3f}{1:6.2f}{90:6.2f}\n"

def test_distance():
    a=atom(1,"MET",0)+atom(2,"ALA",2)
    b=atom(1,"MET",10)+atom(2,"ALA",13)
    assert structure_difference(a,b)["distance_rmsd_angstrom"]==1

def test_reference_mismatch():
    with patch("genelens.research.ncbi",return_value=">ref\nAAAA"):
        assert linked_variants("CCCC","NC_000001.11",1)["results"]==[]

def test_experimental_matches():
    import json
    dna="ATG"+"GCT"*29+"TAA"
    responses=[{"result_set":[{"identifier":"1ABC_1"}]},{"rcsb_polymer_entity":{"pdbx_description":"Example"},"rcsb_entity_source_organism":[{"ncbi_scientific_name":"Example organism"}]},{"exptl":[{"method":"X-RAY DIFFRACTION"}]}]
    with patch("genelens.unified.urlopen",side_effect=[BytesIO(json.dumps(x).encode()) for x in responses]) as request:
        result=structure_matches(dna)
        assert result["protein"]=="M"+"A"*29
        assert result["results"][0]["pdb_id"]=="1ABC"
        query=json.loads(request.call_args_list[0].args[0].data)
        assert query["query"]["parameters"]["value"]==result["protein"]
        assert query["request_options"]["results_content_type"]==["experimental"]
