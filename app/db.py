"""SQLite helpers: connection, schema and seeded demo users."""
import os
import sqlite3
from contextlib import contextmanager


def db_path() -> str:
    # Read at call time so tests can point at a temporary database
    return os.environ.get("DATABASE_PATH", "docs.db")


@contextmanager
def get_db():
    """Open the database, commit if all went well, always close."""
    db = sqlite3.connect(db_path())
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
        db.commit()
    finally:
        db.close()


SEED_USERS = [
    ("Kwame", "kwame@demo.test"),
    ("Ama", "ama@demo.test"),
    ("Kofi", "kofi@demo.test"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS documents (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id   INTEGER NOT NULL REFERENCES users(id),
    title      TEXT NOT NULL,
    content    TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS shares (
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    role        TEXT NOT NULL CHECK (role IN ('viewer', 'editor')),
    PRIMARY KEY (document_id, user_id)
);
"""


WELCOME_HTML = (
    "<h1>Welcome to Mini Docs</h1>"
    "<p>This sample document is owned by <strong>Kwame</strong> and shared with Ama "
    "(can edit) and Kofi (view only).</p>"
    "<h2>Things to try</h2>"
    "<ul><li>Format text with the toolbar: <strong>bold</strong>, <em>italic</em>, headings and lists.</li>"
    "<li>Click <strong>Share</strong> to give someone access, then use <em>Switch user</em> to see it from their side.</li>"
    "<li>Go back to <em>Documents</em> and drop a .txt, .md or .docx file on the page to import it.</li></ul>"
)
PLANNING_HTML = (
    "<h1>Sprint planning notes</h1><p>Owned by <strong>Ama</strong> and shared with Kwame as view only.</p>"
    "<ol><li>Agree the scope</li><li>Split the work</li><li>Review on Friday</li></ol>"
)


def seed_demo_data() -> None:
    """On a brand-new database, add sample documents so reviewers see sharing at once."""
    with get_db() as db:
        if db.execute("SELECT 1 FROM documents LIMIT 1").fetchone():
            return
        ids = {r["email"]: r["id"] for r in db.execute("SELECT id, email FROM users")}
        kwame, ama, kofi = ids["kwame@demo.test"], ids["ama@demo.test"], ids["kofi@demo.test"]

        def add(owner, title, content, shares):
            cur = db.execute(
                "INSERT INTO documents (owner_id, title, content, updated_by) VALUES (?, ?, ?, ?)",
                (owner, title, content, owner),
            )
            for user_id, role in shares:
                db.execute(
                    "INSERT INTO shares (document_id, user_id, role) VALUES (?, ?, ?)",
                    (cur.lastrowid, user_id, role),
                )

        add(kwame, "Welcome to Mini Docs", WELCOME_HTML, [(ama, "editor"), (kofi, "viewer")])
        add(ama, "Sprint planning notes", PLANNING_HTML, [(kwame, "viewer")])


def init_db() -> None:
    with get_db() as db:
        db.executescript(SCHEMA)
        # Older databases created before 'updated_by' existed get the column added
        columns = [r["name"] for r in db.execute("PRAGMA table_info(documents)")]
        if "updated_by" not in columns:
            db.execute("ALTER TABLE documents ADD COLUMN updated_by INTEGER")
        for name, email in SEED_USERS:
            db.execute(
                "INSERT OR IGNORE INTO users (name, email) VALUES (?, ?)",
                (name, email),
            )
