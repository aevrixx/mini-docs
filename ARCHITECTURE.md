# Architecture note

## What I prioritised, and why

The brief asks for depth in a few areas, so I chose a vertical slice that works end to end: **documents, sharing rules, and import**, with a usable editor on top. Anything that did not serve one of those was cut.

1. **Access rules on the server.** Every document route goes through one function (`require_role` in `app/access.py`). The browser only hides buttons; the server decides.
2. **A usable editor.** Quill gives reliable rich text and undo/redo. Autosave runs 0.8 seconds after typing stops, with a visible Saving / Saved / Not saved state.
3. **Import that fits the workflow.** `.txt`, `.md` and `.docx` become new editable documents. Unsupported types and files over 2 MB are rejected with a clear message, and the supported types are stated in the UI.
4. **Something a reviewer can test in a minute.** Seeded users, sample documents, one-click user switching.

## Stack

| Layer | Choice | Reason |
|---|---|---|
| Backend | FastAPI (Python) | The language I can debug and explain fastest; automatic validation and API docs at `/docs` |
| Database | SQLite | One file, no service to pay for or configure; enough for this scope |
| Front end | Plain JavaScript, no build step | Few moving parts to deploy; about 400 lines |
| Editor | Quill 1.3.7 from a CDN | Mature, small, stores documents as HTML |
| Auth | Mocked: pick a seeded user, get a signed cookie | Allowed by the brief; saves time for the access logic |

## Data model

- `users(id, name, email)`
- `documents(id, owner_id, title, content, updated_at, updated_by)`, where `content` is sanitised HTML
- `shares(document_id, user_id, role)`, where `role` is `editor` or `viewer`, with one row per person per document

Ownership lives on the document; sharing is a separate table. Owned versus shared lists are two simple queries.

## Access model

| | Owner | Editor | Viewer | No access |
|---|---|---|---|---|
| Read | yes | yes | yes | 404 |
| Edit content, rename | yes | yes | no (403) | 404 |
| Share, unshare, delete | yes | no (403) | no (403) | 404 |

People without access get **404, not 403**, so the app does not reveal that a private document exists.

## Safety and validation

- Saved HTML is cleaned with `nh3` (an allow-list of tags), so pasted or uploaded scripts cannot run.
- Pydantic validates titles, roles and sizes; errors come back as readable messages.
- The UI inserts user text as text, never as HTML.
- All SQL uses placeholders.

## Presence and "newer changes" banner (stretch)

Each open document sends a heartbeat every 5 seconds. The server keeps who is active in memory and returns the other people plus who saved last. If someone else saved, a banner offers "Load latest". I chose a banner over auto-merging because silently replacing text under a typing user is worse than asking.

## Deliberately not built

Real-time co-editing (CRDT or operational transforms), comments, version history, real passwords or sign-up, per-paragraph permissions, file attachments.

## Known trade-offs

- **Hosting:** the free host's disk is wiped on sleep or redeploy, so SQLite data is temporary there. Sample data is re-seeded each time. Production fix: managed Postgres.
- **Concurrent edits:** two people editing at once means the last save wins. The banner reduces surprise but does not merge.
- **Presence** is in memory, so it works with one server process only.
- Quill and fonts load from CDNs, so the app needs internet access.

## With another 2 to 4 hours

1. Move to Postgres so data survives restarts.
2. Save with a version number, and reject a stale save instead of overwriting.
3. Real sign-up and sign-in.
4. Version history, using the same save path.
5. Browser-level end-to-end tests of the sharing flow.
