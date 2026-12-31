// The left: the check, the playlists, and the copies of them

// ---------------------------------------------- the check

function begin(stay) {                           // stay: the playlist to go back to
  past = run.state === 'done';
  all = []; got = seen = 0; rows = []; cur = null; opened = adding = false; playlists = made = lines = []; lay.shows = ''; at = whole; chip = 'all'; begin.stay = stay;
  scan = { total: 0 }; olds = []; clearTimeout(timer); $('search').value = $('find').value = '';
  sidebar(); render(); screen('window'); poll();
}

async function poll() {
  const asked = scan, s = await pywebview.api.status(got);
  if (scan !== asked) return;                    // it's over, or another check has started by now
  folder = s.folder; scan.total = s.total; scan.stopped = s.stopped; got += s.results.length;
  whole.name = whole.full = folder === LIBRARY ? 'All tracks' : folder.split('\\').filter(Boolean).at(-1) || folder;
  if (s.playlists.length && !playlists.length) { playlists = s.playlists; for (const r of s.results) settle(r); sidebar(); }
  for (const r of s.results) { settle(r); all.push(r); }
  if (s.state === 'done') return finish(s);
  if (s.results.length) attach();
  numbers(); render();
  timer = setTimeout(poll, 300);
}

function finish(s) {
  if (!all.length) {
    scan = null;
    $('note').textContent = s.error ? s.error : s.stopped ? 'Stopped' : `No music in ${folder}`;
    return screen('start');
  }
  checked = all.length < s.total ? `${all.length} of ${s.total} checked` : `Checked at ${clock.format(new Date())}`;
  scan = null;
  const stay = playlists.find(p => p.id === begin.stay);
  sidebar(); numbers();
  if (stay && at === whole && !cur) go(stay); else render();
  if (s.error) say(`The check ended early: ${s.error}`);
  follow(); copies(); askOlds();
}

// ---------------------------------------------- left: the playlists

function sidebar() {
  holders = {};
  for (const p of playlists) {
    for (const i of p.holds) (holders[i] ??= []).push(p);
    p.order ??= new Map(p.tracks.map((path, n) => [path, n]));
  }
  for (const r of all) settle(r);
  for (const p of [whole, ...playlists]) {
    const b = p.button = el('button', 'pl'), sign = p === whole ? (folder === LIBRARY || !folder ? 'lib' : 'folder') : p.folder ? 'folder' : '';
    if (sign) b.append(icon(sign));
    b.append(el('span', 'cut', p.name), el('b'));
    b.style.paddingLeft = indent(p.depth);
    b.onclick = () => go(p);
  }
  $('find').parentNode.hidden = !playlists.length;
  place();
}
const indent = (depth, copy) => 8 + 18 * Math.min(depth || 0, 4) + (copy ? 9 : 0) + 'px';     // a copy only a little, or its name gets cut
const from = c => playlists.find(p => p.id === c.playlist);     // the playlist that a copy was made of
const short = (copy, p) => {                    // under its playlist a copy is only called what is behind that name
  const rest = p && copy.startsWith(`${p.name} (`) ? copy.slice(p.name.length + 1) : copy;
  return rest === copy ? copy : rest.replace(/^\(([^()]*)\)$/, '$1');
};
const places = () => [whole, ...playlists.flatMap(p => [p, ...lines.filter(c => c.playlist === p.id)]), ...lines.filter(c => !from(c))];
function place() {
  const nodes = places().map(p => p.button);
  if (ghost) nodes.splice(nodes.indexOf(ghost.p.button) + 1, 0, ghost.line);
  fill($('lists'), nodes); narrow(); current();
}
async function copies() {
  const list = folder === LIBRARY && await pywebview.api.copies();
  if (!list || scan) return;
  made = list; lay(); numbers();
}
function lay() {                                 // a line for each copy, also for the one that is being made
  const want = scan || folder !== LIBRARY ? [] : [...made];
  if (!scan && gigging() && alive() && run.folder && !want.some(c => c.folder === run.folder)) want.unshift({ folder: run.folder, playlist: run.playlist, state: 'working' });
  const shows = JSON.stringify(want);
  if (shows === lay.shows) return;
  lay.shows = shows;
  lines = want.map(({ folder, playlist, state }) => {
    const c = Object.assign(lines.find(c => c.copy === folder) || { copy: folder, name: folder, full: folder, tracks: null }, { playlist, state }), p = from(c);
    if (!c.button) { c.button = el('button', 'pl'); c.button.append(icon('deck'), el('span', 'cut'), el('b')); c.button.onclick = () => go(c); }
    c.button.children[1].textContent = short(folder, p); c.button.style.paddingLeft = indent(p?.depth, p); c.text = plain(`${folder} ${p?.full || ''}`);
    return c;
  });
  place();
  if (at.copy && !lines.includes(at)) go(from(at) || whole); else if (at.copy) gigButton();
}
async function load(c) {
  const rows = await pywebview.api.copy_tracks(c.copy) || [];
  for (const r of rows) r.copy = true;
  c.tracks = files(rows); c.order = new Map(c.tracks.map((r, n) => [r.path, n]));
  if (at === c && !adding) { cur = null; opened = false; render(); }
}
function settle(r) { r.homes = [whole, ...new Set((r.lists || []).flatMap(i => holders[i] || []))]; }      // each of them once
const inside = p => p.copy ? p.tracks || [] : p === whole ? all : all.filter(r => r.homes.includes(p));

function numbers() {                             // after every change of a track
  const list = places(), share = shares();
  for (const p of list) p.fakes = 0;
  for (const r of all) if (r.state === 'fake') for (const p of r.homes) p.fakes++;
  for (const p of list) {
    const b = p.button.lastChild, pct = share.get(p);
    b.textContent = pct != null ? pct + '%' : p.fakes || ''; b.classList.toggle('busy', pct != null);
    p.button.title = p.full + (p.fakes ? `\n${plural(p.fakes, 'fake')}` : '');
  }
}
function shares() {                              // playlist -> how far the work is that was started there
  const found = new Map(), part = list => Math.floor(list.reduce((sum, t) => sum + portion(t), 0) / list.length * 100);
  for (const [id, list] of Map.groupBy([...versions.values()].filter(v => v.to !== undefined && (v.active || v.state === 'found')), v => v.to))
    found.set(playlists.find(p => p.id === id) || whole, part(list.map(v => !v.active ? v : v.adds?.state === 'coming' ? { ...v, state: v.state === 'found' ? 'checking' : v.state } : { state: 'checking' })));
  const place = playlists.find(p => p.id === run.playlist) || whole;
  if (working() && gigging()) found.set(lines.find(c => c.copy === run.folder) || place, Math.floor((run.done || 0) / (run.total || 1) * 100));      // like the ring
  else if (working() && run.tracks?.length) found.set(place, part(run.tracks));
  return found;
}
function current() {
  for (const p of places()) { p.button.setAttribute('aria-current', p === at); p.button.tabIndex = p === at ? 0 : -1; }
}

function go(p, to = 'all') {                     // to another list. That is when the replaced ones leave
  if (p.copy && p !== at) load(p);
  at = p; chip = to; adding = opened = false; cur = null;
  for (const r of all) r.kept = null;
  current(); render(); $('list').scrollTop = 0; askOlds();
}

function lookup() {                              // a folder's name finds everything in it, and a playlist's name its copies
  const named = finder($('find').value);
  return places().slice(1).filter(p => named(p.text ??= plain(p.full)));
}
function narrow() {                              // what is around a match stays, to show where it is
  const typed = $('find').value.trim(), hits = lookup(), ids = new Set(hits.map(p => p.copy ? p.playlist : p.id));
  whole.button.hidden = !!typed;
  for (const p of playlists) p.button.hidden = !p.holds.some(i => ids.has(i));
  for (const c of lines) c.button.hidden = !hits.includes(c);
  $('nothing')?.remove();
  if (typed && !hits.length) { const p = el('p', 'sm', `No playlist called “${typed}”`); p.id = 'nothing'; $('lists').append(p); }
  if (!typed) at.button.scrollIntoView({ block: 'nearest' });
}

$('toss').onclick = async () => {
  const c = at, p = from(c);
  $('toss').disabled = true;
  if (mine(c) && run.state === 'almost') { await pywebview.api.stop_getting_ready(); await follow(); }
  const stay = await pywebview.api.delete_copy(c.copy);
  $('toss').disabled = false;
  if (typeof stay === 'string') return say(stay);
  await copies();
  if (at === c || at.copy === c.copy) go(p || whole);
  if (!stay) return say('This copy is not there anymore');
  const { used = [], ...other } = stay, gone = Object.values(other).flat(), rest = [used.length && `${plural(used.length, 'track')} that another program uses`, gone.length && `${plural(gone.length, 'track')} whose original is gone or was changed`].filter(Boolean);
  say(`The copy is deleted${rest.length ? `, apart from ${and(rest)}` : ''}. If you imported it, delete its playlist in rekordbox too. Then plug in your drives, and delete what is under File > Display All Missing Files.`, 20000);
};
