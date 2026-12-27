import json
from unittest.mock import patch
from fastapi.testclient import TestClient
from genelens.main import app

client=TestClient(app)

def test_gene_search():
    responses=[json.dumps({"esearchresult":{"idlist":["672"]}}),json.dumps({"result":{"672":{"name":"BRCA1","description":"DNA repair","organism":{"scientificname":"Homo sapiens"}}}})]
    with patch("genelens.research.ncbi",side_effect=responses):
        r=client.get("/api/genes",params={"q":"BRCA1"})
    assert r.status_code==200
    assert r.json()["results"][0]["id"]=="672"

def test_reference():
    with patch("genelens.research.ncbi",return_value=">NM_007294.4 example\nATGGCTTAA\n"):
        r=client.get("/api/reference",params={"accession":"NM_007294.4"})
    assert r.status_code==200
    assert r.json()["sequence"]=="ATGGCTTAA"

def test_protein():
    assert client.post("/api/protein",json={"sequence":"ATGGCTTAA"}).json()["translation"]=="MA*"

def test_gc():
    r=client.post("/api/gc-profile?window=10",json={"sequence":"GGGGGAAAAA"})
    assert r.json()["windows"][0]["gc"]==50

def test_home_assets():
    r=client.get("/")
    assert r.status_code==200
    for name in ("compare","research"):
        assert client.get("/static/"+name+".js").status_code==200
        assert name+".js" in r.text

def test_publications():
    responses=[json.dumps({"esearchresult":{"idlist":["123"]}}),json.dumps({"result":{"123":{"title":"Example paper","source":"Journal","pubdate":"2025"}}})]
    with patch("genelens.research.ncbi",side_effect=responses):
        r=client.get("/api/publications",params={"q":"DNA repair"})
    assert r.status_code==200
    assert r.json()["results"][0]["title"]=="Example paper"
