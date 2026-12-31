// New tracks: the versions that people have

const wordsOf = s => plain(s.replace(/['\u2019\u2018\u0060\u00b4]/g, '')).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
let shelved = [];

function toNew(text) {
  if (!adding) { adding = true; opened = false; cur = null; addPlace = at; stock(); }
  render(); $('shelf').scrollTop = 0; $('new').value = text; $('new').focus(); $('new').select();
  if (text) seek(text);
}
function back() { adding = false; cur = null; $('search').value = ''; render(); $('toNew').focus(); }

const BUSY = ['waiting', 'looking', 'downloading', 'checking'], used = v => v.state || v.touched;
const sameAs = name => [...new Set(wordsOf(name))].filter(w => !['original', 'extended', 'mix', 'version', 'feat', 'ft', 'featuring'].includes(w)).sort().join(' ');
const target = () => addPlace === whole || addPlace.folder ? null : addPlace.id;       // null: only the collection
const inPlace = r => target() === null || r.lists.includes(target());

function stock() {                               // takes over what the app says about them
  for (const s of finding.new || []) s.versions = s.versions.map(now => {
    const v = versions.get(now.path) || {};
    versions.set(now.path, Object.assign(v, now, { active: BUSY.includes(now.state) || !!now.adds && now.adds.state !== 'failed' }));
    return v;
  });
  const list = [...versions.values()], paths = new Map(), names = new Map();
  if (list.length) for (const r of all) {
    paths.set(r.path.toLowerCase(), r);
    if (r.state === 'good') { r.key ??= sameAs(r.search || title(r)); if (!names.has(r.key)) names.set(r.key, []); names.get(r.key).push(r); }
  }
  for (const v of list) {                        // own: its track in the library. to: the playlist it goes to, until all for that one are in
    const like = (names.get(v.key ??= sameAs(v.name)) || []).filter(r => v.key && Math.abs(r.seconds - v.seconds) <= 3);
    v.own = v.new && paths.get(v.new.toLowerCase()) || like.find(inPlace) || like[0];
    if (v.active && v.adds) v.to = v.adds.playlist;
  }
  const open = new Set(list.filter(v => v.active).map(v => v.to));
  for (const v of list) { if (!open.has(v.to)) v.to = undefined; tell(v); }
  numbers();
  if (adding) { about(); shelve(); }
}

function shelve(anew) {                          // one part for each search, the newest one first. anew: also when nothing is different
  const parts = (finding.new || []).map((s, i) => {
    const kept = i && folded.has(s.text) ? s.versions.filter(used) : [];
    return [s, kept.length ? kept : s.versions, s.state === 'done' ? owned(s.text) : '', message(s)];
  });
  const stops = looking() && ([...versions.values()].some(v => v.active) || parts.some(([s]) => ['waiting', 'looking'].includes(s.state)));
  const shows = JSON.stringify([parts.map(([s, list, ...lines]) => [s.text, list.map(v => v.path), lines]), stops, quitting]);
  if (shows === shelves && !anew) return;
  shelves = shows; shelved = parts.flatMap(([, list]) => list);
  $('shelfHead').replaceChildren(...['', '', 'Track', 'Time', 'Quality', 'Format', 'Bit rate', '', ''].map((text, i) => {
    const c = el('span', [3, 6].includes(i) ? 'right' : i === 8 ? 'last' : '', text);
    c.setAttribute('role', 'columnheader');
    if (i === 8 && stops) { const b = button('pill', 'stop', quitting ? 'Stopping' : 'Stop', quit); b.disabled = quitting; c.append(group('', b)); }
    return c;
  }));
  $('shelfHead').hidden = !parts.length;
  fill($('versions'), parts.flatMap(([s, list, ...lines]) => {
    const lead = el('div', 'lead'), h = el('h2', 'cut', s.text);
    h.title = s.text;
    lead.append(h, ...lines.filter(Boolean).map(line => { const p = el('p', line === lines[0] ? 'cut' : '', line); p.title = line; return p; }));
    return [lead, ...list.map(v => v.box ??= version(v))];
  }));
  settleCur();
}

function owned(typed) {                          // the same track in the library
  const words = wordsOf(typed), names = all.filter(r => {
    r.words ??= new Set(wordsOf(`${title(r)} ${r.search || ''}`));
    return words.length && words.every(w => r.words.has(w));
  }).map(r => `${title(r)} (${r.state === 'fake' ? 'a fake, ' : ''}${homes(r).map(p => p.name).join(', ') || 'in no playlist'})`);
  return names.length ? `You already have ${names.length > 1 ? `${names.length} like this: ` : ''}${names.join(', ')}` : '';
}
function message(s) {
  if (s.state === 'waiting') return finding.state === 'pausing' ? 'Waiting for Soulseek' : s.wait ? `Starts in ${plural(s.wait, 'second')}. Soulseek blocks people who search too quickly.` : 'Starts in a moment';
  if (s.state === 'looking') return 'Searching. This takes 12 seconds.';
  if (s.state === 'again') return `Already searched for today. It can search again after ${s.note}.`;
  if (s.state === 'stopped') return 'Stopped. Search again to go on.';
  if (s.versions.length) return s.worse ? `${s.worse === 1 ? '1 more version is' : `${s.worse} more versions are`} only there as ${and(s.kinds)}.` : '';
  return s.worse ? `People only have it as ${and(s.kinds)}.` : 'Nobody has it right now. Check the spelling, or try fewer words.';
}

function version(v) {
  const box = cells(true), name = box.children[2], [, head, tail = ''] = /^(.+?)(\s*[([][^()[\]]*[)\]])?$/.exec(v.name) || ['', v.name];
  name.append(el('span', '', head), el('span', '', tail)); name.title = v.name;      // the end says which version it is, so it stays
  box.children[3].textContent = length(v.seconds);
  box.r = v; v.box = box; v.shows = ''; tell(v);
  box.onclick = () => focusOn(v);
  return box;
}
const ready = v => v.state === 'found' && !!v.new;

const heard = v => v.own ? v.own.verdict !== 'MISSING' && v.own.path : ready(v) && v.new;       // what Space plays
const addable = v => !v.active && !(v.own && (v.own.doing || inPlace(v.own)));        // whether it can be added
const lost = v => v.adds?.state === 'failed' && v.adds.playlist === target();

function ending(v) {                             // the last column: a word or how far it is, the button, and what is under the mouse
  const r = v.own;
  if (r?.doing) return ['busy', r.doing, '', ''];
  if (v.active) return ['busy', ['waiting', 'rekordbox'].includes(v.adds?.state) ? 'Waiting' : word(v), 'stop', v.adds?.text || v.text];
  if (r && inPlace(r)) return ['word', target() === null ? 'In rekordbox' : `In ${addPlace.name}`, canUndo(r) ? 'undo' : '', target() === null ? '' : `In ${addPlace.full}`];
  if (lost(v)) return ['word', 'Not added', 'add', v.adds.text];
  if (r) return ['word', 'You have it', 'add', r.lists.length ? `In ${and(homes(r).map(p => p.full))}` : 'In no playlist'];
  if (ready(v)) return ['word', 'Downloaded', 'add', v.new];
  const failed = !v.state ? '' : v.state === 'found' ? 'File is gone' : v.state === 'only fakes' ? 'Only fakes' : /arrive/.test(v.text) ? 'Nobody sent it' : /play/.test(v.text) ? "Won't play" : 'Not good enough';
  return ['word', failed, 'add', v.text];
}
function tell(v) {                               // only what is different
  if (!v.box) return;
  const r = v.own, here = ready(v), kind = here ? v.text : v.kind, path = heard(v), [what, text, act, more] = ending(v);
  const [type, rate] = r ? [format(r.name), r.kbps] : [kind.split(' ')[0], +kind.split(' ')[1] || v.kbps];
  const worth = r ? r.bars : ['WAV', 'AIFF', 'FLAC'].includes(type) ? 3 : 2, state = r ? r.state : here ? 'good' : 'raw';
  const shows = JSON.stringify([type, rate, worth, state, path, v.people, what, text, act, more]);
  if (shows === v.shows) return;
  v.shows = shows;
  const c = v.box.children, again = what === 'word' && text ? 'shy again' : '';
  if (c[0].path !== path) { c[0].path = path; c[0].replaceChildren(...path ? [player(path, v.name)] : []); }
  c[1].replaceChildren(mark(state));
  c[4].replaceChildren(...worth ? [bars(worth, state === 'raw' ? 'raw' : '')] : []);
  c[5].textContent = type; c[6].textContent = rate || ''; c[6].classList.toggle('fake', state === 'fake');
  c[7].replaceChildren(icon('people'), String(v.people)); c[7].title = v.people === 1 ? '1 person has it' : `${v.people} people have it`;
  const stop = act === 'stop' && c[8].querySelector('.spin') && c[8].querySelector('.pill');
  for (const b of c[0].children) b.tabIndex = v === tabbed ? 0 : -1;
  if (stop) { c[8].querySelector('.spin').nextSibling.data = text; c[8].title = more; return; }       // the button and the focus stay
  const b = { stop: () => button('pill', 'stop', 'Stop', () => drop(v)), undo: () => button('pill', 'back', 'Undo', () => takeBack([v.own])), add: () => button('pill', 'plus', 'Add', () => add(v)) }[act]?.();
  put(v, c[8], [...what === 'busy' ? [progress(text, 'word')] : text ? [group('word', el('span', 'cut', text))] : [], ...b ? [group(what === 'busy' ? 'shy again' : again, b)] : []], more);
}

async function seek(text) {
  again = () => seek(text);
  if (refused) return login(refused);
  const why = await pywebview.api.look(text);
  if (why === 'short') return say('Type at least 3 letters or digits.');
  if (why === 'login') return login('');
  if (why) return say(why);
  for (const s of finding.new || []) if (s.versions.some(used)) folded.add(s.text);
  closed = ''; await follow(); $('shelf').scrollTop = 0;
}
async function add(v) {                          // to the end of the playlist, and what is there already isn't downloaded again
  again = () => add(v);
  if (refused && !v.own && !ready(v)) return login(refused);
  if (await pywebview.api.add(v.path, target(), v.own?.path || '') === 'login') return login('');
  v.touched = true; closed = ''; await follow();
}
let quitting = false;
async function drop(v) { await pywebview.api.stop_finding(v.path); await follow(); }
async function quit() {                          // all new tracks
  quitting = true; banner(); if (adding) shelve();
  await pywebview.api.stop_finding();
  quitting = false; shelves = ''; await follow();
}
