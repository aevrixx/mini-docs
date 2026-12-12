# AI workflow note

## Tools

- **Claude (chat)** as a pair programmer: planning, code, debugging help and drafts of the documents. This was my only AI tool.
- GitHub (source) and Render (hosting), which are not AI tools.

## Who wrote what, plainly

Claude wrote most of the code and the first drafts of the documents. I gave the direction, ran everything on my own machine, hit and fixed the setup problems, asked for the redesign, and did the Git and deployment steps myself. I am a materials-science graduate moving into software; I know Python and basic HTML and CSS but no JavaScript, so I treated the JavaScript as code to read, run and question, not code I wrote from scratch. I chose a Python backend for that reason.

## How I worked

1. **Read the brief and scoped first.** I asked for a scope table (stack, login, editor, storage, upload, sharing, tests, stretch) and approved it before any code. Real-time co-editing, comments and version history went on the "later" list.
2. **Built in slices and ran each one** before asking for the next: backend and permission rules with tests, then the screens, then a redesign, then presence, then documents and deployment.
3. **Kept the stack small**: FastAPI, SQLite, plain JavaScript and the Quill editor, so I could run and explain every part.

## Where AI sped me up

- A working backend with owner/editor/viewer rules, import and tests in one pass.
- The three screens, then a full visual redesign when I said the first version was too plain and I wanted it more polished and interactive (paper-style document tiles, search, drag-and-drop import, a share dialog).
- Drafts of the README, architecture note and this note.
- Research on free hosting: it showed that free hosts wipe local SQLite files, which led to sample data being re-created on every fresh start, and to the trade-off being written down openly.

## Where AI output needed fixing

- **Test setup:** the first test instructions failed with `No module named 'app'` because pytest could not find the project folder. The fix was a `pytest.ini` file with `pythonpath = .`.
- **Missing file:** after a big update I copied everything except the new `presence.py`, so the server stopped with an ImportError. I found it from the traceback and added the file.
- **Where commands run:** I ran `uvicorn` from inside the `app` folder instead of the project folder, which gave the same `No module named 'app'` error.
- **My own Git mistake:** my first commit included `.DS_Store`, `__pycache__` and my local `docs.db`. I added a `.gitignore`, removed them from the repo and rewrote the commit.
- **Limits of what AI could check:** Claude could run the tests and a syntax check but could not open the app in a real browser. The front end therefore got its real test on my machine and on the live site, not from the AI.

## Decisions I made on purpose

- Kept login mocked (allowed by the brief) so the time went into sharing rules.
- "Someone saved newer changes" is a banner with a "Load latest" button, not automatic merging, so text is never replaced under someone who is typing.
- Missing access returns 404, not 403, so private documents are not revealed.
- Wrote the free-hosting data-loss limit into the README, architecture note and submission file.

## How I checked it

- **Automated:** `pytest` runs 10 tests covering permissions for owner, editor, viewer and strangers, owned and shared lists, HTML cleaning, file import, presence and the sample data. They pass on my machine.
- **Manual:** I ran the app locally and deployed it to https://mini-docs-d7b8.onrender.com. I signed in as Kwame and Ama in two browsers, shared a document as editor and as viewer, confirmed the viewer couldn't edit, uploaded a .md and a .docx, and refreshed to confirm formatting stayed.
- **Server over screen:** permissions are enforced by the server, so someone calling the API directly still gets 403 as a viewer and 404 as a stranger. The tests check exactly that.

## What I would not leave to AI

Security rules and data-loss cases. I read the access rules and the "last save wins" limit and listed it as a known trade-off.
