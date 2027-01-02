// Activity: what the app is doing, what it needs from you, and what it did

const acts = { name: 'Activity', full: 'Activity', holds: [], folder: true, button: $('toActs') };     // shown in the middle, like a playlist
const ACTS = { all: ['All', () => true], ask: ['Needs you', a => a.part === 'Needs you'], run: ['Now', a => a.part === 'Now'],
  done: ['Done', a => a.state === 'done' && a.what !== 'gig'], gig: ['Gigs', a => a.what === 'gig'], no: ["Didn't work", a => a.state === 'failed'] };
let log = [], doings = [], acted = [];           // what the app wrote down, all of it with what is running, and what the chip shows of that
const deeds = new Map(), parts = new Map();      // id -> the one with its row, and the headings, so that a row stays the same one

const playlist = id => playlists.find(p => p.id === id);
const into = (what, id) => playlist(id) ? `${what}, ${playlist(id).name}` : what;
function deed(id, more) {
  if (!deeds.has(id)) deeds.set(id, { id });
  return Object.assign(deeds.get(id), { n: 1, state: '', r: null, new: '', was: '', now: '', text: '', word: '', back: [], paths: [], open: null, stop: null, again: null, twin: null }, more);
}

const search = s => ({ what: 'search', name: s.text, kind: into('Search', sought.get(s.text)), text: message(s), open: folder === LIBRARY ? () => toSearch(s.text) : null });
const coming = () => {                           // the new tracks that are on their way, also those that waited before the app was closed
  const shown = [...new Set((finding.new || []).flatMap(s => s.versions))], seen = new Set(shown.map(v => v.path));
  return [...shown.filter(v => v.active), ...(finding.waiting || []).filter(v => !seen.has(v.path) && v.adds?.state !== 'failed')];
};
function live() {                                // what waits for an answer, and then what is running
  const tracks = run.tracks || [], list = [], ears = run.state === 'almost', todo = tracks.filter(t => ears ? t.ask : t.state !== 'ready' && !t.ask);
  if (alive() && gigging()) list.push(deed('gig', { part: ears ? 'Needs you' : 'Now', what: 'gig', name: run.name, kind: run.folder ? `Gig, copy for ${run.kind}` : 'Gig', n: todo.length || 1,
    word: stopping ? 'Stopping' : run.state === 'rekordbox' ? 'Waiting' : `${gigShare()}%`, text: run.text, stop, open: () => openGig({ view: 'run' }) }));
  for (const s of finding.new || []) if (searching(s)) list.push(deed(`search ${s.text}`, { ...search(s), part: 'Now', word: s.state === 'waiting' ? 'Waiting' : s.files ? plural(s.files, 'file') : 'Searching', stop: () => endSearch(s.text) }));
  for (const v of coming()) list.push(deed(`new ${v.path}`, { part: 'Now', what: 'new', name: v.name, kind: into('New', v.adds?.playlist), word: onItsWay(v), text: v.adds?.text || v.text, stop: () => drop(v) }));
  if (alive() && !gigging()) for (const t of tracks) {
    const ask = unifying() ? t.ask === 'same' : t.ask === 'new', r = known(t.path);
    if (t.state === 'ready' || !ask && !working()) continue;
    const stop = ask || stopping ? null : () => stopTrack(t.path);
    if (unifying()) list.push(deed(`unify ${t.path}`, { stop, part: ask ? 'Needs you' : 'Now', what: 'same_run', name: called(t.path), kind: ask ? t.text : t.olds?.length ? 'Same file everywhere' : 'Convert to AIFF', r, as_: t.as_, was: t.was || '', now: t.as_ === 'AIFF' ? '3' : '2', word: word(t), text: t.text }));
    else list.push(deed(`up ${t.path}`, { stop, part: ask ? 'Needs you' : 'Now', what: 'upgrade', name: called(t.path), kind: run.goal?.into === 'loose' ? 'Download' : into('Upgrade', t.place), r, new: t.new, was: r?.bars || '', now: ask ? /\.mp3$/i.test(t.new) ? '2' : '3' : '', word: word(t), text: t.text }));
  }
  for (const s of reminders()) list.push(deed(`cues ${s.winner.path}`, { part: 'Needs you', what: 'cues', name: title(s.olds.find(staysToo)), kind: nowHas(s), r: s.winner, was: s.olds.map(f => f.bars).find(b => b !== s.winner.bars) || '', now: s.winner.bars, s }));
  for (const { pair, paths, same } of doubles) {      // two files that may be the same track
    const [r, twin] = paths.map(known), long = r && twin && [r, twin].map(x => length(x.seconds)), differ = long && title(r) !== title(twin);
    const artist = long && /^.+? - /.exec(title(r))?.[0], rest = x => artist && title(x).startsWith(artist) ? title(x).slice(artist.length) : title(x);      // where the names differ is at the end, so that must not be cut off
    if (long) list.push(deed(`same ${pair}`, { part: 'Needs you', what: 'same', name: differ ? `${title(r)} or ${rest(twin)}` : title(r), pair, r, twin, tells: x => [differ && rest(x), length(x.seconds)].filter(Boolean).join(', '), kind: `2 versions, ${long[0] === long[1] ? `both ${long[0]}` : and(long)}`,
      text: same ? 'They sound the same, but the names are different.' : 'The name fits, but the sound may be different. Listen to both.' }));
  }
  return list.sort((a, b) => (b.part === 'Needs you') - (a.part === 'Needs you'));
}
function finished() {                             // what is finished, the newest first, and at the end what was done before the app wrote it down
  const seen = new Set(), told = new Set(log.flatMap(e => [e.path, ...e.paths]));
  const days = when => { const d = new Date(when * 1000), n = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5); return n < 1 ? 'Today' : n === 1 ? 'Yesterday' : day.format(d); };
  const over = folder !== LIBRARY ? [] : (finding.new || []).filter(s => !searching(s) && !s.versions.some(used)).map(s => {        // once something was taken from it, that is in the list
    const n = s.versions.length + (s.more || 0), none = s.state === 'stopped' ? 'Stopped' : s.worse ? `Only as ${and(s.kinds)}` : 'Nobody has it';
    return { when: s.asked, a: deed(`search ${s.text}`, { ...search(s), part: days(s.asked), state: n ? 'done' : 'failed', word: n ? plural(n, 'version') : '', text: n ? message(s) : none, again: n ? null : () => toSearch(s.text, true) }) };
  });
  const list = log.map(e => {
    const r = known(e.path), lists = e.place && !['upgrade', 'same', 'convert', 'both'].includes(e.what) ? [e.place] : null, p = playlist(e.place), gig = e.what === 'gig', failed = e.state === 'failed', loose = e.into === 'loose';      // a better one went into every playlist, and a loose one into none
    const back = failed && !gig || loose ? [] : (gig ? e.paths.map(known) : [r]).filter(r => r && canUndo(r, lists) && !seen.has(r.path + lists)), c = gig && !failed && e.into === 'copy' && lines.find(c => c.playlist === e.place && !c.state && c.kind === e.text && (!e.path || c.copy === e.path));
    for (const r of back) seen.add(r.path + lists);        // only the last one can be taken back
    const again = !failed ? null : gig ? p && (() => choose(p, lines.find(c => c.copy === e.path)?.goal)) : e.what === 'new' ? folder === LIBRARY && (() => { go(p || whole); toNew(e.name); }) : e.what === 'same' ? null : e.what === 'convert' ? r && toAiff(r) && !busy(r) && !asks(r) && (() => convertTracks([r], e.place)) : r && loose === (folder !== LIBRARY) && (can(r) || small(r)) && !busy(r) && !asks(r) && (() => upgrade([r], e.place));
    return { when: e.when, a: deed(e.id, { ...e, part: days(e.when), r, back, lists, again, kind: gig ? failed && !e.paths.length ? 'Gig' : e.into === 'copy' ? `Gig, copy for ${e.text}` : 'Gig, changed' : e.what === 'convert' ? (failed ? 'Convert to AIFF' : 'Converted to AIFF') : e.what === 'same' ? 'Same file everywhere' : loose ? 'Download' : into({ new: 'New', both: 'Kept both' }[e.what] || 'Upgrade', e.place), open: c && (() => lastPage(c)) }) };
  }).concat(over).sort((a, b) => b.when - a.when).map(x => x.a);
  if (alive() && gigging()) for (const t of run.tracks) told.add(t.new);       // it's written down when the gig is over
  for (const r of all) if (!told.has(r.path) && canUndo(r, null)) {
    const lists = r.undo.at(-1), what = { Added: 'New', Converted: 'Converted', Same: 'Same file everywhere' }[r.became] || 'Upgrade';
    list.push(deed(`before ${r.path}`, { part: 'Earlier', what: 'before', state: 'done', name: title(r), kind: lists.length === 1 ? into(what, lists[0]) : what, r, now: r.bars, back: [r], lists: null }));
  }
  return list;
}
function* undoable({ paths, lists }) {           // one after the other, because what was upgraded and then converted is only there again after the first Undo
  for (const path of paths) { const r = known(path); if (r && canUndo(r, lists)) yield r; }
}
async function lastPage(c) {
  if (mine(c) && run.state === 'done') return openGig({ view: 'run' });
  await load(c);
  if (at === acts && lines.includes(c)) openGig({ view: 'old', c });
}
const count = (list, part) => list.filter(a => a.part === part).reduce((sum, a) => sum + a.n, 0);

function pulse() {                               // the line on the left
  const now = live(), left = count(now, 'Now'), ears = count(now, 'Needs you'), [sign, spin, , b] = $('toActs').children;
  sign.toggleAttribute('hidden', !!left); spin.hidden = !left;
  b.textContent = left ? `${left} left` : ears ? needsYou(ears) : ''; b.className = left ? 'busy' : 'ears';
}
async function askActs() {
  const turn = askActs.turn = (askActs.turn || 0) + 1, list = await pywebview.api.activity();
  if (turn !== askActs.turn) return;
  log = list || []; drawActs();
}

function drawActs() {                            // only what is different. What is under the mouse stays there
  if (at !== acts || adding) return;
  const now = live(), left = count(now, 'Now'), ears = count(now, 'Needs you'), box = $('acts'), had = box.contains(document.activeElement) && cur, i = acted.indexOf(cur);
  doings = [...now, ...finished()]; acted = doings.filter(ACTS[chip][1]);
  for (const [id, a] of deeds) if (!doings.includes(a)) deeds.delete(id);
  const listen = now.some(a => a.part === 'Needs you' && !['same_run', 'cues'].includes(a.what));
  $('about').textContent = [left && `${left} left`, ears && (listen ? needs(ears) : needsYou(ears))].filter(Boolean).join(', ') || 'Nothing is running';
  $('stopAll').hidden = !left; $('stopAll').disabled = stopping || quitting; $('stopAll').lastChild.data = stopping || quitting ? 'Stopping' : 'Stop all';
  chips(); drawSame(); drawBin();
  const items = [...$('doings').querySelectorAll('.item')], top = e => e.getBoundingClientRect().top;
  const hold = items.find(e => e.matches(':hover')) || had?.box || box.scrollTop && items.find(e => top(e) >= top(box)), held = hold ? items.slice(items.indexOf(hold)).map(e => [e, top(e)]) : [];
  let part = '';
  fill($('doings'), acted.flatMap(a => {
    if (!parts.has(a.part)) parts.set(a.part, el('h3', 'part', a.part));
    const head = a.part === part ? [] : [parts.get(part = a.part)];
    paintDeed(a);
    return [...head, a.box];
  }));
  $('noActs').hidden = !!acted.length;
  const stays = held.find(([e]) => e.isConnected);
  if (stays) box.scrollTop += top(stays[0]) - stays[1];
  settleCur();
  if (had && cur !== had && acted.length) focusOn(acted[Math.min(i, acted.length - 1)]);
  info();
}

function ends(a) {                               // the last column: what it is, a text, and what is under the mouse
  if (a.back.some(r => r.doing)) return ['busy', 'Undoing', ''];
  if (a.part === 'Needs you') return a.what === 'gig' ? ['almost', needs(a.n), a.text] : [a.what === 'same' ? 'same' : a.what === 'same_run' ? 'ask_same' : a.what === 'cues' ? 'cues' : 'ask', '', a.text];
  if (a.part === 'Now') return [a.stop && a.word !== 'Stopping' ? 'stop' : 'busy', a.word, a.text];
  if (a.word && a.what === 'search') return ['found', a.word, a.text];
  if (a.state === 'failed') return [a.back.length ? 'half' : a.again ? 'again' : 'word', a.text, a.text];      // half: a gig that ended too early
  if (a.into === 'loose') return [a.path ? 'here' : '', '', a.path];
  return [a.back.length ? a.what === 'gig' ? 'all' : 'undo' : a.open ? 'ready' : '', ...a.back.length && a.what === 'upgrade' ? [a.text, a.back.map(doubted).join('')] : ['', '']];
}
function paintDeed(a) {
  const [what, text, more] = ends(a), shows = JSON.stringify([a.name, a.kind, a.was, a.now, !!a.r]), end = JSON.stringify([what, text, more]);
  if (!a.box) {
    a.box = el('div', 'r item'); a.box.r = a; a.box.setAttribute('role', 'row'); a.box.tabIndex = -1;
    for (const cls of ['name', 'sm cut', 'then', 'last']) { const c = el('span', cls); c.setAttribute('role', 'gridcell'); a.box.append(c); }
    a.shows = a.ends = ''; pressable(a);
  }
  const [name, kind, quality, last] = a.box.children;
  if (shows !== a.shows) {
    a.shows = shows;
    name.replaceChildren(el('span', '', a.name)); name.title = a.name; kind.textContent = kind.title = a.kind;
    quality.replaceChildren(...a.was && a.now ? [group('before', bars(a.was), '\u2192')] : [], ...a.now || a.was ? [bars(a.now || a.was)] : []);
  }
  if (end === a.ends) return;
  const [before] = JSON.parse(a.ends || '[""]'), wheel = last.querySelector('.spin');
  a.ends = end;
  if (before === what && wheel) { wheel.nextSibling.data = text; last.title = more; return; }       // the wheel goes on turning, and the button stays
  const b = (id, word, act) => button('pill', id, word, act), why = () => group('word', el('span', 'sm cut', text));
  const play = () => { const p = player(a.new, a.name); p.className = 'pill play'; p.title = 'Play new'; p.setAttribute('aria-label', `Play new: ${a.name}`); return p; };
  const all_ = () => b('back', 'Undo all', () => takeBack(undoable(a), a.lists, true));
  const use = what => () => answer(a.r || { path: a.id.slice(a.id.indexOf(' ') + 1) }, what);
  put(a, last, { busy: () => [progress(text)], stop: () => { const g = progress(text); g.append(b('stop', 'Stop', () => a.stop())); return [g]; }, almost: () => [group('', el('span', 'sm', text), b('', 'Almost', () => a.open()))],
    ask: () => [group('', play(), b('', 'Use new', use('use')), b('', 'Keep old', use('keep')))], ask_same: () => [group('', b('', `${a.as_} everywhere`, use('use')), b('', 'Keep both', use('keep')))], cues: () => [group('', b('', a.s.label, () => sameEverywhere([a.s], null)), b('', 'Keep both', () => keepBoth(a.s)))], same: () => [group('', b('', 'Same track', () => sameTrack(a.pair, 'same')), b('', 'Another track', () => sameTrack(a.pair, 'other')))], word: () => [why()], again: () => [why(), group('shy again', b('again', 'Try again', () => a.again()))],
    undo: () => [group('', ...text ? [el('span', 'sm', text)] : [], b('back', 'Undo', () => takeBack(a.back, a.lists)))], all: () => [group('', all_())], half: () => [why(), group('shy again', ...a.again ? [b('again', 'Try again', () => a.again())] : [], all_())], here: () => [group('', b('folder', 'Show the file', async () => { await pywebview.api.reveal(a.path); askActs(); }))],       // without a button when it's gone by now
    ready: () => [group('', b('check', 'Gig-ready', () => a.open()))], found: () => [group('', b('search', text, () => a.open()))] }[what]?.() || [], more);
}

function drawSame() {                            // the button for all tracks whose playlists use different files
  const list = sameTodo(), b = $('same');
  b.hidden = !list.length; b.disabled = working() || undoing; b.onclick = () => sameEverywhere(list, null);
  b.title = `Put the best file of ${plural(list.length, 'track')} into every playlist that has it`;
  b.replaceChildren(icon('same', 'yes'), `Same file everywhere ${list.length}`);
}
function drawBin() {                             // the button for all old versions
  const them = working() ? [] : olds.filter(o => !o.why), old = them.filter(o => !o.more && !o.doubt), cues = them.filter(o => o.more).length, doubts = them.length - old.length - cues, size = space(old.reduce((sum, o) => sum + o.size, 0)), b = $('bin');
  b.hidden = !old.length; b.disabled = undoing; b.onclick = () => discard(old);
  b.title = `${plural(old.length, 'file')}, ${size}, for the Recycle Bin${cues ? `. ${plural(cues, 'old version')} with more cues ${cues === 1 ? 'stays' : 'stay'}` : ''}${doubts ? `. ${plural(doubts, 'old version')} ${doubts === 1 ? 'stays' : 'stay'}, because ${doubts === 1 ? 'it' : 'they'} may not be the same track` : ''}`;
  if (binning) return b.lastChild.replaceChildren('Deleting');
  b.lastChild.replaceChildren('Delete ', el('span', 'weight', old.length > 1 ? `${old.length} ` : 'the '), old.length > 1 ? 'old versions' : 'old version', el('span', 'weight', `, ${size}`));      // how many and how big only when there is room
}
$('toActs').onclick = () => go(acts);
$('stopAll').onclick = () => { const paths = coming().map(v => v.path); if (working()) stop(); if ((finding.new || []).some(searching)) quit(); else if (paths.length) quit(paths); };
