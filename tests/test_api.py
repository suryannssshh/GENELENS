from fastapi.testclient import TestClient
from genelens.main import app

client = TestClient(app)

def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert "GeneLens" in response.text

def test_health():
    assert client.get("/api/health").json()["status"] == "ok"

def test_analyze():
    r=client.post("/api/analyze", json={"sequence":"ATGGCTTAA"})
    assert r.status_code == 200
    assert r.json()["gc_percent"] == 33.33

def test_invalid_analyze():
    assert client.post("/api/analyze",json={"sequence":"123"}).status_code == 422

def test_multi_fasta():
    r=client.post("/api/fasta/analyze", files={"file":("test.fasta",b">alpha\nATGC\n>beta\nGCAT\n","text/plain")})
    assert r.status_code==200
    assert r.json()["total_records"]==2

def test_fasta_rejects_invalid():
    r=client.post("/api/fasta/analyze",files={"file":("bad.fasta",b"NOT A FASTA")})
    assert r.status_code==422


def test_about_page_and_no_github_links():
    about = client.get("/about")
    assert about.status_code == 200
    assert "Suryansh Singh" in about.text
    home = client.get("/")
    assert 'href="/about"' in home.text and 'id="view-3d"' in home.text
    for page in (home, about):
        assert "github.com" not in page.text.lower()
