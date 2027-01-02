// The right: one track

function info() {
  const r = onRight(), box = $('draw'), was = document.querySelector('.item.open');
  if (was !== cur?.box || !opened) was?.classList.remove('open');
  if (!r || !opened || adding) { opened = false; box.hidden = true; info.shows = info.path = ''; clearTimeout(info.t); return; }
  cur.box?.classList.add('open'); box.hidden = false;
  const [kind, text, more] = lastOf(r), before = oldsOf(r), goes = before.filter(o => !o.why), notes = new Map(before.map(o => [o.old.toLowerCase(), o.why ? `Stays: ${o.why[0].toLowerCase() + o.why.slice(1)}` : o.doubt])), { twin, tells } = at === acts ? cur : {}, every = filesOf(r, twin), fresh = freshOf(r), same = !twin && sameInfo(r), put = same && same.both && same.winner.both && !(same.winner === r && canUndo(r));      // put: Keep both put the new file into a playlist, maybe into another one than this
  const mySaid = !twin && !r.copy ? toldPairs.filter(s => s.paths.some(p => every.some(f => f.path.toLowerCase() === p.toLowerCase()))) : [];
  const shows = JSON.stringify([twin && cur.id, r.path, kind, text, more, r.state, r.said, r.job?.new, r.job?.ask, r.job?.as_, r.many, same?.label, same?.both, put, mySaid, before, undoing, binning, every.map(f => lineOf(f, fresh, twin && tells))]);
  if (shows === info.shows) return;
  const sameTrack_ = info.path === r.path, label = b => b.getAttribute('aria-label') || b.textContent, focus = box.contains(document.activeElement) && label(document.activeElement);
  info.shows = shows; info.path = r.path;
  const close = el('button', 'x'), head = el('h2', '', title(r)), line = el('div', 'say'), sentence = el('span');
  close.append(icon('x')); close.title = 'Close'; close.setAttribute('aria-label', 'Close'); close.onclick = shut;
  sentence.append(...verdict(r)); line.append(mark(r.state), sentence);
  const there = r.verdict !== 'MISSING', doubt = asks(r), act = el('div', 'two'), loose = kind === 'here';
  const showConvert = !twin && !doubt && kind !== 'busy' && !doubtful(r) && !same && (kind === 'convert' || (kind === 'word' || kind === 'undo') && toAiff(r));
  if (twin) act.append(button('big caps', '', 'Same track', () => sameTrack(cur.pair, 'same')), button('big caps', '', 'Another track', () => sameTrack(cur.pair, 'other')));
  else if (doubt) act.append(button('big caps go', '', r.job.ask === 'same' ? `${r.job.as_} everywhere` : 'Use new', () => answer(r, 'use')), button('big caps', '', r.job.ask === 'same' ? 'Keep both' : 'Keep old', () => answer(r, 'keep')));
  else if (kind === 'busy') act.append(progress(text));
  else if (doubtful(r)) act.classList.add('three'), act.append(button('big caps', 'check', 'Good', () => answer(r, 'good')), button('big caps', 'x', 'Fake', () => answer(r, 'fake')));
  else if (same && (kind === 'same' || kind === 'word')) act.append(sameBtn(r, same, 'big caps go'), ...same.both === 'ready' ? [button('big caps', '', 'Keep both', () => keepBoth(same))] : []);
  else if (showConvert) act.append(converter(r, 'big caps', 'Convert to AIFF'));
  else if (kind === 'can' || kind === 'word' || kind === 'undo' && small(r)) act.append(upgrader(r, small(r) ? 'big caps' : 'big caps go'));
  const parts = [close, head, line], p = (text, cls = 'sm') => el('p', cls, text);
  if (r.bars) parts.push(picture(r, sameTrack_));
  const facts = [r.bits && `${r.bits}-bit`, r.rate && `${r.rate / 1000} kHz`, r.date && `Added ${day.format(r.date * 1000)}`].filter(Boolean);
  if (facts.length && there) { const f = el('div', 'facts'); f.append(...facts.map(text => el('span', '', text))); parts.push(f); }
  if (['unsure', 'broken'].includes(r.state) && r.reason) parts.push(p(`${r.reason}.`.replace(/\.\.$/, '.')));
  if (twin) parts.push(p(cur.text, ''));
  else if (same?.both === 'ready' && kind === 'same') parts.push(p(`${nowHas(same)}.`, ''));
  else if (same?.both && kind === 'word') parts.push(p(`${more}.`));
  else if (doubt || r.job?.text && settled(r) && (kind === 'word' || kind === 'can')) parts.push(p(r.job.text, doubt ? '' : 'sm'));
  if (!every.includes(r) && placeOf(r)) parts.push(p(placeOf(r).replace(/^(?!In )/, 'In ')));       // its file is gone
  if (every.length) {
    const list = el('div', 'files');
    list.setAttribute('role', 'list'); list.append(...every.map(f => fileLine(f, every.length > 1 && f.path === r.path, fresh, twin && tells, !twin && notes.get(f.path.toLowerCase()))));
    parts.push(el('h3', '', 'Versions'), list);
  }
  if (act.childElementCount) parts.push(act);
  if (showConvert) parts.push(p(convertNote(r, true)));
  if (r.said && !r.copy && kind !== 'busy') parts.push(button('pill below', 'back', 'Undo', () => answer(r, '')));
  const inEvery = new Set(every.map(f => f.path.toLowerCase()));
  for (const s of mySaid) {
    const outside = s.paths.find(p => !inEvery.has(p.toLowerCase()));
    const other = outside || s.paths.find(p => p.toLowerCase() !== r.path.toLowerCase()) || s.paths[0], named = title({ name: other.split(/[\\/]/).at(-1) });
    parts.push(p(s.what === 'same' && !outside && named === title(r) ? 'You said these are the same track.' : `You said it's ${s.what === 'same' ? 'the same track' : 'not the same track'} as ${named}.`));
    parts.push(button('pill below', 'back', 'Undo', () => sameTrack(s.pair, '')));
  }
  if (doubted(r)) parts.push(p(`${doubted(r)}.`));
  if (canUndo(r)) parts.push(button('pill below', 'back', r.became === 'Added' ? 'Undo, take it out again' : r.many ? 'Undo, put the old ones back' : 'Undo, put the old one back', () => takeBack([r])), ...just.has(r.path) && !cuesOf(r) ? [p('In rekordbox, select it and choose Analyze Track.')] : []);
  if (put) parts.push(button('pill below', 'back', 'Undo, take it out again', () => takeBack([same.winner], same.winner.undo.at(-1))));
  if (r.state === 'fake' && !r.stops && !r.said && !r.copy && ['can', 'word', 'same', ''].includes(kind)) parts.push(button('set', 'check', "No, it's good", () => answer(r, 'good')));
  if (there || loose) parts.push(button('set', 'folder', 'Show the file', () => pywebview.api.reveal(loose ? r.job.new : r.path)));
  if (goes.length && !twin) {
    const one = goes.length === 1, cued = goes.filter(o => o.more), size = space(goes.reduce((sum, o) => sum + o.size, 0));
    const b = button('set', 'bin', binning ? 'Deleting' : `Delete ${one ? 'the old version' : `${goes.length} old versions`}, ${size}`, () => discard(goes, !!cued.length, goes.some(o => o.doubt)));
    if (cued.length) parts.push(p(one ? `The old version has ${plural(goes[0].cues, 'cue')}, and they go with it.` : `${cued.length === 1 ? 'One old version has' : `${cued.length} old versions have`} more cues than the file that stays: ${and(cued.map(o => String(o.cues)))}.`));
    b.title = `${and(goes.map(o => o.old.split(/[\\/]/).at(-1)))} ${one ? 'goes' : 'go'} to the Recycle Bin`; b.disabled = undoing; parts.push(b);
  }
  box.replaceChildren(...parts);
  if (!sameTrack_) { box.scrollTop = 0; if (several(r)) askOlds(150); }     // not for every track while going through the list with the keys
  if (focus !== false) ([...box.querySelectorAll('button')].find(b => label(b) === focus) || close).focus({ preventScroll: true });
}

// all files of the track, the best one first. library/versions.py says which ones belong together

let kin = new Map(), others = new Map(), better = new Set(), cues = {}, doubles = [], toldPairs = [];      // doubles: the pairs that only the owner can decide about. toldPairs: what the owner answered. path -> the paths of all files of its track, and what the app knows about files that aren't in the list. All without capitals
const fileRank = f => [f.bars === '3' ? 1 : 0, cues[f.path.toLowerCase()] || 0, f.lists?.length || 0, /^(AIFF|AIF|MP3)$/i.test(format(f.name)) ? 1 : 0];
const betterFile = (a, b) => { const x = fileRank(a), y = fileRank(b); for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; };
function sameInfo(r) {                           // when playlists use different files of this track, which one wins
  if (folder !== LIBRARY || r.copy) return null;
  const paths = kin.get(r.path.toLowerCase());
  if (!paths || paths.length < 2) return null;
  const used = paths.map(p => all.find(x => x.path.toLowerCase() === p.toLowerCase())).filter(f => f && f.lists?.length && f.verdict !== 'MISSING');
  if (used.length < 2) return null;
  const good = used.filter(f => f.state === 'good'), left = good.filter(f => !staysToo(f));
  if (!good.length) return null;
  const winner = (left.length ? left : good).reduce((a, b) => betterFile(b, a) > 0 ? b : a), olds = used.filter(f => f !== winner);
  return { winner, olds, label: winner.bars === '3' ? 'AIFF everywhere' : 'MP3 320 everywhere', both: left.length ? afterBoth(winner, olds) : '' };
}
const cuesOf = f => cues[f.path.toLowerCase()] || 0;
const staysToo = f => settled(f) && /^You kept both/.test(f.job.text) && f.job.target !== f.path;      // Keep both was about this one. The job of a run is also on the new file
const waitsFor = f => staysToo(f) && /Set the cues$/.test(f.job.text);      // the new file should get its cues
function afterBoth(winner, olds) {               // how far it is after Keep both: 'set' while the new file needs cues, 'ready' when it has enough, and 'over' when that doesn't matter anymore
  if (!olds.some(f => staysToo(f))) return '';
  if (!olds.some(waitsFor)) return 'over';
  return cuesOf(winner) && cuesOf(winner) >= Math.max(...olds.map(cuesOf)) ? 'ready' : 'set';
}
const whereSet = s => `Set the cues on the ${format(s.winner.name)} in rekordbox. It's in ${placeOf(s.winner)}`;
const nowHas = s => `The ${format(s.winner.name)} has ${plural(cuesOf(s.winner), 'cue')} now`;
function reminders() {                           // the tracks whose new file has the cues by now
  const found = new Map();
  for (const r of all) if (staysToo(r) && !found.has(trackOf(r))) { const s = sameInfo(r); if (s?.both === 'ready' && ![s.winner, ...s.olds].some(f => busy(f) || asks(f))) found.set(trackOf(r), s); }
  return [...found.values()];
}
async function keepBoth(s) {                     // the second time: nothing reminds of it anymore
  const them = s.olds.filter(staysToo);
  await pywebview.api.keep_both(them.map(f => f.path));
  for (const f of them) { leave(f, 'You kept both'); paint(f); }
  chips(); bar(); info(); pulse();
}
addEventListener('focus', async () => {          // back from rekordbox, where the cues may be set by now
  if (!scan && all.some(f => waitsFor(f) && sameInfo(f)) && await pywebview.api.library_changed()) askVersions();
});
function sameTodo() {                            // the tracks for "Same file everywhere" in Activity
  if (folder !== LIBRARY || scan) return [];
  const seen = new Set(), found = [];
  for (const r of all) {
    const id = trackOf(r);
    if (seen.has(id)) continue;
    seen.add(id);
    const s = sameInfo(r);
    if (!s || [s.winner, ...s.olds].some(f => busy(f) || asks(f)) || (s.both ? s.both !== 'ready' : s.olds.every(f => keptBoth(f)))) continue;
    found.push(s);
  }
  return found;
}
async function askVersions() {
  const list = all, turn = askVersions.turn = (askVersions.turn || 0) + 1;
  clearTimeout(askVersions.t);
  if (scan || folder !== LIBRARY) return;
  const found = await pywebview.api.versions();
  if (list !== all || turn !== askVersions.turn) return;
  const snapshot = () => JSON.stringify([grouped(all).map(files => files.map(r => r.path)), sameTodo().map(s => [s.winner.path, s.label]), [...better], cues]);
  const was = snapshot();
  kin = new Map(found.tracks.flatMap(paths => paths.map(p => [p.toLowerCase(), paths]))); others = new Map(found.files.map(f => [f.path.toLowerCase(), f])); better = new Set((found.better || []).map(p => p.toLowerCase())); cues = found.cues; doubles = found.asks; toldPairs = found.said || [];
  numbers(); pulse();
  if (at === acts || !adding && was !== snapshot()) render(); else info();
  if (was !== snapshot() || askVersions.busy && !found.working) askOlds();      // also when only files that aren't in the list were compared
  askVersions.busy = found.working;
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
  if (canUndo(r)) add(r.was?.path);              // also when nobody knows if it's the same one
  if (!twin) oldsOf(r).forEach(o => o.track.forEach(add));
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
  return [f.path, f.bars, format(f.name) + (bad || (f.kbps && !lossless(f) ? ` ${f.kbps}` : '')), f.size ? space(f.size) : '', [tells && tells(f), f.path === fresh && !f.lists?.length ? 'The new one' : placeOf(f), n && plural(n, 'cue')].filter(Boolean).join('. ')];
}
function fileLine(f, on, fresh, tells, note) {   // on: it's the one that the row in the list is about. note: why an old version stays, or may be another track
  const [path, worth, text, size, where] = lineOf(f, fresh, tells), box = el('div', on ? 'file on' : 'file'), what = el('div', 'kind');
  what.append(el('b', '', text), el('span', 'sm', size)); box.setAttribute('role', 'listitem'); box.title = path;
  box.append(player(path, path), worth ? bars(worth) : el('span'), what, el('p', 'sm', where), ...note ? [el('p', 'sm', note)] : []);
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
