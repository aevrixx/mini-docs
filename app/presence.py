"""Who is looking at which document right now.

Kept in memory on purpose: presence is short-lived, so it does not belong in the
database. Trade-off: it works for one server process only (see ARCHITECTURE).
"""
import time

PRESENCE_TTL = 15  # seconds without a heartbeat before someone counts as gone
_seen: dict[int, dict[int, float]] = {}


def touch(doc_id: int, user_id: int, now: float | None = None) -> None:
    now = time.time() if now is None else now
    people = _seen.setdefault(doc_id, {})
    people[user_id] = now
    for uid in [u for u, seen_at in people.items() if now - seen_at > PRESENCE_TTL]:
        del people[uid]


def active_user_ids(doc_id: int) -> list[int]:
    return list(_seen.get(doc_id, {}))


def reset() -> None:
    _seen.clear()
