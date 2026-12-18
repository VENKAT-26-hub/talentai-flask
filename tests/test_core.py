import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
from parser import parse_resume
from scorer import score_resume

SAMPLE = """Priya Sharma
priya.sharma@example.com | +91 98765 43210
Summary
Led a team and built Python and Flask services on AWS with Docker.
Experience
- Developed an NLP pipeline, improved accuracy by 25%
- Reduced costs by 30% through automation
Education
B.Tech Computer Science
Skills: Python, SQL, Git, Machine Learning. Strong communication and leadership.
"""

def test_extraction_accuracy():
    r = parse_resume(SAMPLE)
    assert r["name"] == "Priya Sharma"
    assert r["email"] == "priya.sharma@example.com"
    assert "98765" in r["phone"]
    assert {"python", "flask", "aws", "docker", "nlp", "sql", "git", "machine learning"} <= set(r["skills"])

def test_scoring_ranges_and_ordering():
    good, bad = score_resume(SAMPLE), score_resume("hello")
    for v in good.values():
        assert 0 <= v <= 100
    assert good["overall"] > bad["overall"]

@pytest.fixture
def client(tmp_path):
    os.environ["TALENTAI_DB"] = str(tmp_path / "t.db")
    import importlib, app as appmod
    importlib.reload(appmod)
    appmod.app.config["UPLOAD_DIR"] = str(tmp_path)
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()

def reg_login(c, u):
    c.post("/register", data={"username": u, "password": "secret1"})
    c.post("/login", data={"username": u, "password": "secret1"})

def test_rbac_and_performance(client, tmp_path):
    import io
    reg_login(client, "hradmin")            # first user = admin
    client.get("/logout")
    reg_login(client, "bob")           # standard user
    t = time.perf_counter()
    client.post("/upload", data={"resume": (io.BytesIO(SAMPLE.encode()), "cv.txt")})
    assert time.perf_counter() - t < 2.0          # response-time target
    assert client.get("/export.csv").status_code == 403   # user blocked from export
    client.get("/logout")
    reg_login(client, "eve")
    assert b"Priya" not in client.get("/").data   # eve can't see bob's data
    client.get("/logout")
    client.post("/login", data={"username": "hradmin", "password": "secret1"})
    assert b"Priya" in client.get("/").data       # admin sees all
    assert client.get("/export.csv").status_code == 200
