// New tracks: the versions that people have

const wordsOf = s => plain(s.replace(/['\u2019\u2018\u0060\u00b4]/g, '')).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
let shelved = [];

function toNew(text) {
  if (!adding) { adding = true; opened = false; cur = null; addPlace = at; }
  render(); $('shelf').scrollTop = 0; $('new').value = text; $('new').focus(); $('new').select();
  if (text) seek(text);
}
function back() { adding = false; cur = null; $('search').value = ''; render(); $('toNew').focus(); }

function stock() {                               // takes over what the app says about them
  for (const s of finding.new || []) s.versions = s.versions.map(now => {
    const v = versions.get(now.path) || {};
    versions.set(now.path, Object.assign(v, now, { active: ['waiting', 'looking', 'downloading', 'checking'].includes(now.state) }));
    return v;
  });
  for (const v of versions.values()) tell(v);
  numbers();
  if (adding) shelve();
}

function shelve(anew) {                          // one part for each search, the newest one first. anew: also when nothing is different
  const parts = (finding.new || []).map((s, i) => {
    const kept = i && folded.has(s.text) ? s.versions.filter(v => v.state) : [];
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
  }).map(r => `${title(r)} (${homes(r).map(p => p.name).join(', ') || 'in no playlist'})`);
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

function tell(v) {                               // only what is different
  if (!v.box) return;
  const here = ready(v), kind = here ? v.text : v.kind, [type, rate] = kind.split(' '), real = ['WAV', 'AIFF', 'FLAC'].includes(type);
  const failed = v.active || here || !v.state ? '' : v.state === 'found' ? 'File is gone' : v.state === 'only fakes' ? 'Only fakes' : /arrive/.test(v.text) ? 'Nobody sent it' : /play/.test(v.text) ? "Won't play" : 'Not good enough';
  const shows = JSON.stringify([kind, v.kbps, v.people, here, v.active && word(v), failed]);
  if (shows === v.shows) return;
  v.shows = shows;
  const c = v.box.children, get = () => button('pill', 'down', 'Download', () => download(v));
  c[0].replaceChildren(...here ? [player(v.new, v.name)] : []);
  c[1].replaceChildren(mark(here ? 'good' : 'raw'));
  c[4].replaceChildren(bars(real ? 3 : 2, here ? '' : 'raw'));
  c[5].textContent = type; c[6].textContent = +rate || v.kbps || '';
  c[7].replaceChildren(icon('people'), String(v.people)); c[7].title = v.people === 1 ? '1 person has it' : `${v.people} people have it`;
  const busy = v.active && c[8].querySelector('.spin');
  if (busy) { busy.nextSibling.data = word(v); c[8].title = v.text; }       // the button and the focus stay
  else put(v, c[8], v.active ? [progress(word(v), 'word'), group('shy again', button('pill', 'stop', 'Stop', () => drop(v)))] : here ? [group('', button('pill', 'folder', 'Show the file', () => pywebview.api.reveal(v.new)))]
    : failed ? [group('word', el('span', '', failed)), group('shy again', get())] : [group('', get())], here ? v.new : v.text);
}

async function seek(text) {
  again = () => seek(text);
  if (refused) return login(refused);
  const why = await pywebview.api.look(text);
  if (why === 'short') return say('Type at least 3 letters or digits.');
  if (why === 'login') return login('');
  if (why) return say(why);
  for (const s of finding.new || []) if (s.versions.some(v => v.state)) folded.add(s.text);
  closed = ''; await follow(); $('shelf').scrollTop = 0;
}
async function download(v) {
  again = () => download(v);
  if (refused) return login(refused);
  if (await pywebview.api.download([v.path]) === 'login') return login('');
  closed = ''; await follow();
}
let quitting = false;
async function drop(v) { await pywebview.api.stop_finding(v.path); await follow(); }
async function quit() {                          // all new tracks
  quitting = true; if (adding) shelve();
  await pywebview.api.stop_finding();
  quitting = false; shelves = ''; await follow();
}
