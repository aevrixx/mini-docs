"""Who may do what, plus HTML sanitising."""
import html
import re

import nh3
from fastapi import HTTPException

ROLE_RANK = {"viewer": 1, "editor": 2, "owner": 3}

ALLOWED_TAGS = {
    "p", "br", "strong", "em", "u", "s", "h1", "h2", "h3",
    "ul", "ol", "li", "blockquote", "a",
}
ALLOWED_ATTRS = {"a": {"href"}, "li": {"data-list"}}


def sanitize_html(html: str) -> str:
    """Strip scripts and unknown tags so stored content is safe to render."""
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        url_schemes={"http", "https", "mailto"},
    )


_BREAKS = re.compile(r"</(p|h[1-6]|li|blockquote)>|<br\s*/?>", re.I)


def preview_text(content: str, limit: int = 180) -> str:
    """Plain-text snippet of a document, shown on its tile in the list."""
    text = nh3.clean(_BREAKS.sub(" ", content), tags=set())
    return " ".join(html.unescape(text).split())[:limit]


def get_role(db, doc_id: int, user_id: int):
    """Return 'owner', 'editor', 'viewer' or None (no access)."""
    doc = db.execute(
        "SELECT owner_id FROM documents WHERE id = ?", (doc_id,)
    ).fetchone()
    if doc is None:
        return None
    if doc["owner_id"] == user_id:
        return "owner"
    share = db.execute(
        "SELECT role FROM shares WHERE document_id = ? AND user_id = ?",
        (doc_id, user_id),
    ).fetchone()
    return share["role"] if share else None


def require_role(db, doc_id: int, user_id: int, minimum: str) -> str:
    role = get_role(db, doc_id, user_id)
    if role is None:
        # 404, not 403: don't reveal that a private document exists
        raise HTTPException(status_code=404, detail="Document not found")
    if ROLE_RANK[role] < ROLE_RANK[minimum]:
        raise HTTPException(
            status_code=403, detail="You do not have permission to do that"
        )
    return role
