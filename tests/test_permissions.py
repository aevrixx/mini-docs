import pytest
from fastapi.testclient import TestClient

from app import presence
from app.db import init_db, seed_demo_data
from app.main import app


@pytest.fixture()
def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    init_db()
    presence.reset()

    def _make(user_id: int) -> TestClient:
        client = TestClient(app)  # each client has its own cookie jar
        assert client.post("/api/login", json={"user_id": user_id}).status_code == 200
        return client

    return _make


KWAME, AMA, KOFI = 1, 2, 3


def test_private_document_is_invisible_to_others(make_client):
    owner, stranger = make_client(KWAME), make_client(AMA)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    assert owner.get(f"/api/documents/{doc_id}").status_code == 200
    assert stranger.get(f"/api/documents/{doc_id}").status_code == 404


def test_viewer_can_read_but_not_edit(make_client):
    owner, viewer = make_client(KWAME), make_client(AMA)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    owner.post(f"/api/documents/{doc_id}/shares",
               json={"email": "ama@demo.test", "role": "viewer"})
    assert viewer.get(f"/api/documents/{doc_id}").json()["role"] == "viewer"
    assert viewer.patch(f"/api/documents/{doc_id}", json={"content": "<p>x</p>"}).status_code == 403


def test_editor_can_edit_but_not_share(make_client):
    owner, editor = make_client(KWAME), make_client(AMA)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    owner.post(f"/api/documents/{doc_id}/shares",
               json={"email": "ama@demo.test", "role": "editor"})
    assert editor.patch(f"/api/documents/{doc_id}", json={"content": "<p>hi</p>"}).status_code == 200
    resp = editor.post(f"/api/documents/{doc_id}/shares",
                       json={"email": "kofi@demo.test", "role": "viewer"})
    assert resp.status_code == 403


def test_owned_and_shared_lists_are_separate(make_client):
    owner, other = make_client(KWAME), make_client(AMA)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    owner.post(f"/api/documents/{doc_id}/shares",
               json={"email": "ama@demo.test", "role": "viewer"})
    assert [d["id"] for d in owner.get("/api/documents").json()["owned"]] == [doc_id]
    listing = other.get("/api/documents").json()
    assert listing["owned"] == [] and listing["shared"][0]["owner_name"] == "Kwame"


def test_saved_html_is_sanitised(make_client):
    owner = make_client(KWAME)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    owner.patch(f"/api/documents/{doc_id}",
                json={"content": "<p>ok</p><script>alert(1)</script>"})
    assert "script" not in owner.get(f"/api/documents/{doc_id}").json()["content"]


def test_upload_rejects_unsupported_type_and_converts_markdown(make_client):
    owner = make_client(KWAME)
    bad = owner.post("/api/upload", files={"file": ("a.exe", b"x")})
    assert bad.status_code == 415
    ok = owner.post("/api/upload", files={"file": ("notes.md", b"# Hello\n\n- one\n- two")})
    assert ok.status_code == 201
    content = owner.get(f"/api/documents/{ok.json()['id']}").json()["content"]
    assert "<h1>Hello</h1>" in content and "<li>one</li>" in content


def test_list_shows_a_text_preview_without_the_full_content(make_client):
    owner = make_client(KWAME)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    owner.patch(f"/api/documents/{doc_id}", json={"content": "<h1>Hi</h1><p>First &amp; second</p>"})
    item = owner.get("/api/documents").json()["owned"][0]
    assert item["preview"] == "Hi First & second" and "content" not in item


def test_presence_shows_other_people_and_who_saved_last(make_client):
    owner, editor = make_client(KWAME), make_client(AMA)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    owner.post(f"/api/documents/{doc_id}/shares", json={"email": "ama@demo.test", "role": "editor"})
    url = f"/api/documents/{doc_id}/presence"
    assert owner.post(url).json()["viewers"] == []
    editor.post(url)
    assert [v["name"] for v in owner.post(url).json()["viewers"]] == ["Ama"]
    editor.patch(f"/api/documents/{doc_id}", json={"content": "<p>edit</p>"})
    latest = owner.post(url).json()
    assert latest["updated_by_name"] == "Ama" and latest["updated_at"]


def test_presence_needs_access(make_client):
    owner, stranger = make_client(KWAME), make_client(AMA)
    doc_id = owner.post("/api/documents", json={"title": "Plan"}).json()["id"]
    assert stranger.post(f"/api/documents/{doc_id}/presence").status_code == 404


def test_demo_seed_is_idempotent_and_shows_owned_vs_shared(make_client):
    seed_demo_data()
    seed_demo_data()  # second call must not duplicate anything
    ama = make_client(AMA).get("/api/documents").json()
    assert [d["title"] for d in ama["owned"]] == ["Sprint planning notes"]
    assert [(d["title"], d["role"]) for d in ama["shared"]] == [("Welcome to Mini Docs", "editor")]
