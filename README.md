# Mini Docs

A lightweight collaborative document editor, built for the Ajaia AI-Native Full Stack Developer assignment.

**Live app:** https://mini-docs-d7b8.onrender.com  (free hosting: the first request after idle can take about a minute)
**Walkthrough video:** see `walkthrough-video.txt`

## Screenshots

![Document list](screenshots/01-document-list.png)
![Editor](screenshots/02-editor.png)
![Share dialog](screenshots/03-share-dialog.png)

## What it does

- Create, rename, edit, autosave and reopen documents
- Rich text: bold, italic, underline, headings, bulleted and numbered lists, quotes, links
- Upload a **.txt, .md or .docx** file (max 2 MB) and it becomes a new editable document
- Share a document with another user as **Can edit** or **View only**
- "My documents" and "Shared with me" tabs, with a role badge on every document
- Search, grid/list view, word count, Cmd/Ctrl+S to save
- Stretch: see who else has the document open, and get a banner when someone saves newer changes

## Test accounts (no passwords)

Pick one on the sign-in screen; use **Switch user** to change.

| Name | Email |
|---|---|
| Kwame | kwame@demo.test |
| Ama | ama@demo.test |
| Kofi | kofi@demo.test |

A new database starts with two sample documents so sharing is visible straight away: Kwame owns "Welcome to Mini Docs" (Ama can edit, Kofi can view); Ama owns "Sprint planning notes" (Kwame can view).

**To see live presence:** open the app in two different browsers (or one normal and one private window), sign in as different users, and open the same document.

## Run locally

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. The SQLite database (`docs.db`) is created on first run. The editor loads its library and fonts from public CDNs, so you need an internet connection.

### Tests

```bash
pytest
```

The tests cover the permission rules (private, viewer, editor, owner), the owned/shared lists, HTML sanitising, file import, presence and the demo data.

### Settings (environment variables, all optional)

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_PATH` | `docs.db` | Where the SQLite file lives |
| `SESSION_SECRET` | dev value | Key used to sign the login cookie. Set a random value when deployed |
| `COOKIE_SECURE` | off | Set to `1` when served over https |

## Project layout

```
app/main.py        API routes and login
app/access.py      Role checks and HTML sanitising
app/db.py          SQLite schema, seed users and demo documents
app/presence.py    In-memory "who is here" tracking
static/            index.html, app.js, style.css (no build step)
tests/             pytest tests
```

## Deploying (Render, free plan)

Build command `pip install -r requirements.txt`; start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; environment variables `SESSION_SECRET` (any long random string) and `COOKIE_SECURE=1`.

**Known limit:** on the free plan the disk is wiped when the service sleeps or redeploys, so documents created during review can disappear. The sample documents are re-created automatically. See ARCHITECTURE.md for the production fix.

## Known limits

See SUBMISSION.md for what is complete, what is partial and what I would build next.
