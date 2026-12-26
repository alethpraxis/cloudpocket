import os, sys, tempfile
os.environ.update(APP_MODE="local", API_TOKEN="dev-token", DATA_DIR=tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from fastapi.testclient import TestClient
from app import app
c = TestClient(app); H = {"x-api-key": "dev-token"}

def test_auth_and_validation():
    assert c.get("/api/items").status_code == 401
    assert c.post("/api/items", headers=H, json={"type": "link", "title": "x", "url": "javascript:1"}).status_code == 422
    assert c.post("/api/files", headers=H, json={"title": "big", "size": 11_000_000}).status_code == 422

def test_note_and_link_crud():
    for body in ({"type": "note", "title": "n"}, {"type": "link", "title": "l", "url": "https://a.com"}):
        i = c.post("/api/items", headers=H, json=body).json()["id"]
        assert c.put(f"/api/items/{i}", headers=H, json={**body, "title": "new"}).json()["title"] == "new"
        assert c.delete(f"/api/items/{i}", headers=H).status_code == 204
        assert i not in [x["id"] for x in c.get("/api/items", headers=H).json()]

def test_file_roundtrip():
    r = c.post("/api/files", headers=H, json={"title": "a.txt", "size": 5}).json()
    assert c.post(f"/api/files/{r['id']}/complete", headers=H).status_code == 409
    assert c.post(r["upload"]["url"], files={"file": ("a.txt", b"hello")}).status_code == 204
    assert c.post(f"/api/files/{r['id']}/complete", headers=H).json()["status"] == "ready"
    url = c.get(f"/api/files/{r['id']}/download", headers=H).json()["url"]
    assert c.get(url).content == b"hello"
    assert c.delete(f"/api/items/{r['id']}", headers=H).status_code == 204
    assert c.get(url).status_code == 404
