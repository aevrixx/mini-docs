import html
import io
import os
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Literal, Optional

import markdown
import mammoth
from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeSerializer
from pydantic import BaseModel, Field

from . import presence
from .access import preview_text, require_role, sanitize_html
from .db import get_db, init_db, seed_demo_data

ALLOWED_UPLOADS = {".txt", ".md", ".docx"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_demo_data()
    yield


app = FastAPI(title="Mini Docs", lifespan=lifespan)


# ---------- mocked login: pick a seeded user, get a signed cookie ----------
def _signer() -> URLSafeSerializer:
    return URLSafeSerializer(
        os.environ.get("SESSION_SECRET", "dev-secret-change-me"), salt="session"
    )


def current_user(request: Request) -> dict:
    token = request.cookies.get("session")
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in")
    try:
        user_id = _signer().loads(token)
    except BadSignature:
        raise HTTPException(status_code=401, detail="Invalid session")
    with get_db() as db:
        row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return dict(row)


class LoginBody(BaseModel):
    user_id: int


class CreateBody(BaseModel):
    title: str = Field(default="Untitled document", min_length=1, max_length=200)


class UpdateBody(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    content: Optional[str] = Field(default=None, max_length=1_000_000)


class ShareBody(BaseModel):
    email: str
    role: Literal["viewer", "editor"]


@app.get("/api/users")
def list_users():
    with get_db() as db:
        rows = db.execute("SELECT id, name, email FROM users ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@app.post("/api/login")
def login(body: LoginBody, response: Response):
    with get_db() as db:
        row = db.execute("SELECT * FROM users WHERE id = ?", (body.user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="User not found")
    response.set_cookie(
        "session", _signer().dumps(row["id"]), httponly=True, samesite="lax",
        secure=os.environ.get("COOKIE_SECURE") == "1",  # set to 1 when served over https
    )
    return dict(row)


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie("session")
    return {"ok": True}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return user


# ---------- documents ----------
def _summary(row) -> dict:
    doc = dict(row)
    doc["preview"] = preview_text(doc.pop("content"))
    return doc


@app.get("/api/documents")
def list_documents(user: dict = Depends(current_user)):
    with get_db() as db:
        owned = db.execute(
            "SELECT id, title, updated_at, content FROM documents "
            "WHERE owner_id = ? ORDER BY updated_at DESC, id DESC",
            (user["id"],),
        ).fetchall()
        shared = db.execute(
            "SELECT d.id, d.title, d.updated_at, d.content, s.role, u.name AS owner_name "
            "FROM shares s JOIN documents d ON d.id = s.document_id "
            "JOIN users u ON u.id = d.owner_id "
            "WHERE s.user_id = ? ORDER BY d.updated_at DESC, d.id DESC",
            (user["id"],),
        ).fetchall()
    return {"owned": [_summary(r) for r in owned], "shared": [_summary(r) for r in shared]}


def _create(db, owner_id: int, title: str, content: str = "") -> dict:
    cur = db.execute(
        "INSERT INTO documents (owner_id, title, content) VALUES (?, ?, ?)",
        (owner_id, title, content),
    )
    return {"id": cur.lastrowid, "title": title}


@app.post("/api/documents", status_code=201)
def create_document(body: CreateBody, user: dict = Depends(current_user)):
    with get_db() as db:
        return _create(db, user["id"], body.title.strip() or "Untitled document")


@app.get("/api/documents/{doc_id}")
def read_document(doc_id: int, user: dict = Depends(current_user)):
    with get_db() as db:
        role = require_role(db, doc_id, user["id"], "viewer")
        doc = dict(
            db.execute(
                "SELECT d.id, d.title, d.content, d.updated_at, u.name AS owner_name "
                "FROM documents d JOIN users u ON u.id = d.owner_id WHERE d.id = ?",
                (doc_id,),
            ).fetchone()
        )
        doc["role"] = role
        if role == "owner":
            rows = db.execute(
                "SELECT u.id AS user_id, u.name, u.email, s.role FROM shares s "
                "JOIN users u ON u.id = s.user_id WHERE s.document_id = ?",
                (doc_id,),
            ).fetchall()
            doc["shares"] = [dict(r) for r in rows]
    return doc


@app.patch("/api/documents/{doc_id}")
def update_document(doc_id: int, body: UpdateBody, user: dict = Depends(current_user)):
    with get_db() as db:
        require_role(db, doc_id, user["id"], "editor")
        if body.title is not None:
            db.execute("UPDATE documents SET title = ? WHERE id = ?",
                       (body.title.strip(), doc_id))
        if body.content is not None:
            db.execute("UPDATE documents SET content = ? WHERE id = ?",
                       (sanitize_html(body.content), doc_id))
        db.execute(
            "UPDATE documents SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now'), "
            "updated_by = ? WHERE id = ?",
            (user["id"], doc_id),
        )
        stamp = db.execute(
            "SELECT updated_at FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
    return {"ok": True, "updated_at": stamp["updated_at"]}


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: int, user: dict = Depends(current_user)):
    with get_db() as db:
        require_role(db, doc_id, user["id"], "owner")
        db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return {"ok": True}


# ---------- presence: who else is here, and has someone saved newer changes? ----------
@app.post("/api/documents/{doc_id}/presence")
def document_presence(doc_id: int, user: dict = Depends(current_user)):
    with get_db() as db:
        require_role(db, doc_id, user["id"], "viewer")
        presence.touch(doc_id, user["id"])
        others = [uid for uid in presence.active_user_ids(doc_id) if uid != user["id"]]
        viewers = []
        if others:
            marks = ",".join("?" * len(others))
            rows = db.execute(
                f"SELECT id, name FROM users WHERE id IN ({marks}) ORDER BY id", others
            ).fetchall()
            viewers = [dict(r) for r in rows]
        latest = db.execute(
            "SELECT d.updated_at, d.updated_by, u.name AS updated_by_name "
            "FROM documents d LEFT JOIN users u ON u.id = d.updated_by WHERE d.id = ?",
            (doc_id,),
        ).fetchone()
    return {"viewers": viewers, **dict(latest)}


# ---------- sharing (owner only) ----------
@app.post("/api/documents/{doc_id}/shares")
def share_document(doc_id: int, body: ShareBody, user: dict = Depends(current_user)):
    with get_db() as db:
        require_role(db, doc_id, user["id"], "owner")
        target = db.execute(
            "SELECT id, name FROM users WHERE email = ?",
            (body.email.strip().lower(),),
        ).fetchone()
        if target is None:
            raise HTTPException(status_code=404, detail="No user with that email")
        if target["id"] == user["id"]:
            raise HTTPException(status_code=400, detail="You already own this document")
        db.execute(
            "INSERT INTO shares (document_id, user_id, role) VALUES (?, ?, ?) "
            "ON CONFLICT(document_id, user_id) DO UPDATE SET role = excluded.role",
            (doc_id, target["id"], body.role),
        )
    return {"shared_with": target["name"], "role": body.role}


@app.delete("/api/documents/{doc_id}/shares/{user_id}")
def unshare_document(doc_id: int, user_id: int, user: dict = Depends(current_user)):
    with get_db() as db:
        require_role(db, doc_id, user["id"], "owner")
        db.execute("DELETE FROM shares WHERE document_id = ? AND user_id = ?",
                   (doc_id, user_id))
    return {"ok": True}


# ---------- upload: .txt / .md / .docx become a new editable document ----------
def _to_html(ext: str, data: bytes) -> str:
    if ext == ".docx":
        try:
            return mammoth.convert_to_html(io.BytesIO(data)).value
        except Exception:
            raise HTTPException(status_code=422, detail="Could not read that .docx file")
    text = data.decode("utf-8", errors="replace")
    if ext == ".md":
        return markdown.markdown(text)
    paragraphs = [p for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
    return "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in paragraphs)


@app.post("/api/upload", status_code=201)
async def upload(file: UploadFile, user: dict = Depends(current_user)):
    name = file.filename or ""
    stem, ext = os.path.splitext(name)
    if ext.lower() not in ALLOWED_UPLOADS:
        raise HTTPException(status_code=415,
                            detail="Only .txt, .md and .docx files are supported")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 2 MB")
    content = sanitize_html(_to_html(ext.lower(), data))
    with get_db() as db:
        return _create(db, user["id"], (stem or "Imported document")[:200], content)


# ---------- front end: serve the static pages (must stay last) ----------
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
