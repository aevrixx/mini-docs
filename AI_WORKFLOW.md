# AI workflow note

> Edit this note so it is true for you. Anything in [brackets] is for you to confirm or replace.

## Tools

Claude (chat) as a pair programmer, for planning, code, debugging and drafting docs. [Add any other tool you used.]

## How I worked

1. **Read the brief first** and wrote the must-haves: create/edit, import, sharing, persistence, tests, deployment, docs, video.
2. **Scoped before coding.** I asked Claude for a scope table (stack, auth, editor, storage, upload, sharing, tests, stretch) and chose what to cut. I kept a Python stack because I am strongest in Python and I could debug it quickly. Real-time co-editing, comments and version history went on the "later" list.
3. **Built in thin slices**, running each slice before asking for the next: database and permission rules with tests, then the screens, then a visual redesign, then presence, then deployment and documents.
4. **Fixed things as they broke.** [Example: I ran the server from the wrong folder and got `No module named 'app'`; later I missed the new `presence.py` file and got an ImportError. I fixed both by checking the folder layout and the file list.]

## Where AI sped me up

- First working backend with roles, sharing and import, written together with tests.
- The editor screens and styling, including search, drag-and-drop import and the share dialog.
- Drafts of the README, architecture note and this note.
- Researching hosting options: it surfaced that free hosts wipe local SQLite files, which shaped the deployment and seeding decision.

## What I changed or rejected

- [Add real examples. Ideas: the visual design I asked to be made more polished; a feature or wording you removed; anything you simplified because you could not explain it.]
- I kept the login mocked on purpose, rather than adding real passwords.
- I chose a banner for "someone saved newer changes" instead of auto-merging text.

## How I checked it

- Automated: `pytest` runs 10 tests on permissions, lists, sanitising, import, presence and seed data. [Confirm they pass on your machine.]
- Manual, with two browsers signed in as different users: [list what you actually tried, e.g. share as editor, edit from the other side, share as viewer and confirm read-only, upload a .md and a .docx, upload an unsupported file, refresh and check formatting].
- Server checks matter more than UI checks: a viewer who calls the API directly still gets 403, and a stranger gets 404.

## What I would not trust AI for

Security decisions and data-loss cases: I reviewed the access rules and the "last save wins" limitation myself and listed it as a known trade-off rather than hiding it.
