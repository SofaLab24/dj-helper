// The middle: the tracks

const seenAs = r => r.kept || r;                 // a new track stays in the place of the old one for a while
const COLUMNS = [['', ''], ['mark', ''], ['name', 'Track'], ['time', 'Time', 1], ['bars', 'Quality'], ['format', 'Format'], ['rate', 'Bit rate', 1], ['', '']];
const KEYS = { mark: r => ['broken', 'fake', 'unsure', 'low', 'good'].indexOf(r.state), time: r => r.seconds, bars: r => ({ '': 0, 1: 1, q1: 2, q2: 3, 2: 4, 3: 5 })[r.bars],
  format: r => format(r.name), rate: r => r.kbps, name: () => 0 };
const byName = (a, b) => letters.compare(seenAs(a).name.trim(), seenAs(b).name.trim());

function ordered(list, tracks) {                 // without a heading that was clicked: like in rekordbox. tracks: from tracksIn(), the first file says where the row is
  const n = at.order && !at.folder ? r => spot(tracks.get(r)[0], at) : () => 0, key = KEYS[sort];
  return list.sort(key ? (a, b) => (KEYS[sort](seenAs(a)) - KEYS[sort](seenAs(b)) || (sort === 'format' ? letters.compare(key(seenAs(a)), key(seenAs(b))) : sort === 'name' ? byName(a, b) : 0)) * dir || byName(a, b)
    : (a, b) => n(a) - n(b) || byName(a, b));
}

function about(mine = tracksIn(at)) {
  const text = scan ? (scan.total ? `${all.length} of ${scan.total} tracks checked` : 'Looking for tracks') : at.copy && !at.tracks ? '' : weigh(mine) + (at === whole && / of /.test(checked) ? `. ${checked}` : '');
  const note = !scan && at.copy && at.tracks && copyDiff(at);
  $('about').replaceChildren(...note ? [`${text}. `, el('span', '', note)] : [text]);
}

function render() {                              // the whole middle. paint() is for single rows
  const typed = $('search').value.trim(), named = finder(typed), tracks = tracksIn(at), mine = [...tracks.keys()], shows = at === acts && !adding;
  $('chips').hidden = adding; $('list').hidden = adding || shows; $('acts').hidden = !shows;
  $('search').parentNode.hidden = $('up').hidden = shows; $('same').hidden = $('bin').hidden = $('stopAll').hidden = true;
  for (const id of ['ask', 'shelf', 'done']) $(id).hidden = !adding;
  $('toNew').hidden = adding || shows || !!scan || folder !== LIBRARY || !!at.copy; gigButton(); $('halt').hidden = $('line').hidden = !scan || shows;
  $('title').textContent = at.name || ''; $('title').title = at.full || '';
  banner();
  if (shows) { rows = []; return drawActs(); }
  about(tracks);
  $('line').firstChild.style.width = scan?.total ? all.length / scan.total * 100 + '%' : 0;
  if (adding) return shelve(true);
  const own = cur && mine.find(r => trackOf(r) === trackOf(cur));
  if (own && !CHIPS[chip][1](own)) own.kept ??= { ...own };     // what is open or has the keyboard stays, also when its row is about a worse file now
  rows = ordered(mine.filter(r => (r.kept || CHIPS[chip][1](r)) && (!typed || tracks.get(r).some(f => named(f.text ??= plain(`${f.folder || ''} ${f.name}`))))), tracks);
  const had = cur?.box?.contains(document.activeElement);
  if (rows.includes(own)) cur = own;             // it may be another file of the track
  fill($('rows'), rows.map(r => r.box ??= item(r)));
  for (const r of rows) if (r.undo?.length || r.said || doubtful(r) || sameInfo(r) || toAiff(r)) paint(r);      // their buttons depend on the list
  chips(mine); bar();
  $('empty').hidden = !!rows.length || !!scan;
  $('empty').textContent = typed ? `No track called “${typed}”` : mine.length ? 'Nothing here' : !at.copy ? 'No tracks here' : at.tracks ? 'Not ready yet' : '';
  $('more').hidden = !typed || folder !== LIBRARY || !!at.copy; $('more').lastChild.textContent = `Find “${typed}” as a new track`; $('more').title = typed;
  $('head').hidden = !rows.length; $('list').classList.toggle('always', ['fake', 'unsure', 'low', 'mp3', 'whole'].includes(chip));
  settleCur(); if (had && cur && !cur.box.contains(document.activeElement)) focusOn(cur);
  info();
}

function chips(mine = at === acts ? doings : [...tracksIn(at).keys()]) {      // each with its number. All of them are always there, so that nothing moves
  const focus = document.activeElement?.dataset?.chip, signs = { low: () => bars('1'), mp3: () => bars('2'), whole: () => bars('3'), all: () => '' };
  const list = Object.entries(at === acts ? ACTS : CHIPS).map(([k, [text, fits]]) => [k, text, k === 'all' ? mine.length : ['ask', 'run'].includes(k) ? mine.filter(fits).reduce((sum, a) => sum + a.n, 0) : mine.filter(fits).length]);
  const shows = JSON.stringify([list, chip, at === acts]);
  if (shows === chips.shows) return;
  chips.shows = shows;
  $('kinds').replaceChildren(...list.map(([k, text, n]) => {
    const b = el('button', 'chip');
    const sign = at !== acts && (signs[k] || (() => mark(k)))();
    if (sign) sign.setAttribute('aria-hidden', true);
    b.append(sign || '', group('', `${text} `, el('span', n ? 'n' : '', n))); b.dataset.chip = k; b.setAttribute('aria-pressed', k === chip);
    b.onclick = () => go(at, k);
    return b;
  }));
  if (focus) $('kinds').querySelector(`[data-chip=${focus}]`)?.focus();
}

const converting = () => chip === 'whole' && folder === LIBRARY;
const wanted = () => converting() ? toAiff : chip === 'mp3' ? small : can;       // an MP3 320 or lossless file isn't bad, so it only counts under its own chip
const leave = (r, why) => { if (why) r.job = { state: 'ready', text: why, new: '' }; };       // like after an upgrade, also when it was on another day or in a gig
const rests = r => settled(r) && /^(You kept|Nobody)/.test(r.job.text);     // what the owner decided already, and what nobody has better right now
const keptBoth = r => settled(r) && /^You kept/.test(r.job.text);           // what the owner kept, not a failed search
const convertItem = r => sameInfo(r) || { winner: r, olds: [] };
const yours = r => !r.copy && (kin.get(r.path.toLowerCase()) || []).some(p => {       // whether there is a better file of this track already, so that nobody has to search. Like helps() in gig/plan.py
  const f = p.toLowerCase() !== r.path.toLowerCase() && (all.find(x => x.path.toLowerCase() === p.toLowerCase()) || others.get(p.toLowerCase()));
  return f && !f.copy && f.state === 'good' && (f.bars === '3' || r.state !== 'good' && !(r.state === 'fake' && !r.stops && r.level >= 320));
});
const todo = () => rows.filter(r => {
  if (!wanted()(r) || busy(r) || asks(r) || rests(r) && (converting() || keptBoth(r) || !yours(r))) return false;
  if (!converting()) return true;
  const s = sameInfo(r);
  return !s || toAiff(s.winner) && ![s.winner, ...s.olds].some(f => busy(f) || asks(f)) && !s.olds.every(keptBoth);
});
$('up').onclick = () => converting() ? convertTracks(todo()) : upgrade(todo());
function offer() {                               // the button for all of these. It's always there, and can't be pressed when there are none
  const list = todo(), n = list.length, conv = converting(), none = !n && rows.some(r => wanted()(r) && rests(r)), digits = String(tracksIn(at).size).length, b = $('up');
  if (conv) {
    const items = list.map(convertItem), need = bytes(items.filter(s => toAiff(s.winner)).map(s => ({ path: s.winner.path, size: aiffSize(s.winner) })));
    const cued = items.filter(s => [...toAiff(s.winner) ? [s.winner] : [], ...s.olds].some(f => cues[f.path.toLowerCase()])).length;
    const shows = JSON.stringify(['convert', n, none, digits, need, cued]);
    if (shows === offer.shows) return;
    offer.shows = shows;
    if (!n && b === document.activeElement) $('kinds').querySelector('[aria-pressed=true]').focus();
    const count = el('span', '', n); count.style.minWidth = `${digits}ch`;
    b.replaceChildren(icon('swap'), 'Convert ', count); b.disabled = !n;
    b.title = none ? 'You kept the old one' : !n ? 'Nothing to convert here' : [`Turn ${plural(n, 'track')} into AIFF`, need && `Needs about ${space(need)} until you delete the old ${n === 1 ? 'one' : 'ones'}`,
      cued && `${plural(cued, 'track')} ${cued === 1 ? 'has' : 'have'} cues`, `rekordbox has to analyze ${n === 1 ? 'it' : 'them'} again`].filter(Boolean).join('. ');
    return;
  }
  const whole_ = chip === 'mp3', more = whole_ ? bytes(list.map(r => ({ path: r.path, size: r.seconds * 176400 }))) : 0, [sign, text] = UP(), minutes = Math.floor(list.filter(r => !yours(r)).length / 3), shows = JSON.stringify([n, none, sign, digits, whole_, more, minutes]);
  if (shows === offer.shows) return;
  offer.shows = shows;
  if (!n && b === document.activeElement) $('kinds').querySelector('[aria-pressed=true]').focus();
  const count = el('span', '', n), gets = bars(whole_ ? '3' : 'up');
  count.style.minWidth = `${digits}ch`; gets.removeAttribute('title'); gets.setAttribute('aria-hidden', true);
  b.replaceChildren(icon(sign, sign === 'up' ? 'yes' : ''), `${text} `, count, gets); b.disabled = !n;
  const takes = minutes < 120 ? plural(minutes, 'minute') : plural(Math.floor(minutes / 60), 'hour');      // three searches in a minute
  b.title = none ? 'Nobody had a better one, or you kept the old one' : !n ? 'Nothing to upgrade here' : [whole_ ? `Find ${plural(n, 'track')} lossless` : `Find 320 or better for ${plural(n, 'track')}`, sign === 'up' && (n === 1 ? 'It takes the place of the old one' : 'They take the place of the old ones'),
    whole_ && `About ${space(more)} more, because the old ${n === 1 ? 'one stays' : 'ones stay'} on the disk`, minutes && `At least ${takes}. You can stop it in Activity`].filter(Boolean).join('. ');
}

function bar() {                                 // the headings, and the button above them
  if (at === acts) return drawActs();
  offer();
  const shows = JSON.stringify([sort, dir]);
  if (shows === bar.shows) return;
  bar.shows = shows;
  const focus = [...$('head').children].findIndex(c => c.contains(document.activeElement));
  $('head').replaceChildren(...COLUMNS.map(([key, text, right]) => {
    const cell = el('span', right ? 'right' : '');
    cell.setAttribute('role', 'columnheader');
    if (key) {
      const b = el('button', key === sort ? `on${dir < 0 ? ' down' : ''}` : '', text);
      if (key === 'mark') { b.title = 'Good or fake'; b.setAttribute('aria-label', b.title); if (key !== sort) b.append(icon('sort')); }
      b.onclick = () => { [sort, dir] = sort !== key ? [key, 1] : dir > 0 ? [key, -1] : ['', 1]; render(); $('list').scrollTop = 0; };
      if (key === sort) cell.setAttribute('aria-sort', dir > 0 ? 'ascending' : 'descending');
      cell.append(b);
    }
    return cell;
  }));
  if (focus >= 0) $('head').children[focus].querySelector('button')?.focus();
}

function cells(kind) {                           // a row without anything in it
  const box = el('div', 'r item'), list = [el('span'), el('span'), el('span', 'name'), el('span', 'time'), el('span'), el('span'), el('span', 'rate'), ...kind ? [el('span', 'who')] : [], el('span', 'last')];
  box.setAttribute('role', 'row'); box.tabIndex = -1;
  for (const c of list) c.setAttribute('role', 'gridcell');
  box.append(...list);
  return box;
}
function player(path, name) {
  const b = el('button', 'play');
  b.append(icon('play')); b.title = 'Play'; b.setAttribute('aria-label', `Play ${name}`); b.onclick = e => { e.stopPropagation(); pywebview.api.play(path); };
  return b;
}

function item(r) {
  const box = cells(), [play, , name, time, , kind] = box.children;
  if (r.verdict !== 'MISSING') play.append(player(r.path, title(r)));
  name.append(el('span', '', title(r))); name.title = r.name; time.textContent = length(r.seconds); kind.textContent = format(r.name);
  box.r = r; r.box = box; r.shows = ''; paint(r); pressable(r);
  return box;
}
function pressable(r) {                          // a click opens it on the right, or closes it
  const { box } = r;
  box.onpointerdown = () => { box.was = opened && cur === r; };       // the focus opens it before the click comes
  box.onclick = () => { const same = box.was ?? (opened && cur === r); box.was = null; focusOn(r); if (r.open) return r.open(); opened = !same; info(); };
}

function paint(r) {                              // only what is different, so nothing jumps
  if (!r.box) return;
  const [what, text, more] = lastOf(r), same = sameInfo(r), kind = r.kept && r.said && r.said !== r.kept.said && ['can', 'undo', 'convert'].includes(what) ? '' : what;     // no new button where Good or Fake was just pressed
  const shows = JSON.stringify([kind, text, more, r.state, r.bars, asks(r), r.job?.ask || '', r.job?.as_ || '', same?.label || '', toAiff(r) && (cues[r.path.toLowerCase()] || 0), folder === LIBRARY]);
  if (shows === r.shows) return;
  r.shows = shows;
  const c = r.box.children, last = c[7], doubt = asks(r);
  c[1].replaceChildren(doubt ? mark('unsure', r.job.text) : mark(r.state, r.state === 'unsure' && r.reason || MARKS[r.state]));
  c[4].replaceChildren(...r.bars ? [bars(r.bars)] : []);
  c[6].textContent = r.kbps || ''; c[6].classList.toggle('fake', r.state === 'fake');
  put(r, last, { ask: () => [group('', button('pill', '', r.job.ask === 'same' ? `${r.job.as_} everywhere` : 'Use new', () => answer(r, 'use')), button('pill', '', r.job.ask === 'same' ? 'Keep both' : 'Keep old', () => answer(r, 'keep')))],
    sound: () => [group('shy', button('pill', 'check', 'Good', () => answer(r, 'good')), button('pill', 'x', 'Fake', () => answer(r, 'fake')))],
    busy: () => [progress(text)], undo: () => [undoer(r)], here: () => [group('', button('pill', 'folder', 'Show the file', () => pywebview.api.reveal(text)))],
    same: () => [group('shy', sameBtn(r, same))], convert: () => [group('shy', converter(r))],
    word: () => [group('word', el('span', '', text)), group('shy again', same ? sameBtn(r, same) : toAiff(r) ? converter(r) : upgrader(r))], can: () => [group('shy', upgrader(r))] }[kind]?.() || [], more);
}
function lastOf(r) {                             // what the last column shows: its kind, a text, and what is under the mouse
  if (r.doing) return ['busy', r.doing, ''];
  if (asks(r)) return ['ask', '', r.job.text];
  if (busy(r)) return ['busy', word(r.job), r.job.text];
  if (doubtful(r)) return ['sound', '', ''];
  const why = settled(r) && outcome(r.job), same = sameInfo(r);
  if (same?.both) return same.both === 'ready' ? ['same', '', ''] : same.both === 'set' ? ['word', 'Set the cues', whereSet(same)] : ['word', 'You kept both', 'You kept both'];
  if (same) return [keptBoth(r) ? 'word' : 'same', keptBoth(r) ? why : '', keptBoth(r) ? r.job.text : ''];
  if (canUndo(r) && !can(r) && !(small(r) && (why || chip === 'mp3')) && !(toAiff(r) && (why || chip === 'whole'))) return ['undo', '', doubted(r)];      // a bad one still needs a better one, and under 320/Lossless it's about those. Undo is on the right too
  if (settled(r) && r.job.new && folder !== LIBRARY) return ['here', r.job.new, r.job.new];
  if (why) return ['word', why, r.job.text];
  return [toAiff(r) ? 'convert' : can(r) || small(r) ? 'can' : '', '', ''];
}
const group = (cls, ...nodes) => { const g = el('span', cls); g.append(...nodes); return g; };
const progress = (text, cls = '') => group(cls, el('span', 'spin'), text);
const sameBtn = (r, s, cls = 'pill') => {
  const b = button(cls, 'same', s.label, () => sameEverywhere([s]));
  b.title = `Put the best file (${s.label.replace(/ everywhere$/, '')}) into every playlist that has this track`;
  return b;
};
function convertNote(r, right = false) {
  const need = aiffSize(r), n = cues[r.path.toLowerCase()] || 0;
  return [right ? 'Sounds the same' : 'Turn into AIFF', need && `Needs about ${space(need)} until you delete the old one`, n && `Has ${plural(n, 'cue')}`, 'rekordbox has to analyze it again'].filter(Boolean).join('. ') + (right ? '.' : '');
}
const converter = (r, cls = 'pill', text = 'Convert') => {
  const b = button(cls, 'swap', text, () => convertTracks([r]));
  if (cls === 'pill') b.title = convertNote(r);
  return b;
};
const upgrader = (r, cls = 'pill') => {           // the bars say that this one gets lossless
  const b = button(cls, ...UP(), () => upgrade([r]));
  if (small(r)) { const gets = bars('3'); gets.removeAttribute('title'); gets.setAttribute('aria-hidden', true); b.append(gets); b.title = `Find it lossless. Your ${format(r.name)} stays on the disk`; }
  return b;
};
const undoer = r => group(r.kept ? '' : 'shy undo', button('pill', 'back', 'Undo', () => takeBack([r])));      // it's there for good, so it only stands out where it's new
function put(r, last, nodes, more) {             // the focus stays in the row when its button goes away
  const focus = last.contains(document.activeElement);
  last.replaceChildren(...nodes); last.title = more || '';
  for (const b of r.box.querySelectorAll('button')) b.tabIndex = r === tabbed ? 0 : -1;
  if (focus) r.box.focus({ preventScroll: true });
}

// the keyboard is on one row at a time: Tab goes through its buttons and then on, the arrows go to the next row
let tabbed = null;
const lineup = () => adding ? shelved : at === acts ? acted : rows;
const onRight = () => at === acts && !adding ? cur?.r : cur;       // the track that a row is about. In Activity it may not be in the library
function tab(r) {
  const was = tabbed;
  tabbed = r;
  for (const x of [was, r]) if (x?.box) { x.box.tabIndex = x === r ? 0 : -1; for (const b of x.box.querySelectorAll('button')) b.tabIndex = x === r ? 0 : -1; }
}
function settleCur() {
  const list = lineup();
  if (!list.includes(cur)) { cur = null; if (!adding) opened = false; }
  tab(cur || list[0]);
}
function focusOn(r) { cur = r; tab(r); r.box.focus({ preventScroll: true }); }
function step(by) {
  const list = lineup(), i = list.indexOf(cur);
  if (!list.length) return;
  focusOn(list[i < 0 ? 0 : Math.max(0, Math.min(list.length - 1, i + by))]);
  cur.box.scrollIntoView({ block: 'nearest' }); info();
}
