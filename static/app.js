// Mini Docs front end: plain JavaScript, no build step.
// Three screens: sign in, document list, editor. The URL hash picks the screen:
//   #/         -> document list     #/doc/12 -> editor for document 12

const view = document.getElementById('view');
const $ = (selector) => document.querySelector(selector);

const AVATAR_COLORS = ['#0e7c7b', '#b45309', '#6d4c9f', '#b3365a', '#2f6fbb', '#4d7c0f'];
const ALLOWED_UPLOAD = /\.(txt|md|docx)$/i;

let me = null;          // the signed-in user, or null
let tab = 'owned';      // list tab: 'owned' or 'shared'
let query = '';         // text typed in the search box
let layout = loadPref('layout', 'grid'); // 'grid' or 'list'
let listData = null;    // last response from /api/documents
let leaveHook = null;   // runs when leaving the editor (saves unsaved work)

// ---------- helpers ----------

function loadPref(key, fallback) {
  try { return localStorage.getItem('minidocs-' + key) || fallback; } catch { return fallback; }
}
function savePref(key, value) {
  try { localStorage.setItem('minidocs-' + key, value); } catch { /* private mode: ignore */ }
}

// h('a', {href: '#/'}, 'Home') builds <a href="#/">Home</a>.
// Text goes in as text (never as HTML), so a title like "<script>" stays harmless.
function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key in el) el[key] = value;
    else el.setAttribute(key, value);
  }
  el.append(...children.filter((c) => c != null && c !== false));
  return el;
}

// Talk to the Python backend. Throws an Error with a readable message on failure.
async function api(path, { method = 'GET', body, form } = {}) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  if (form) options.body = form;
  const res = await fetch('/api' + path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401) me = null;
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check your input and try again');
  }
  return data;
}

// A short message at the bottom of the page.
function notify(message, isError = false) {
  const el = $('#notice');
  el.textContent = message;
  el.className = isError ? 'error' : '';
  el.hidden = false;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => { el.hidden = true; }, 4500);
}

// Wrap a handler so any error becomes a visible message.
const guard = (fn) => async (...args) => {
  try { await fn(...args); } catch (err) { notify(err.message, true); }
};

// A coloured circle with initials; the colour is picked from the user's id.
function avatar(user, size = 32) {
  const initials = user.name.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase();
  return h('span', {
    className: 'avatar', title: user.name,
    style: `--s:${size}px;background:${AVATAR_COLORS[user.id % AVATAR_COLORS.length]}`,
  }, initials);
}

// SQLite stores UTC times like "2026-12-12 10:30:00.123".
const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
function timeAgo(text) {
  const then = new Date(text.replace(' ', 'T') + 'Z');
  const secs = Math.round((then - Date.now()) / 1000);
  const abs = Math.abs(secs);
  if (abs < 45) return 'just now';
  if (abs < 3600) return relative.format(Math.round(secs / 60), 'minute');
  if (abs < 86400) return relative.format(Math.round(secs / 3600), 'hour');
  if (abs < 7 * 86400) return relative.format(Math.round(secs / 86400), 'day');
  return then.toLocaleDateString([], { dateStyle: 'medium' });
}

// ---------- routing ----------

async function route() {
  if (leaveHook) { await leaveHook(); leaveHook = null; }
  document.title = 'Mini Docs';
  view.ondragover = view.ondragleave = view.ondrop = null; // only the list accepts dropped files
  view.classList.remove('dragging');
  renderUserBar();
  if (!me) return guard(showLogin)();
  const match = location.hash.match(/^#\/doc\/(\d+)$/);
  return guard(() => (match ? openDoc(Number(match[1])) : showList()))();
}

function renderUserBar() {
  const bar = $('#userbar');
  bar.replaceChildren();
  if (!me) return;
  bar.append(
    avatar(me, 28),
    h('span', {}, me.name),
    h('button', { className: 'link-btn', onclick: guard(async () => {
      await api('/logout', { method: 'POST' });
      me = null;
      history.replaceState(null, '', '#/');
      route();
    }) }, 'Switch user'),
  );
}

// ---------- screen 1: sign in ----------

async function showLogin() {
  const users = await api('/users');
  view.replaceChildren(h('section', { className: 'login' },
    h('div', { className: 'login-copy' },
      h('h1', {}, 'Write together, keep every draft in one place.'),
      h('p', { className: 'muted' }, 'Create documents, import your notes, and share them with a teammate as editor or viewer.')),
    h('div', { className: 'login-card' },
      h('h2', {}, 'Choose a demo account'),
      h('p', { className: 'muted' }, 'Sign in as one person, share a document, then switch user to see it from their side.'),
      h('ul', { className: 'user-list' }, ...users.map((u) => h('li', {},
        h('button', { className: 'user-btn', onclick: guard(() => signIn(u.id)) },
          avatar(u, 44),
          h('span', { className: 'user-text' }, h('strong', {}, u.name), h('span', { className: 'muted' }, u.email)))))))));
}

async function signIn(userId) {
  me = await api('/login', { method: 'POST', body: { user_id: userId } });
  history.replaceState(null, '', '#/');
  route();
}

// ---------- screen 2: document list ----------

async function showList() {
  listData = await api('/documents');
  renderList();
}

function renderList() {
  const fileInput = h('input', { type: 'file', accept: '.txt,.md,.docx', hidden: true,
    onchange: guard(async (e) => { const f = e.target.files[0]; if (f) await uploadFile(f); }) });
  const grid = h('ul', { className: 'tiles' + (layout === 'list' ? ' as-list' : '') });
  const empty = h('p', { className: 'empty' });

  // Redraw only the tiles, so the search box keeps focus while you type.
  function paint() {
    const q = query.trim().toLowerCase();
    const docs = listData[tab].filter((d) =>
      !q || d.title.toLowerCase().includes(q) || d.preview.toLowerCase().includes(q));
    const items = docs.map((d) => tile(d, tab === 'owned'));
    if (tab === 'owned' && !q) {
      items.unshift(h('li', {}, h('button', { className: 'tile-new', onclick: guard(createDoc) },
        h('span', {}, '+'), 'New document')));
    }
    grid.replaceChildren(...items);
    empty.hidden = docs.length > 0 || (tab === 'owned' && !q);
    empty.textContent = q ? `No documents match "${query}".` : 'Nothing has been shared with you yet.';
  }

  const tabBtn = (key, label) => h('button', {
    className: 'seg-btn' + (tab === key ? ' on' : ''),
    onclick: () => { tab = key; renderList(); },
  }, `${label} (${listData[key].length})`);
  const layoutBtn = (key, label) => h('button', {
    className: 'seg-btn' + (layout === key ? ' on' : ''),
    onclick: () => { layout = key; savePref('layout', key); renderList(); },
  }, label);

  view.replaceChildren(
    h('div', { className: 'page-head' },
      h('div', {}, h('h1', {}, 'Documents'),
        h('p', { className: 'muted' }, 'Drop a .txt, .md or .docx file anywhere on this page to import it (up to 2 MB).')),
      h('div', { className: 'actions' },
        h('button', { className: 'btn', onclick: () => fileInput.click() }, 'Upload file'),
        h('button', { className: 'btn primary', onclick: guard(createDoc) }, 'New document'),
        fileInput)),
    h('div', { className: 'controls' },
      h('div', { className: 'seg' }, tabBtn('owned', 'My documents'), tabBtn('shared', 'Shared with me')),
      h('input', { className: 'search', type: 'search', placeholder: 'Search documents',
        'aria-label': 'Search documents', value: query,
        oninput: (e) => { query = e.target.value; paint(); } }),
      h('div', { className: 'seg' }, layoutBtn('grid', 'Grid'), layoutBtn('list', 'List'))),
    grid, empty,
  );
  paint();

  // Drag a file onto the page to import it.
  view.ondragover = (e) => { e.preventDefault(); view.classList.add('dragging'); };
  view.ondragleave = (e) => { if (e.target === view) view.classList.remove('dragging'); };
  view.ondrop = guard(async (e) => {
    e.preventDefault();
    view.classList.remove('dragging');
    const file = e.dataTransfer.files[0];
    if (file) await uploadFile(file);
  });
}

function tile(doc, owned) {
  const role = owned ? 'owner' : doc.role;
  const label = owned ? 'Owner' : doc.role === 'editor' ? 'Can edit' : 'View only';
  return h('li', { className: 'tile' },
    h('a', { className: `tile-link ${role}`, href: `#/doc/${doc.id}` },
      h('div', { className: 'tile-preview' }, doc.preview || h('em', {}, 'Empty document')),
      h('div', { className: 'tile-info' },
        h('span', { className: 'tile-title' }, doc.title),
        h('span', { className: 'tile-meta' },
          h('span', { className: `badge ${role}` }, label),
          owned ? null : h('span', {}, `from ${doc.owner_name}`),
          h('span', {}, timeAgo(doc.updated_at))))),
    owned ? h('button', { className: 'tile-del', type: 'button', 'aria-label': `Delete ${doc.title}`,
      onclick: guard(() => removeDoc(doc)) }, 'Delete') : null);
}

async function createDoc() {
  const doc = await api('/documents', { method: 'POST', body: { title: 'Untitled document' } });
  location.hash = `#/doc/${doc.id}`;
}

async function uploadFile(file) {
  if (!ALLOWED_UPLOAD.test(file.name)) throw new Error('Only .txt, .md and .docx files are supported');
  const form = new FormData();
  form.append('file', file);
  const doc = await api('/upload', { method: 'POST', form });
  notify(`Imported "${doc.title}"`);
  location.hash = `#/doc/${doc.id}`;
}

async function removeDoc(doc) {
  if (!confirm(`Delete "${doc.title}"? People it was shared with lose access too.`)) return;
  await api(`/documents/${doc.id}`, { method: 'DELETE' });
  notify('Document deleted');
  await showList();
}

// ---------- screen 3: editor ----------

async function openDoc(id) {
  let doc;
  try {
    doc = await api(`/documents/${id}`);
  } catch (err) {
    view.replaceChildren(h('p', {}, err.message), h('a', { href: '#/' }, 'Back to documents'));
    return;
  }

  const canEdit = doc.role !== 'viewer';
  view.replaceChildren($('#editor-tpl').content.cloneNode(true));
  $('.editor-page').classList.toggle('read-only', !canEdit);
  document.title = `${doc.title} - Mini Docs`;

  const titleInput = $('#title');
  const statusEl = $('#status');
  titleInput.value = doc.title;
  titleInput.readOnly = !canEdit;
  $('#role-badge').className = 'badge ' + doc.role;
  $('#role-badge').textContent = doc.role === 'owner' ? 'Owner'
    : `Shared by ${doc.owner_name}, ${doc.role === 'editor' ? 'can edit' : 'view only'}`;

  const setStatus = (text, state) => { statusEl.textContent = text; statusEl.dataset.state = state; };
  setStatus(canEdit ? 'All changes saved' : 'View only. You cannot edit this document.', canEdit ? 'saved' : 'view');

  // Quill is the rich-text editor library; its toolbar is the #toolbar markup.
  const quill = new Quill('#editor', {
    theme: 'snow',
    readOnly: !canEdit,
    placeholder: 'Start writing…',
    modules: { toolbar: '#toolbar' },
  });
  quill.clipboard.dangerouslyPasteHTML(doc.content || ''); // content was cleaned by the server
  quill.history.clear();

  const updateWords = () => {
    const words = quill.getText().trim().split(/\s+/).filter(Boolean).length;
    $('#words').textContent = words === 0 ? 'Empty'
      : `${words} ${words === 1 ? 'word' : 'words'}, ${Math.ceil(words / 200)} min read`;
  };
  updateWords();
  $('#undo').onclick = () => quill.history.undo();
  $('#redo').onclick = () => quill.history.redo();

  // --- autosave: save 0.8 seconds after the last keystroke, or on Cmd/Ctrl+S ---
  let dirty = false;
  let timer = null;
  let knownStamp = doc.updated_at; // the last save time this tab knows about

  async function save() {
    clearTimeout(timer);
    if (!dirty) return;
    dirty = false;
    setStatus('Saving…', 'saving');
    try {
      const res = await api(`/documents/${id}`, { method: 'PATCH', body: { content: quill.root.innerHTML } });
      knownStamp = res.updated_at;
      $('#update-banner').hidden = true;
      setStatus('All changes saved', 'saved');
    } catch (err) {
      dirty = true;
      setStatus(`Not saved: ${err.message}`, 'error');
    }
  }

  quill.on('text-change', (_delta, _old, source) => {
    updateWords();
    if (source !== 'user') return; // ignore the initial load
    dirty = true;
    setStatus('Unsaved changes', 'unsaved');
    clearTimeout(timer);
    timer = setTimeout(save, 800);
  });

  const onKey = (e) => {
    if (canEdit && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); }
  };
  document.addEventListener('keydown', onKey);
  window.onbeforeunload = (e) => { if (dirty) { e.preventDefault(); e.returnValue = ''; } };

  // --- presence: every 5 seconds, say "I'm here" and learn who else is ---
  async function heartbeat() {
    if (document.hidden) return;
    try {
      const p = await api(`/documents/${id}/presence`, { method: 'POST' });
      $('#presence').replaceChildren(...p.viewers.map((v) => avatar(v, 30)));
      if (p.updated_at !== knownStamp && p.updated_by !== me.id) {
        $('#banner-text').textContent = `${p.updated_by_name || 'Someone'} saved newer changes.`;
        $('#update-banner').hidden = false;
      }
    } catch { /* offline or signed out: try again next time */ }
  }
  const poll = setInterval(heartbeat, 5000);
  heartbeat();

  $('#banner-reload').onclick = guard(async () => {
    await leaveHook(true); // true = throw away my unsaved edits
    leaveHook = null;
    await openDoc(id);
  });

  leaveHook = async (discard = false) => {
    if (discard) { dirty = false; clearTimeout(timer); } else { await save(); }
    clearInterval(poll);
    document.removeEventListener('keydown', onKey);
    window.onbeforeunload = null;
  };

  // --- rename ---
  titleInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') titleInput.blur(); });
  titleInput.addEventListener('change', guard(async () => {
    const title = titleInput.value.trim();
    if (!title) { titleInput.value = doc.title; return; }
    const res = await api(`/documents/${id}`, { method: 'PATCH', body: { title } });
    knownStamp = res.updated_at;
    doc.title = title;
    titleInput.value = title;
    document.title = `${title} - Mini Docs`;
    notify('Title saved');
  }));

  // --- sharing (owner only) ---
  if (doc.role === 'owner') {
    const shareBtn = $('#share-btn');
    shareBtn.hidden = false;
    shareBtn.onclick = guard(() => openShareDialog(doc));
  }
}

async function openShareDialog(doc) {
  const dialog = $('#share-dialog');
  const select = $('#share-user');
  const list = $('#share-list');
  const users = (await api('/users')).filter((u) => u.id !== me.id);
  select.replaceChildren(...users.map((u) => h('option', { value: u.email }, u.name)));

  const setAccess = (email, role) => api(`/documents/${doc.id}/shares`, { method: 'POST', body: { email, role } });

  function renderPeople() {
    list.replaceChildren(...(doc.shares.length
      ? doc.shares.map((s) => h('li', {},
          avatar({ id: s.user_id, name: s.name }, 34),
          h('span', { className: 'person' }, h('strong', {}, s.name), h('small', {}, s.email)),
          h('select', { 'aria-label': `Access for ${s.name}`,
            onchange: guard(async (e) => { await setAccess(s.email, e.target.value); await refresh(); notify('Access updated'); }) },
            h('option', { value: 'editor', selected: s.role === 'editor' }, 'Can edit'),
            h('option', { value: 'viewer', selected: s.role === 'viewer' }, 'View only')),
          h('button', { className: 'link-btn danger', type: 'button', onclick: guard(async () => {
            await api(`/documents/${doc.id}/shares/${s.user_id}`, { method: 'DELETE' });
            await refresh();
            notify(`Removed ${s.name}`);
          }) }, 'Remove')))
      : [h('li', { className: 'muted' }, 'Only you can open this document.')]));
  }

  async function refresh() {
    doc.shares = (await api(`/documents/${doc.id}`)).shares;
    renderPeople();
  }

  $('#share-form').onsubmit = guard(async (e) => {
    e.preventDefault();
    const res = await setAccess(select.value, $('#share-role').value);
    await refresh();
    notify(`Shared with ${res.shared_with}`);
  });

  renderPeople();
  if (!dialog.open) dialog.showModal();
}

// ---------- start ----------

(async function boot() {
  try { me = await api('/me'); } catch { me = null; }
  window.addEventListener('hashchange', route);
  route();
})();
