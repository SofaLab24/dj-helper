// New tracks: the versions that people have

const wordsOf = s => plain(s.replace(/['\u2019\u2018\u0060\u00b4]/g, '')).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
let shelved = [];
const leads = new Map();                         // search -> what is above its versions, so that the wheel goes on turning
const owns = new Map();                          // search -> what you had when you pressed Enter. What you add later would move the list

const sought = new Map();                        // search -> the id of the playlist it was for
function toNew(text = '') {
  if (!adding) { adding = true; opened = false; cur = null; addPlace = at; stock(); }
  render(); $('shelf').scrollTop = 0; $('new').value = text; $('new').focus(); $('new').select();
  if (text) seek(text);
}
function toSearch(text, anew) {                  // from Activity to its versions, for the playlist it was for
  go(playlist(sought.get(text)) || whole); toNew(anew ? text : '');
  if (!anew) leads.get(text)?.scrollIntoView({ block: 'start' });
}
function back() { adding = false; cur = null; $('search').value = ''; render(); $('toNew').focus(); }

const BUSY = ['waiting', 'looking', 'downloading', 'checking', 'converting'], used = v => v.state || v.touched;
const sameAs = name => [...new Set(wordsOf(name))].filter(w => !['original', 'extended', 'mix', 'version', 'feat', 'ft', 'featuring'].includes(w)).sort().join(' ');
const target = () => addPlace === whole || addPlace.folder ? null : addPlace.id;       // null: only the collection
const inPlace = r => target() === null || r.lists.includes(target());

function stock() {                               // takes over what the app says about them
  for (const s of finding.new || []) s.versions = s.versions.map(now => {
    const v = versions.get(now.path) || {};
    if (v.name !== now.name) v.key = undefined;
    versions.set(now.path, Object.assign(v, now, { active: BUSY.includes(now.state) || !!now.adds && now.adds.state !== 'failed' }));
    return v;
  });
  const list = [...versions.values()], paths = new Map(), names = new Map();
  if (list.length) for (const r of all) {
    paths.set(r.path.toLowerCase(), r);
    if (r.state === 'good' || flawed(r)) { r.key ??= sameAs(r.search || title(r)); if (!names.has(r.key)) names.set(r.key, []); names.get(r.key).push(r); }
  }
  for (const v of list) {                        // own: its track in the library. whole_: whether another one there is lossless already
    const like = (names.get(v.key ??= sameAs(v.name)) || []).filter(r => v.key && Math.abs(r.seconds - v.seconds) <= 3), got = v.new && paths.get(v.new.toLowerCase());
    const left = got && !got.lists.length && like.some(r => r !== got);        // an Undo took it out of all playlists, so it's only a file
    const worth = r => flawed(r) ? inPlace(r) * (got ? 5.5 : 1) : 4 + inPlace(r) * 2 + (r === got || r.bars === '3');
    v.own = [...got && !left ? [got] : [], ...like.filter(r => r !== got)].sort((a, b) => worth(b) - worth(a))[0];
    v.whole_ = like.some(r => r !== got && r.bars === '3' && r.lists.length);
  }
  list.forEach(tell);
  numbers();
  if (adding) { about(); shelve(); }
}

function shelve(anew) {                          // one part for each search, the newest one first. anew: also when nothing is different
  const parts = (finding.new || []).map((s, i) => {
    if (!owns.has(s.text)) owns.set(s.text, owned(s.text));
    const kept = i && folded.has(s.text) ? s.versions.filter(used) : [];
    return [s, kept.length ? kept : s.versions, owns.get(s.text), message(s)];
  });
  const stops = looking() && [...versions.values()].filter(v => v.active).length > 1;
  const heads = stops ? quitting ? 'Stopping' : 'Stop all' : parts.some(([, list]) => list.some(v => picks(v).length > 1 || swaps(v).length && !settledIn(v))) ? 'Add as' : '';
  const shows = JSON.stringify([parts.map(([s, list, ...lines]) => [s.text, searching(s), list.map(v => v.path), lines]), heads]);
  if (shows === shelves && !anew) return;
  shelves = shows; shelved = parts.flatMap(([, list]) => list);
  if (shelve.heads !== heads) $('shelfHead').replaceChildren(...['', '', 'Track', 'Time', 'Quality', 'Format', 'Bit rate', '', stops ? '' : heads].map((text, i) => {
    const c = el('span', [3, 6].includes(i) ? 'right' : i === 8 ? 'last' : '');
    c.setAttribute('role', 'columnheader'); c.append(i === 8 ? group('', text) : text);
    if (i === 8 && stops) { const b = button('pill', 'stop', heads, () => quit([...versions.values()].filter(v => v.active).map(v => v.path))); b.disabled = quitting; c.firstChild.append(b); }
    return c;
  }));
  shelve.heads = heads;
  $('shelfHead').hidden = !parts.length;
  fill($('versions'), parts.flatMap(([s, list, ...lines]) => [lead(s, lines), ...list.map(v => v.box ??= version(v))]));
  settleCur();
}

const searching = s => ['waiting', 'looking'].includes(s.state);
function lead(s, lines) {
  if (!leads.has(s.text)) {
    const box = el('div', 'lead'), top = el('div', 'asked'), h = el('h2', 'cut', s.text);
    h.title = s.text; top.append(h, el('span', 'spin'), button('pill', 'stop', 'Stop', () => endSearch(s.text)), button('pill', 'again', 'Search again', () => seek(s.text, true))); box.append(top, el('p', 'cut'), el('p')); leads.set(s.text, box);
  }
  const box = leads.get(s.text), [top, ...texts] = box.children, [, spin, halt, more] = top.children, had = [halt, more].includes(document.activeElement);
  spin.hidden = halt.hidden = !searching(s); more.hidden = searching(s);
  if (had) (more.hidden ? halt : more).focus({ preventScroll: true });
  texts.forEach((p, i) => { p.hidden = !lines[i]; if (p.textContent !== lines[i]) p.textContent = p.title = lines[i]; });
  return box;
}

function owned(typed) {                          // the same track in the library
  const words = wordsOf(typed), names = all.filter(r => {
    r.words ??= new Set(wordsOf(`${title(r)} ${r.search || ''}`));
    return words.length && words.every(w => r.words.has(w));
  }).map(r => `${title(r)} (${r.state === 'fake' ? 'a fake, ' : ''}${homes(r).map(p => p.name).join(', ') || 'in no playlist'})`);
  return names.length ? `You already have ${names.length > 1 ? `${names.length} like this: ` : ''}${names.join(', ')}` : '';
}
function message(s) {
  if (s.state === 'waiting') return finding.state === 'connecting' ? 'Logging in to Soulseek' : finding.state === 'pausing' ? 'Waiting for Soulseek' : s.wait ? `Starts in ${plural(s.wait, 'second')}. Soulseek blocks people who search too quickly.` : 'Starts in a moment';
  const count = s.files ? `${plural(s.files, 'file')} from ${s.people === 1 ? '1 person' : `${s.people} people`}` : '', n = s.versions.length + (s.more || 0);
  const rows = !count || s.files === 1 ? '' : n === 1 ? ', all the same version' : n ? `, in ${n} versions` : '';      // or it looks as if files were missing
  if (s.state === 'looking') return count ? `${count} so far${rows}` : 'Searching';
  if (s.state === 'stopped') return 'Stopped. Search again to go on.';
  if (s.versions.length) {
    const rest = [earlier(s), s.worse && `${s.worse === 1 ? '1 more version is' : `${s.worse} more versions are`} only there as ${and(s.kinds)}.`, s.more && `These are the first ${s.versions.length} versions. Type more words to find others.`].filter(Boolean);
    return [count + rows + (count && rest.length ? '.' : ''), ...rest].join(' ').trim();
  }
  return `${s.worse ? `People only have it as ${and(s.kinds)}.` : 'Nobody has it right now. Check the spelling, or try fewer words.'} ${earlier(s)}`.trim();
}
function earlier({ when }) {                     // that it didn't search this time, or ''
  if (!when) return '';
  const d = new Date(when * 1000), today = d.toDateString() === new Date().toDateString(), at = [d.getHours(), d.getMinutes()].map(n => String(n).padStart(2, '0')).join(':');
  return `Searched ${today ? '' : 'yesterday '}at ${at}.`;
}

function version(v) {
  const box = cells(true);
  box.r = v; v.box = box; v.shows = v.ends = ''; tell(v);
  box.onclick = () => focusOn(v);
  return box;
}
const ready = v => !!v.new, isOwn = v => ready(v) && v.new.toLowerCase() === v.own?.path.toLowerCase();

const flawed = r => ['fake', 'low'].includes(r.state), held = r => !!r.doing || busy(r) || asks(r);        // held: something is done with it, or it has a question
const settledIn = v => !!v.own && inPlace(v.own) && !flawed(v.own);
const heard = v => v.own ? asks(v.own) && v.own.job.new ? v.own.job.new : v.own.verdict !== 'MISSING' && v.own.path : ready(v) && v.new;       // what Space plays
const addable = v => !v.active && (!v.own || !held(v.own) && (!inPlace(v.own) || flawed(v.own) && swaps(v).length > 0));        // whether Enter adds it
const mp3 = path => /\.mp3$/i.test(path), has = v => !ready(v) ? '' : mp3(v.new) ? 'MP3 320' : 'AIFF';
function swaps(v) {                              // you have it, and people have it better: what can take its place
  const r = v.own, bad = r && flawed(r), like320 = bad && r.state === 'fake' && !r.stops && r.level >= 320, made = r?.became === 'Converted' && r.was?.state === 'good';     // made: a gig made it small on purpose
  if (v.active || !r || held(r) || !bad && (r.state !== 'good' || r.bars === '3' || made || v.whole_)) return [];
  return [(v.whole > 0 || has(v) === 'AIFF') && 'AIFF', bad && !like320 && 'MP3 320'].filter(as => as && !(isOwn(v) && as === has(v)));
}
const picks = v => v.active || v.own ? [] : [v.whole && 'AIFF', 'MP3 320'].filter(as => as && as !== has(v));      // what it can be downloaded as
const ways = v => (swaps(v).length ? [settledIn(v) && canUndo(v.own) && 'undo', ...swaps(v), !flawed(v.own) && !inPlace(v.own) && (mp3(v.own.path) ? 'Your MP3' : 'add')] : [(v.own || ready(v)) && 'add', ...picks(v)]).filter(Boolean).join();
const lost = v => v.adds?.state === 'failed' && v.adds.playlist === target();

const onItsWay = v => ['waiting', 'rekordbox'].includes(v.adds?.state) ? 'Waiting' : word(v);
function ending(v) {                             // the last column: a word or how far it is, the button, and what is under the mouse
  const r = v.own, swap = swaps(v).length > 0 && !doubted(r), place = target() === null ? 'In rekordbox' : `In ${addPlace.name}`, full = target() === null ? '' : `In ${addPlace.full}`;
  const failed = !v.state || v.state === 'found' && v.new ? '' : v.state === 'found' ? 'File is gone' : v.state === 'only fakes' ? 'Only fakes' : /arrive/.test(v.text) ? 'Nobody sent it' : /play/.test(v.text) ? "Won't play" : 'Not good enough';
  if (r?.doing) return ['busy', r.doing, '', ''];
  if (v.active) return ['busy', onItsWay(v), 'stop', v.adds?.text || v.text];
  if (r && r.job?.ask === 'new') return ['word', '', 'use,keep', r.job.text];
  if (r && r.job?.ask === 'same') return ['word', 'Waiting', '', r.job.text];
  if (r && busy(r)) return ['busy', word(r.job), '', r.job.text];
  if (r && inPlace(r) && !swap) return ['word', doubted(r) ? r.doubt : place, canUndo(r) ? 'undo' : '', doubted(r) ? `${full || place}. ${doubted(r)}` : full];
  if (lost(v)) return ['word', 'Not added', ways(v), v.adds.text];
  if (swap && settled(r) && outcome(r.job) === 'Not upgraded') return ['word', 'Not added', ways(v), r.job.text];
  if (swap) return ['word', failed || (settledIn(v) ? place : ''), ways(v), failed ? v.text : settledIn(v) ? full : ''];
  if (r && flawed(r)) return ['word', 'You have it', 'add', 'Yours sounds like a 320 already, and nobody has it lossless'];
  if (r) return ['word', 'You have it', 'add', r.lists.length ? `In ${and(homes(r).map(p => p.full))}` : 'In no playlist'];
  if (ready(v)) return ['word', failed || 'Downloaded', ways(v), failed ? v.text : v.new];
  return ['word', failed, ways(v), v.text];
}
function tell(v) {                               // only what is different
  if (!v.box) return;
  const r = swaps(v).length && !settledIn(v) || v.own && !v.own.doing && held(v.own) || v.active && v.mine === false ? null : v.own, here = ready(v) && !isOwn(v), kind = (here || v.active) && v.into ? v.into === 'mp3' ? 'MP3 320' : 'AIFF' : here ? v.text : v.kind, path = heard(v), [what, text, act, more] = ending(v);
  const type = r ? format(r.name) : kind.split(' ')[0], whole = ['WAV', 'AIFF', 'FLAC'].includes(type), rate = r ? r.kbps : whole ? '' : +kind.split(' ')[1] || v.kbps;
  const worth = r ? r.bars : whole ? 3 : 2, state = r ? r.state : here ? 'good' : 'raw';
  const shows = JSON.stringify([v.name, v.seconds, type, rate, worth, state, path, v.people, v.whole, v.small]), ends = JSON.stringify([what, text, act, more, target(), addPlace.name]), c = v.box.children;
  if (shows !== v.shows) {
    v.shows = shows;
    const [, head, tail = ''] = /^(.+?)(\s*[([][^()[\]]*[)\]])?$/.exec(v.name) || ['', v.name];
    c[2].replaceChildren(el('span', '', head), el('span', '', tail)); c[2].title = v.name;      // the end says which version it is, so it stays
    c[3].textContent = length(v.seconds);
    if (c[0].path !== path) { c[0].path = path; c[0].replaceChildren(...path ? [player(path, v.name)] : []); }
    c[1].replaceChildren(...state === 'raw' ? [] : [mark(state)]);
    c[4].replaceChildren(...worth ? [bars(worth, state === 'raw' ? 'raw' : '')] : []);
    c[5].textContent = type; c[6].textContent = rate || ''; c[6].classList.toggle('fake', state === 'fake');
    const have = n => n === 1 ? '1 person has it' : `${n} people have it`;
    c[7].replaceChildren(icon('people'), String(v.people)); c[7].title = v.whole ? `${have(v.whole)} lossless${v.small ? `, ${v.small} as MP3` : ''}` : `${have(v.small || v.people)} as MP3`;
    for (const b of c[0].children) b.tabIndex = v === tabbed ? 0 : -1;
  }
  if (ends === v.ends) return;                   // more people while it searches don't take the button away from under the mouse
  v.ends = ends;
  const stop = act === 'stop' && c[8].querySelector('.spin') && c[8].querySelector('.pill');
  if (stop) { c[8].querySelector('.spin').nextSibling.data = text; c[8].title = more; return; }       // the button and the focus stay
  const as = text => {                           // the MP3 that you have goes in as it is, and an AIFF that was downloaded before too
    const r = v.own, place = target() === null ? LIBRARY : addPlace.name, mine = text === 'Your MP3';
    const b = button('pill', 'plus', text, () => mine ? add(v) : r ? add(v, text !== 'AIFF', r.path) : add(v, has(v) === text ? null : text !== 'AIFF', ''));
    b.title = mine ? `The one you have. Put it into ${place}, without a download` : !r ? `Get it as ${text} and put it into ${place}`
      : `Get it as ${text}. It takes the place of your ${r.state === 'fake' ? 'fake' : format(r.name)} in every playlist${inPlace(r) ? '' : `, and goes into ${place}`}`;
    return b;
  };
  const does = { stop: () => button('pill', 'stop', 'Stop', () => drop(v)), undo: () => button('pill', 'back', 'Undo', () => takeBack([v.own])), add: () => button('pill', 'plus', 'Add', () => add(v)),
    use: () => button('pill', '', 'Use new', () => answer(v.own, 'use')), keep: () => button('pill', '', 'Keep old', () => answer(v.own, 'keep')) };
  const b = act ? act.split(',').map(way => does[way]?.() || as(way)) : [];
  const both = act === 'undo' && !!doubted(v.own);       // you just pressed AIFF, so the mouse is still here, and the word has to stay next to Undo
  v.box.classList.toggle('both-ends', both);
  put(v, c[8], both ? [group('', el('span', 'sm', text), ...b)] : [...what === 'busy' ? [progress(text, 'word')] : text ? [group('word', el('span', 'cut', text))] : [], ...b.length ? [group(`${what === 'busy' || text ? 'shy again' : ''} ${picks(v).length || swaps(v).length ? 'picks' : ''}`.trim(), ...b)] : []], more);
}

async function seek(text, fresh = false) {       // fresh: also when the answers from before are there
  again = () => seek(text, fresh);
  if (refused) return login(refused);
  const had = (finding.new || []).find(s => s.text === text);
  owns.delete(text); sought.set(text, addPlace.id);
  if (fresh || had?.state !== 'done' || !had.versions.length) {                   // the wheel turns before the app answers
    finding.new = [{ versions: [], ...had, text, state: 'waiting', wait: 0 }, ...(finding.new || []).filter(s => s !== had)];
    stock(); $('shelf').scrollTop = 0;
  }
  const why = await pywebview.api.look(text, fresh);
  if (why) await follow();
  if (why === 'short') return say('Type at least 3 letters or digits.');
  if (why === 'login') return login('');
  if (why) return say(why);
  for (const s of finding.new || []) if (s.versions.some(used)) folded.add(s.text);
  closed = ''; await follow(); $('shelf').scrollTop = 0;
}
async function add(v, small = v.own && flawed(v.own) && swaps(v).length ? swaps(v)[0] !== 'AIFF' : v.own || ready(v) ? null : !v.whole, have = v.own?.path || '') {       // to the end of the playlist. small: null for what is there. With small and have, the new one takes the place of that track
  again = () => add(v, small, have);
  if (refused && small !== null && has(v) !== (small ? 'MP3 320' : 'AIFF')) return login(refused);
  if (await pywebview.api.add(v.path, target(), have, small) === 'login') return login('');
  v.touched = true; v.mine = !!have && small === null; closed = ''; await follow();
}
let quitting = false;
async function drop(v) { await pywebview.api.stop_finding([v.path]); await follow(); }
async function endSearch(text) { await pywebview.api.stop_finding(null, text); await follow(); }      // the downloads go on
async function quit(paths = null) {              // these versions, or all new tracks
  quitting = true; banner(); if (adding) shelve(); else bar();
  await pywebview.api.stop_finding(paths);
  quitting = false; shelves = ''; await follow();
}
