# Submission

**Candidate:** Michael Twumasi Nkansah
**Live app:** https://mini-docs-d7b8.onrender.com
**Walkthrough video:** `<PASTE VIDEO URL>` (also in `walkthrough-video.txt`)

## What is included

| Item | Where |
|---|---|
| Source code | `app/`, `static/`, `tests/`, `requirements.txt` |
| Setup and run instructions | `README.md` |
| Architecture note | `ARCHITECTURE.md` |
| AI workflow note | `AI_WORKFLOW.md` |
| This file | `SUBMISSION.md` |
| Video link as a text file | `walkthrough-video.txt` |
| Screenshots | `screenshots/` [add 2 or 3: document list, editor, share dialog] |

## Test accounts

No passwords. Pick a user on the sign-in screen: Kwame (`kwame@demo.test`), Ama (`ama@demo.test`), Kofi (`kofi@demo.test`). Sample documents are created on a new database: Kwame owns "Welcome to Mini Docs" (Ama can edit, Kofi can view) and Ama owns "Sprint planning notes" (Kwame can view).

## What works

- Create, rename, edit with rich text, autosave, reopen
- Upload `.txt`, `.md` or `.docx` into a new document (limit 2 MB; types stated in the UI)
- Sharing as editor or viewer, with owned and shared lists and role badges
- Persistence in SQLite, with formatting kept as sanitised HTML
- Validation and clear errors, 10 automated tests
- Stretch: presence avatars and a "newer changes" banner

## What is partial or incomplete

- Login is mocked (allowed by the brief)
- On the free host, data is lost when the service sleeps or redeploys; sample data returns automatically
- Simultaneous edits: last save wins (the banner warns, it does not merge)
- No comments, version history or real-time co-editing

## Next, with 2 to 4 more hours

Postgres for durable data, version-checked saves, real authentication, version history, browser end-to-end tests.
