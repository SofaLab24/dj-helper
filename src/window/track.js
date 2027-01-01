// The right: one track

function info() {
  const r = onRight(), box = $('draw'), was = document.querySelector('.item.open');
  if (was !== cur?.box || !opened) was?.classList.remove('open');
  if (!r || !opened || adding) { opened = false; box.hidden = true; info.shows = info.path = ''; clearTimeout(info.t); return; }
  cur.box?.classList.add('open'); box.hidden = false;
  const [kind, text, more] = lastOf(r), before = oldOf(r), { twin, tells } = at === acts ? cur : {}, every = filesOf(r, twin), fresh = freshOf(r), shows = JSON.stringify([twin && cur.id, r.path, kind, text, more, r.state, r.said, r.job?.new, before, undoing, every.map(f => lineOf(f, fresh, twin && tells))]);
  if (shows === info.shows) return;
  const same = info.path === r.path, label = b => b.getAttribute('aria-label') || b.textContent, focus = box.contains(document.activeElement) && label(document.activeElement);
  info.shows = shows; info.path = r.path;
  const close = el('button', 'x'), head = el('h2', '', title(r)), line = el('div', 'say'), sentence = el('span');
  close.append(icon('x')); close.title = 'Close'; close.setAttribute('aria-label', 'Close'); close.onclick = shut;
  sentence.append(...verdict(r)); line.append(mark(r.state), sentence);
  const there = r.verdict !== 'MISSING', doubt = asks(r), act = el('div', 'two'), loose = kind === 'here';
  if (twin) act.append(button('big caps', '', 'Same track', () => sameTrack(cur.pair, 'same')), button('big caps', '', 'Another track', () => sameTrack(cur.pair, 'other')));
  else if (doubt) act.append(button('big caps go', '', 'Use new', () => answer(r, 'use')), button('big caps', '', 'Keep old', () => answer(r, 'keep')));
  else if (kind === 'busy') act.append(progress(text));
  else if (doubtful(r)) act.classList.add('three'), act.append(button('big caps', 'check', 'Good', () => answer(r, 'good')), button('big caps', 'x', 'Fake', () => answer(r, 'fake')));
  else if (kind === 'can' || kind === 'word' || kind === 'undo' && small(r)) act.append(upgrader(r, small(r) ? 'big caps' : 'big caps go'));
  const parts = [close, head, line], p = (text, cls = 'sm') => el('p', cls, text);
  if (r.bars) parts.push(picture(r, same));
  const facts = [r.bits && `${r.bits}-bit`, r.rate && `${r.rate / 1000} kHz`, r.date && `Added ${day.format(r.date * 1000)}`].filter(Boolean);
  if (facts.length && there) { const f = el('div', 'facts'); f.append(...facts.map(text => el('span', '', text))); parts.push(f); }
  if (['unsure', 'broken'].includes(r.state) && r.reason) parts.push(p(`${r.reason}.`.replace(/\.\.$/, '.')));
  if (twin) parts.push(p(cur.text, ''));
  else if (doubt || r.job?.text && settled(r) && (kind === 'word' || kind === 'can')) parts.push(p(r.job.text, doubt ? '' : 'sm'));
  if (!every.includes(r) && placeOf(r)) parts.push(p(placeOf(r).replace(/^(?!In )/, 'In ')));       // its file is gone
  if (every.length) {
    const list = el('div', 'files');
    list.setAttribute('role', 'list'); list.append(...every.map(f => fileLine(f, every.length > 1 && f.path === r.path, fresh, twin && tells)));
    parts.push(el('h3', '', 'Versions'), list);
  }
  if (act.childElementCount) parts.push(act);
  if (r.said && !r.copy && kind !== 'busy') parts.push(button('pill below', 'back', 'Undo', () => answer(r, '')));
  if (doubted(r)) parts.push(p(`${doubted(r)}.`));
  if (canUndo(r)) parts.push(button('pill below', 'back', r.became === 'Added' ? 'Undo, take it out again' : 'Undo, put the old one back', () => takeBack([r])), ...just.has(r.path) ? [p('In rekordbox, select it and choose Analyze Track.')] : []);
  if (r.state === 'fake' && !r.stops && !r.said && !r.copy && ['can', 'word', ''].includes(kind)) parts.push(button('set', 'check', "No, it's good", () => answer(r, 'good')));
  if (there || loose) parts.push(button('set', 'folder', 'Show the file', () => pywebview.api.reveal(loose ? r.job.new : r.path)));
  if (before?.why) parts.push(p(`The old version stays: ${before.why[0].toLowerCase()}${before.why.slice(1)}.`));
  else if (before) {
    const b = button('set', 'bin', `Delete the old version, ${space(before.size)}`, () => discard([before], !!before.cues, !!before.doubt));
    if (before.cues) parts.push(p(`The old version has ${plural(before.cues, 'cue')}.`));
    if (before.doubt && !doubted(r)) parts.push(p('The new one may be another version.'));
    b.title = `${before.old.split(/[\\/]/).at(-1)} goes to the Recycle Bin`; b.disabled = undoing; parts.push(b);
  }
  box.replaceChildren(...parts);
  if (!same) { box.scrollTop = 0; if (upgraded(r)) askOlds(150); }     // not for every track while going through the list with the keys
  if (focus !== false) ([...box.querySelectorAll('button')].find(b => label(b) === focus) || close).focus({ preventScroll: true });
}

// all files of the track, the best one first. library/versions.py says which ones belong together

let kin = new Map(), others = new Map(), cues = {}, doubles = [];      // doubles: the pairs that only the owner can decide about. path -> the paths of all files of its track, and what the app knows about files that aren't in the list. All without capitals
async function askVersions() {
  const list = all, turn = askVersions.turn = (askVersions.turn || 0) + 1;
  clearTimeout(askVersions.t);
  if (scan || folder !== LIBRARY) return;
  const found = await pywebview.api.versions();
  if (list !== all || turn !== askVersions.turn) return;
  const was = grouped(all).map(files => files.map(r => r.path)).join('|');
  kin = new Map(found.tracks.flatMap(paths => paths.map(p => [p.toLowerCase(), paths]))); others = new Map(found.files.map(f => [f.path.toLowerCase(), f])); cues = found.cues; doubles = found.asks;
  numbers(); pulse();
  if (at === acts || !adding && was !== grouped(all).map(files => files.map(r => r.path)).join('|')) render(); else info();
  if (found.working && !working()) askVersions.t = setTimeout(askVersions, 2000);      // while an upgrade or a gig works, nothing is compared. follow() asks again after that
}
async function sameTrack(pair, what) {           // the owner's answer: 'same', 'other', or '' to take it back
  const right = $('draw').contains(document.activeElement);
  askVersions.turn++; doubles = doubles.filter(d => d.pair !== pair); pulse(); drawActs();
  if (right && at === acts && acted.length) focusOn(cur || acted[0]);
  const why = await pywebview.api.same_track(pair, what);
  say(why || what && `You said it's ${what === 'same' ? 'the same track' : 'another track'}.`, 8000, !why && what && (() => sameTrack(pair, '')));
  await askVersions();
}
const freshOf = r => (asks(r) || folder !== LIBRARY && settled(r)) && r.job.new;       // the better one that isn't in its place yet
function filesOf(r, twin) {                      // twin: the other one of a question
  const paths = new Map(), add = path => path && paths.set(path.toLowerCase(), path), own = r.path.toLowerCase(), fresh = freshOf(r), rank = f => fresh && f.path === fresh ? 9 : fresh && f === r ? 8 : KEYS.bars(f) ?? -1;      // the new one and yours come first
  add(r.path); kin.get(own)?.forEach(add);
  if (twin) { add(twin.path); kin.get(twin.path.toLowerCase())?.forEach(add); }
  if (canUndo(r)) { add(r.was?.path); add(oldOf(r)?.old); }      // also when nobody knows if it's the same one
  add(fresh);
  return [...paths].map(([key, path]) => key === own ? r : all.find(x => x.path.toLowerCase() === key) || others.get(key) || { path, name: path.split(/[\\/]/).at(-1), bars: path !== fresh ? '' : /\.mp3$/i.test(path) ? '2' : '3', ...r.was?.path === path && { state: r.was.state } })
    .filter(f => f.verdict !== 'MISSING').sort((a, b) => rank(b) - rank(a));
}
function placeOf(f) {
  if (f.lists?.length) return and(homes(f).map(p => p.full));
  if (typeof f.copy === 'string' && f.copy) return `Copy ${f.copy}`;
  return f.folder || (folder === LIBRARY && f.copy !== true ? 'In no playlist' : '');
}
function lineOf(f, fresh, tells) {               // what it is, how big, where it is, and its cues. tells: how to tell the two of a question apart. fresh: the path of a better one that waits for the answer
  const n = cues[f.path.toLowerCase()], bad = { fake: ' fake', broken: ' broken' }[f.state];
  return [f.path, f.bars, format(f.name) + (bad || (f.kbps && !lossless(f) ? ` ${f.kbps}` : '')), f.size ? space(f.size) : '', [tells && f.seconds && tells(f), f.path === fresh && !f.lists?.length ? 'The new one' : placeOf(f), n && plural(n, 'cue')].filter(Boolean).join('. ')];
}
function fileLine(f, on, fresh, tells) {         // on: it's the one that the row in the list is about
  const [path, worth, text, size, where] = lineOf(f, fresh, tells), box = el('div', on ? 'file on' : 'file'), what = el('div', 'kind');
  what.append(el('b', '', text), el('span', 'sm', size)); box.setAttribute('role', 'listitem'); box.title = path;
  box.append(player(path, path), worth ? bars(worth) : el('span'), what, el('p', 'sm', where));
  return box;
}
function shut() { opened = false; info(); if (cur?.box) cur.box.focus({ preventScroll: true }); }

function picture(r, same) {                      // the sound over the length of the track, high notes at the top
  const box = el('div', 'spec');
  const draw = () => {
    const img = el('img'); img.src = r.image; img.alt = 'The sound of the track, high notes at the top';
    box.replaceChildren(img);
    if (!r.cutoff || !['FAKE', 'CHECK'].includes(r.verdict)) return;
    const gone = el('div', 'gone' + (r.verdict === 'CHECK' ? ' unsure' : ''));     // dots where sound is missing
    gone.style.height = (1 - Math.min(r.cutoff, 22) / 22) * 100 + '%';
    box.title = `Stops at ${r.cutoff.toFixed(1)} kHz. A real one reaches ${r.expected}`; box.append(gone);
  };
  if (r.image) { draw(); return box; }
  box.append(el('p', 'sm', 'Drawing'));
  clearTimeout(info.t);
  info.t = setTimeout(async () => {              // not for every track while going through the list with the keys
    const src = await pywebview.api.spectrogram(r.path);
    if (src) r.image = src;
    const now = onRight() === r && $('draw').querySelector('.spec');
    if (now && src) { now.replaceWith(picture(r)); } else if (now) now.replaceChildren(el('p', 'sm', 'No picture'));
  }, same ? 0 : 150);
  return box;
}
