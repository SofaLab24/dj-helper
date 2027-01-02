// Get gig-ready: the export window. gig/plan.py decides what happens to each track

const SOUNDS = [['MP3 320', '2'], ['320+', 'up'], ['Lossless', '3']];
const DOES = [['', 'same', 'stay'], ['mp3', 'swap', 'to MP3'], ['aiff', 'swap', 'to AIFF'], ['find', 'up', 'upgrade'], ['ask', '', 'for your ears']];
const called = path => title({ name: path.split('\\').at(-1) });
const known = path => all.find(r => r.path === path);

const changed = p => mine(p) && !p.copy && run.state === 'done' && run.goal.into === 'here' && !past;       // its last steps are still to do
const copyOf = () => run.folder && made.find(c => c.folder === run.folder);
const hasCopy = plan => !!(plan && made.some(c => c.folder === plan.copy));      // Start updates that copy
const gigShare = () => Math.floor((run.done || 0) / (run.total || 1) * 100);      // like the ring
function gigButton() {                           // what it says depends on the last run
  const b = $('toGig'), now = mine(at) && !scan, share = now && working() ? gigShare() : null;
  const what = share != null ? ['', `${share}%`] : now && run.state === 'almost' ? ['warn', 'Almost'] : at.copy && !at.state || changed(at) ? ['ready', 'Gig-ready'] : ['go', 'Get gig-ready'];
  b.hidden = adding || !!scan || folder !== LIBRARY || at === whole || !!at.folder || what[0] === 'go' && !!at.copy && !from(at) || !!at.copy && tossing?.copy === at.copy;
  $('toss').hidden = adding || !at.copy || at.state === 'working' || share != null; drawToss();
  const shows = what.join();
  if (shows === gigButton.shows) return;
  gigButton.shows = shows;
  b.className = `big caps ${what[0]}`; b.replaceChildren(share != null ? el('span', 'spin') : what[0] === 'warn' ? '' : icon(what[0] === 'ready' ? 'check' : 'deck'), what[1]);
}
$('toGig').onclick = async () => {
  if (changed(at) || mine(at) && (alive() || at.copy && !at.state && run.state === 'done')) return openGig({ view: 'run' });
  if (!at.copy || at.state) return choose(at.copy ? from(at) : at, at.goal);
  const c = at;
  await load(c);
  if (at === c && at.copy) openGig({ view: 'old', c });
};
function openGig(what) {
  gig = { asked: new Set(), ...what };
  drawGig(true); banner();
  if (!$('gig').open) { $('gig').append($('said')); $('gig').showModal(); }        // nothing outside of it can be seen or pressed
}
function shutGig() { $('gig').close(); gone(); }
$('gigClose').onclick = shutGig;
$('gig').onclose = gone;                         // also after Esc. It comes late, so the window may be open again already
function gone() { if (!$('gig').open) { $('window').append($('said')); gig = null; haunt(); banner(); } }

function haunt() {                               // the dashed line where the new copy will be
  const c = gig?.view === 'set' && gig.plan?.goal.into === 'copy' && gig.plan.copy, name = c && !lines.some(l => l.copy === c) ? c : '';
  if (name === (ghost?.name || '')) return;
  ghost = name ? { name, p: gig.p, line: el('div', 'pl ghost') } : null;
  if (ghost) { ghost.line.append(icon('deck'), el('span', 'cut', gig.plan.kind)); ghost.line.title = name; ghost.line.style.paddingLeft = indent(gig.p.depth, true); }
  place(); ghost?.line.scrollIntoView({ block: 'nearest' });
}

async function choose(p, change = null) {        // the settings. change: what was clicked, the rest is like the last time
  if (gig?.view !== 'set') openGig({ view: 'set', p, plan: null, why: '' });
  const mineNow = gig, turn = gig.turn = (gig.turn || 0) + 1, goal = change && { ...gig.plan?.goal, ...change };
  const plan = await pywebview.api.plan(p.id, goal);
  if (gig !== mineNow || turn !== gig.turn) return;       // closed, or something else was clicked since
  const first = !gig.plan && !gig.why;
  gig.plan = typeof plan === 'string' ? null : plan; gig.why = ''; gig.none = typeof plan === 'string' ? plan : '';
  drawGig(); haunt();
  if (first) $('gigBody').querySelector('.start').focus({ preventScroll: true });
}
const searched = t => t.do === 'find' && !t.too;      // too: there is a better file already, and these leave their playlists for it as well
async function start(p, plan, alone = false) {
  const skip = () => start(p, plan, true);
  again = () => start(p, plan);
  if (!alone && refused && plan.tracks.some(searched)) return login(refused, skip);
  const open = gig?.view === 'set' && gig;
  if (open) { open.starts = true; drawGig(); }
  const why = await pywebview.api.get_ready(p.id, plan.goal, alone);
  if (open) open.starts = false;
  if (why) {
    if (open && gig === open) { gig.why = why === 'login' ? '' : why; drawGig(); } else if (why !== 'login') say(why);
    return why === 'login' ? login('', skip) : undefined;
  }
  begun({ playlist: p.id, name: p.name, goal: plan.goal, folder: plan.goal.into === 'copy' ? plan.copy : '', kind: plan.kind, tracks: [], done: 0, total: 0 });
  if (open && gig === open) openGig({ view: 'run' });
  haunt(); await follow();
}
function gigOver() {
  if (at.copy && at.copy === run.folder) load(at);
  const open = gig?.view === 'run';
  if (run.login) { const p = from(run), { goal, folder, kind, tracks } = run, plan = { goal, copy: folder, kind, tracks }; refused = run.text; again = () => p && start(p, plan); return login(refused, p && (() => start(p, plan, true))); }
  const diff = copyDiff(copyOf());
  if (run.state === 'stopped') { if (open) shutGig(); say('Stopped. Start again to go on'); }
  else if (!open && run.state !== 'failed') say(run.state === 'done' ? (diff ? diff.replace('The playlist', () => run.name) : `${run.name} is gig-ready`) : `${run.name} needs your ears${at === acts ? '' : ': look in Activity'}`);
  if (run.stays && ['done', 'almost'].includes(run.state)) say(`${run.name} ${run.state === 'done' ? 'is gig-ready' : 'needs your ears'}. ${stayed(run.stays, run.folder)}.`, 20000);
}

function drawGig(anew) {                         // only when something is different, and the focus stays
  if (!gig) return;
  const shows = JSON.stringify([gig.view, gig.plan, gig.none, gig.why, gig.starts, gig.view === 'set' && hasCopy(gig.plan), gig.view === 'run' && run, gig.view === 'run' && copyDiff(copyOf()), stopping, gig.c?.copy]);
  if (shows === gig.shows && !anew) return;
  gig.shows = shows;
  if (run.state === 'almost') for (const t of run.tracks) if (t.ask) gig.asked.add(t.path);
  const box = $('gigBody'), focus = box.contains(document.activeElement) && document.activeElement, top = box.querySelector('.many')?.scrollTop || 0;
  const words = b => b.getAttribute('aria-label') || b.firstChild?.textContent || b.textContent;      // of Start without the minutes
  const which = focus && words(focus), [heading, ...nodes] = gig.view === 'set' ? drawSettings() : gig.view === 'old' ? drawReady(gig.c.copy, 'copy', oldLeft(gig.c)) : drawRun();
  $('gigTitle').textContent = heading; box.replaceChildren(...nodes);
  if (box.querySelector('.many')) box.querySelector('.many').scrollTop = top;
  if (focus) ([...box.querySelectorAll('button, select')].find(b => !b.disabled && words(b) === which) || $('gigClose')).focus({ preventScroll: true });
}
const node = (tag, cls, ...nodes) => { const e = el(tag, cls); e.append(...nodes); return e; };
const sounds = r => r.verdict === 'MISSING' ? 'the file is gone' : r.state === 'broken' ? "can't be read" : r.stops ? `stops at ${length(r.stops)}` : r.said === 'fake' ? "you said it's fake" : `sounds like ${r.level}`;
function oldLeft(c) {                            // the saved reasons first, then anything else that looks bad or went missing since
  const by = new Map((c.tracks || []).map(r => [(r.original || r.path).toLowerCase(), r])), seen = new Set();
  const rows = (c.left || []).map(t => {
    const a = t.new && t.new.toLowerCase(), b = t.path.toLowerCase(), r = (a && by.get(a)) || by.get(b);
    if (a) seen.add(a);
    seen.add(b);
    if (r?.verdict === 'MISSING') return ['broken', called(t.path), 'the file is gone'];
    const state = r?.state || t.mark || (t.new ? 'good' : '');
    return [state, called(t.path), t.text];
  });
  for (const r of c.tracks || []) {
    if (seen.has((r.original || r.path).toLowerCase())) continue;
    if (['fake', 'low', 'broken'].includes(r.state) && (r.bars !== '2' || r.said)) rows.push([r.state, title(r), sounds(r)]);
  }
  return rows;
}

function drawSettings() {
  const { p, plan, none, why, starts } = gig, goal = plan?.goal, tile = (name, inside, under) => node('div', 'tile', el('span', 'sm caps', name), inside, under);
  const opt = (sign, text, key, value, no = '') => { const b = node('button', 'opt', sign, text); b.type = 'button'; b.disabled = !goal || !!no; b.title = no; b.setAttribute('aria-pressed', goal?.[key] === value); b.onclick = () => choose(p, { [key]: value }); return b; };
  const tree = cls => { const t = node('span', 'tree', el('i'), el('i', cls), el('i')); t.setAttribute('aria-hidden', true); return t; };
  const sign = worth => { const s = bars(worth); s.title = ''; s.setAttribute('aria-hidden', true); return s; };
  const everywhere = new Set(goal?.into === 'here' ? plan.tracks.filter(t => ['find', 'aiff', 'mp3'].includes(t.do)).flatMap(t => [t.path, ...t.too || []]) : []);       // a new file goes into every playlist that has the old one
  const change = playlists.filter(x => x === p || !x.folder && inside(x).some(r => everywhere.has(r.path)));
  const select = el('select'), sizes = el('span', 'sm'), result = el('span', 'sm cut', !goal ? '' : goal.into === 'copy' ? plan.copy : change.length > 1 ? `Changes ${change.length} playlists` : `${p.name} changes`);
  select.append(...choice.players.map(name => new Option(name, name)), new Option('Every player', '')); select.value = goal ? goal.player : ''; select.disabled = !goal;
  select.setAttribute('aria-label', 'Player'); select.onchange = () => choose(p, { player: select.value });
  if (plan) sizes.append(`${space(bytes(inside(p)))} \u2192 `, el('b', '', space(plan.size)));
  result.title = change.length > 1 ? and(change.map(x => x.full)) : result.textContent;
  const what = node('div', 'what', ...plan ? DOES.map(([does, id, text]) => [plan.tracks.filter(t => t.do === does).length, id, text]).filter(([n]) => n)
    .map(([n, id, text]) => node('div', '', id ? icon(id) : mark('unsure'), el('b', '', n), n === 1 && text === 'stay' ? 'stays' : text)) : [el('p', '', none)]);
  const go = button('big caps go start', '', 'Start', () => start(p, plan));
  if (plan) go.append(el('span', '', plan.seconds < 60 ? 'less than a minute' : `${goal.sound === 'Lossless' && plan.tracks.some(searched) ? 'at least' : 'about'} ${Math.round(plan.seconds / 60)} min`));
  go.disabled = !plan?.tracks.length || !!starts;
  const wrong = el('p', 'wrong', why); wrong.setAttribute('role', 'alert'); wrong.hidden = !why;
  return [`Get ${p.name} gig-ready`, node('div', 'tiles', tile('Player', node('div', '', icon('player', 'drawn')), select), tile('Sound', node('div', '', ...SOUNDS.map(([text, worth]) => opt(sign(worth), text, 'sound', text))), sizes),
    tile('Playlist', node('div', '', opt(tree('new'), hasCopy(plan) ? 'Update copy' : 'New copy', 'into', 'copy'), opt(tree('chg'), 'Change it', 'into', 'here', goal?.sound === 'MP3 320' ? 'MP3 320 is always a copy' : '')), result)), what, wrong, go];
}

const redo = () => { const p = from(run); gig = null; choose(p); };
function drawRun() {
  const name = run.folder || run.name || '', asked = run.tracks?.filter(t => t.ask || working() && gig.asked.has(t.path) && t.state !== 'ready') || [];
  const news = working() && run.text ? [el('p', `now${run.state === 'rekordbox' ? ' warn' : ''}`, run.text)] : [];
  if (run.state === 'failed') {
    return [name, el('p', 'wrong', run.text), ...from(run) ? [node('div', 'two', button('big caps go', 'again', 'Try again', redo))] : []];
  }
  if (run.state === 'almost' || working() && gig.asked.size && asked.some(t => t.ask)) return [name, el('span', 'stamp ears caps', 'Almost'), ...news, node('div', 'many', ...asked.map(question))];
  if (run.state === 'done') return drawReady(run.folder, run.goal.into, run.tracks.filter(t => t.text).map(t => [known(t.new)?.state || (t.new ? 'good' : known(t.path)?.state), called(t.path), t.text]), copyDiff(copyOf()));
  const now = ['converting', 'checking', 'downloading', 'looking'].map(state => run.tracks?.find(t => t.state === state)).find(Boolean), over = run.tracks?.length && run.tracks.every(t => portion(t) >= .95);
  const ring = el('div', 'ring'), circle = colour => { const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); for (const [k, v] of Object.entries({ cx: 75, cy: 75, r: 68, stroke: `var(--${colour})`, pathLength: 100 })) c.setAttribute(k, v); return c; };
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), part = circle('go');
  part.setAttribute('stroke-dasharray', `${run.total ? run.done / run.total * 100 : 0} 100`); svg.setAttribute('viewBox', '0 0 150 150'); svg.setAttribute('aria-hidden', true); svg.append(circle('off'), part);
  ring.append(svg); if (run.total) ring.append(node('b', '', String(run.done), el('small', '', `of ${run.total}`)));
  const doing = now ? { converting: 'Converting', checking: 'Checking' }[now.state] || 'Finding a better one' : over ? 'Almost there' : 'Preparing';
  const halt = button('big caps', 'stop', stopping ? 'Stopping' : 'Stop', stop), line = el('div', 'cut', now ? called(now.path) : '');
  halt.disabled = stopping; line.title = line.textContent;
  const skip = button('big caps', '', 'Skip', async () => { skip.disabled = true; await pywebview.api.skip_soulseek(); await follow(); });
  return [name, node('div', 'run', ring, node('div', '', ...run.state === 'rekordbox' ? [] : [el('span', 'sm', doing), line], ...news, node('div', 'two', halt, ...run.state === 'working' && run.text && !stopping ? [skip] : [])))];        // it only says something then when Soulseek is down
}
function question(t) {                           // what only the owner can decide
  const name = called(t.path), old = known(t.path), listen = (word, path) => { const b = button('pill', 'play', word, () => pywebview.api.play(path)); b.setAttribute('aria-label', `${word}: ${name}`); return b; };
  const act = (id, word, what) => {
    const b = button('pill', id, word, async () => { for (const x of row.querySelectorAll('button')) x.disabled = true; await answer(t, what); drawGig(true); });
    b.setAttribute('aria-label', `${word}: ${name}`);
    return b;
  };
  const text = node('div', '', el('div', 'cut', name), el('div', 'sm', t.ask ? t.text : '')), row = el('div', 'none'), there = old?.verdict !== 'MISSING';
  text.firstChild.title = name;
  const yes = act('check', 'Good', 'good'), no = act('x', 'Fake', 'fake'), use = act('', 'Use new', 'use');
  use.classList.add('gap');
  row.append(...t.ask === 'sound' ? [player(t.path, name), mark('unsure'), text, yes, no] : [el('span', 'play'), mark('unsure'), text, ...!t.ask ? [progress(word(t), 'doing')]
    : [...there ? [listen('Old', t.path)] : [], listen('New', t.new), use, act('', 'Keep old', 'keep')]]);
  return row;
}
function drawReady(copy, into, left, diff = '') {           // the stamp (or why it changed), what is left to do in rekordbox, and the tracks that aren't as good as the others
  const step = (n, ...nodes) => node('div', '', el('b', '', n), node('span', '', ...nodes)), first = button(`big caps${diff ? '' : ' go'}`, '', '', () => pywebview.api.open_rekordbox());
  first.append(el('b', '', 1), 'Open rekordbox');
  const top = diff ? node('div', 'now fresh', el('span', '', diff), ...from(run) ? [button('big caps go', 'again', 'Start again', redo)] : []) : el('span', 'stamp caps', 'Gig-ready');
  return [copy || run.name, top, node('div', 'steps', choice.rekordbox ? first : step(1, 'Open rekordbox'),
    into === 'copy' ? step(2, 'File > Import > Import Playlist', button('pill', 'folder', 'Show the file', () => pywebview.api.show_copy(copy))) : step(2, 'select the new tracks, analyze'), step(3, 'export to your stick')),
    ...into === 'here' && from(run) ? [node('div', 'two', button('pill', 'again', 'Start again', redo))] : [],
    ...left.length ? [node('div', 'many', ...left.map(([state, name, text]) => { const line = el('span', 'cut', name), why = el('span', 'sm cut', text); line.title = name; why.title = text; return node('div', 'none', state ? mark(state) : '', line, why); }))] : []];
}
