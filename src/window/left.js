// The left: the check, the playlists, and the copies of them

// ---------------------------------------------- the check

function begin(stay) {                           // stay: the playlist to go back to
  past = run.state === 'done';
  all = []; got = seen = 0; rows = []; cur = null; opened = adding = false; playlists = made = lines = []; lay.shows = ''; at = whole; chip = 'all'; begin.stay = stay;
  scan = { total: 0 }; olds = []; kin = new Map(); others = new Map(); better = new Set(); cues = {}; doubles = []; toldPairs = []; clearTimeout(askVersions.t); clearTimeout(timer); $('search').value = $('find').value = '';
  sidebar(); render(); screen('window'); poll();
}

async function poll() {
  const asked = scan, s = await pywebview.api.status(got);
  if (scan !== asked) return;                    // it's over, or another check has started by now
  folder = s.folder; scan.total = s.total; scan.stopped = s.stopped; got += s.results.length;
  whole.name = whole.full = folder === LIBRARY ? 'All tracks' : folder.split('\\').filter(Boolean).at(-1) || folder;
  if (s.playlists.length && !playlists.length) { playlists = s.playlists; for (const r of s.results) settle(r); sidebar(); }
  for (const r of s.results) { settle(r); all.push(r); leave(r, r.tried); }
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
    b.append(el('span', 'cut', p.name), el('b'), el('b', 'ears'));
    b.style.paddingLeft = indent(p.depth);
    b.onclick = () => go(p);
  }
  $('find').parentNode.hidden = !playlists.length;
  place();
}
const indent = (depth, copy) => 8 + 18 * Math.min(depth || 0, 4) + (copy ? 9 : 0) + 'px';     // a copy only a little, or its name gets cut
const from = c => playlists.find(p => p.id === c.playlist);     // the playlist that a copy was made of
const places = () => [whole, ...playlists.flatMap(p => [p, ...lines.filter(c => c.playlist === p.id)]), ...lines.filter(c => !from(c))];
function place() {
  const nodes = places().map(p => p.button);
  if (ghost) nodes.splice(nodes.indexOf(ghost.p.button) + 1, 0, ghost.line);
  fill($('lists'), nodes); narrow(); current();
}
async function copies() {
  const list = folder === LIBRARY && await pywebview.api.copies();
  if (!list || scan) return;
  made = list; lay(); numbers(); askVersions();
}
function lay() {                                 // a line for each copy, also for the one that is being made
  const want = scan || folder !== LIBRARY ? [] : [...made];
  if (!scan && gigging() && alive() && run.folder && !want.some(c => c.folder === run.folder)) want.unshift({ folder: run.folder, playlist: run.playlist, state: 'working', kind: run.kind });
  const shows = JSON.stringify(want);
  if (shows === lay.shows) return;
  lay.shows = shows;
  lines = want.map(({ folder, playlist, state, kind, goal, added, removed, left }) => {
    const c = Object.assign(lines.find(c => c.copy === folder) || { copy: folder, name: folder, full: folder, tracks: null }, { playlist, state, kind, goal, added, removed, left: left || [] }), p = from(c), twins = want.filter(x => x.playlist === playlist && x.kind === kind).length > 1;
    if (!c.button) { c.button = el('button', 'pl'); c.button.append(icon('deck'), el('span', 'cut'), el('b'), el('b', 'ears')); c.button.onclick = () => go(c); }
    c.button.children[1].textContent = p && !twins ? kind : folder; c.button.style.paddingLeft = indent(p?.depth, p); c.text = plain(`${folder} ${p?.full || ''}`);
    return c;
  });
  place();
  if (at.copy && !lines.includes(at)) go(from(at) || whole); else if (at.copy) { gigButton(); about(); }
}
async function load(c) {
  const rows = await pywebview.api.copy_tracks(c.copy) || [];
  for (const r of rows) r.copy = true;
  c.tracks = files(rows); c.order = new Map(c.tracks.map((r, n) => [r.path, n]));
  if (at === c && !adding) { cur = null; opened = false; render(); }
}
function settle(r) { r.homes = [whole, ...new Set((r.lists || []).flatMap(i => holders[i] || []))]; }      // each of them once
const inside = p => p.copy ? p.tracks || [] : p === whole ? all : all.filter(r => r.homes.includes(p));       // the files

// one row for each track, about the worst file that is used there, so that a fake never hides behind a good one
const RANK = { fake: 0, broken: 1, unsure: 2, low: 3, mp3: 5, whole: 6 };
const rank = r => { const n = RANK[kindOf(r)]; return r.kept && n > 4 ? 4 : n; };       // a new one keeps its row before other good ones
const trackOf = r => { const path = r.path.toLowerCase(); return kin.get(path)?.[0].toLowerCase() ?? path; };
const grouped = list => { const found = new Map(); for (const r of list) { const id = trackOf(r); if (found.has(id)) found.get(id).push(r); else found.set(id, [r]); } return [...found.values()]; };
function oneOf(list) {
  if (list.length < 2) return list[0];
  const used = list.filter(r => r.lists?.length);
  return (used.length ? used : list).reduce((a, b) => rank(b) < rank(a) ? b : a);
}
const spot = (r, p) => p.order.get(seenAs(r).path) ?? 1e9;
function tracksIn(p) {                           // -> the file that the row is about -> all files of the track in there, in the order of the playlist
  return new Map(grouped(inside(p)).map(list => { if (list.length > 1 && p.order && !p.folder) list.sort((a, b) => spot(a, p) - spot(b, p)); return [oneOf(list), list]; }));
}

function numbers() {                             // after every change of a track
  const list = places();
  for (const p of list) p.fake = p.unsure = 0;
  for (const files of grouped(all)) for (const p of files.length > 1 ? new Set(files.flatMap(r => r.homes)) : files[0].homes) {
    const kind = kindOf(files.length > 1 ? oneOf(files.filter(r => r.homes.includes(p))) : files[0]);
    if (kind === 'fake' || kind === 'unsure') p[kind]++;
  }
  for (const { button: b, full, fake, unsure } of list) {
    const says = [fake && plural(fake, 'fake'), unsure && `${unsure} not sure`].filter(Boolean).join(', '), title = full + (says && `\n${says}`);
    if (b.title === title) continue;             // the numbers are in there too
    b.title = title; [...b.querySelectorAll('b')].forEach((e, i) => e.textContent = [fake, unsure][i] || '');
  }
}
function current() {
  for (const p of [...places(), acts]) { p.button.setAttribute('aria-current', p === at); p.button.tabIndex = [at, acts].includes(p) || at === acts && p === whole ? 0 : -1; }
}

function go(p, to = 'all') {                     // to another list. That is when the replaced ones leave
  const opens = p !== at;
  if (p.copy && opens) load(p);
  at = p; chip = to; adding = opened = false; cur = null;
  for (const r of all) r.kept = null;
  current(); render(); $('list').scrollTop = $('acts').scrollTop = 0;
  if (p !== acts) askOlds(); else if (opens) { askActs(); askOlds(); }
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

let tossing = null;                              // the copy that is being deleted, and since when
function drawToss() {                            // a changed file is compared first, and that may take a moment
  const b = $('toss'), slow = !!tossing && tossing.copy === at.copy && Date.now() - tossing.since >= 300;
  b.disabled = !!tossing;
  if (slow !== !!b.querySelector('.spin')) b.replaceChildren(slow ? el('span', 'spin') : icon('bin'), slow ? 'Deleting' : 'Delete this copy');
}
const stayed = (n, folder) => `${n === 1 ? '1 file stays' : `${n} files stay`} in the folder “${folder}”, because ${n === 1 ? 'it' : 'they'} may be another recording now`;
$('toss').onclick = async () => {
  const c = at, p = from(c);
  tossing = { copy: c.copy, since: Date.now() }; gigButton(); setTimeout(gigButton, 320);
  if (mine(c) && run.state === 'almost') { await pywebview.api.stop_getting_ready(); await follow(); }
  const stay = await pywebview.api.delete_copy(c.copy);
  tossing = null; gigButton();
  if (typeof stay === 'string') return say(stay);
  await copies();
  if (at === c || at.copy === c.copy) go(p || whole);
  if (!stay) return say('This copy is not there anymore');
  const { used = [], changed: others = [], ...other } = stay, gone = Object.values(other).flat(), rest = [used.length && `${plural(used.length, 'track')} that another program uses`, gone.length && `${plural(gone.length, 'track')} whose original is gone or was changed`].filter(Boolean);
  say(`The copy is deleted${rest.length ? `, apart from ${and(rest)}` : ''}.${others.length ? ` ${stayed(others.length, c.copy)}.` : ''} If you imported the copy, delete its playlist in rekordbox too. Then plug in your drives, and delete what is under File > Display All Missing Files.`, 20000);
};
