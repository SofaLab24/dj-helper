// The middle: the tracks

const seenAs = r => r.kept || r;                 // a new track stays in the place of the old one for a while
const COLUMNS = [['', ''], ['mark', ''], ['name', 'Track'], ['time', 'Time', 1], ['bars', 'Quality'], ['format', 'Format'], ['rate', 'Bit rate', 1], ['', '']];
const KEYS = { mark: r => ['broken', 'fake', 'unsure', 'low', 'good'].indexOf(r.state), time: r => r.seconds, bars: r => ({ '': 0, 1: 1, q1: 2, q2: 3, 2: 4, 3: 5 })[r.bars],
  format: r => format(r.name), rate: r => r.kbps, name: () => 0 };
const byName = (a, b) => letters.compare(seenAs(a).name.trim(), seenAs(b).name.trim());

function ordered(tracks) {                       // without a heading that was clicked: like in rekordbox
  const n = at.order && !at.folder ? r => at.order.get(seenAs(r).path) ?? 1e9 : () => 0, key = KEYS[sort];
  return tracks.sort(key ? (a, b) => (KEYS[sort](seenAs(a)) - KEYS[sort](seenAs(b)) || (sort === 'format' ? letters.compare(key(seenAs(a)), key(seenAs(b))) : sort === 'name' ? byName(a, b) : 0)) * dir || byName(a, b)
    : (a, b) => n(a) - n(b) || byName(a, b));
}

function about(mine = inside(at)) {
  $('about').textContent = scan ? (scan.total ? `${all.length} of ${scan.total} tracks checked` : 'Looking for tracks') : at.copy && !at.tracks ? '' : weigh(mine) + (at === whole && / of /.test(checked) ? `. ${checked}` : '');
}

function render() {                              // the whole middle. paint() is for single rows
  const typed = $('search').value.trim(), named = finder(typed), mine = inside(at), fits = CHIPS[chip][1];
  for (const id of ['chips', 'list']) $(id).hidden = adding;
  for (const id of ['ask', 'shelf', 'done']) $(id).hidden = !adding;
  $('toNew').hidden = adding || !!scan || folder !== LIBRARY || !!at.copy; gigButton(); $('halt').hidden = !scan; $('line').hidden = !scan;
  $('title').textContent = at.name || ''; $('title').title = at.full || '';
  about(mine); banner();
  $('line').firstChild.style.width = scan?.total ? all.length / scan.total * 100 + '%' : 0;
  if (adding) return shelve(true);
  rows = ordered(mine.filter(r => (r.kept || fits(r)) && (!typed || named(r.text ??= plain(`${r.folder || ''} ${r.name}`)))));
  fill($('rows'), rows.map(r => r.box ??= item(r)));
  for (const r of rows) if (r.undo?.length || r.said || doubtful(r)) paint(r);      // their buttons depend on the list
  chips(mine); bar();
  $('empty').hidden = !!rows.length || !!scan;
  $('empty').textContent = typed ? `No track called “${typed}”` : mine.length ? 'Nothing here' : !at.copy ? 'No tracks here' : at.tracks ? 'Not ready yet' : '';
  $('more').hidden = !typed || folder !== LIBRARY || !!at.copy; $('more').lastChild.textContent = `Find “${typed}” as a new track`; $('more').title = typed;
  $('head').hidden = !rows.length; $('list').classList.toggle('always', ['fake', 'unsure', 'low'].includes(chip));
  settleCur(); info();
}

function chips(mine = inside(at)) {              // each with its number, and only when there are any
  const focus = document.activeElement?.dataset?.chip, signs = { low: () => bars('1'), up: () => icon('up'), conv: () => icon('swap'), all: () => '' };
  const list = Object.entries(CHIPS).map(([k, [text, fits]]) => [k, text, k === 'all' ? mine.length : mine.filter(fits).length]).filter(([k, , n]) => n || k === 'all' || k === chip);
  const shows = JSON.stringify([list, chip]);
  if (shows === chips.shows) return;
  chips.shows = shows;
  $('kinds').replaceChildren(...list.map(([k, text, n]) => {
    const b = el('button', 'chip');
    const sign = (signs[k] || (() => mark(k)))();
    if (sign) sign.setAttribute('aria-hidden', true);
    b.append(sign, `${text} ${n}`); b.dataset.chip = k; b.setAttribute('aria-pressed', k === chip);
    b.onclick = () => go(at, k);
    return b;
  }));
  if (focus) $('kinds').querySelector(`[data-chip=${focus}]`)?.focus();
}

const todo = () => rows.filter(r => can(r) && !r.back && !busy(r) && !asks(r) && !/^You kept/.test(r.job?.text || ''));     // without what the owner decided already

function bar() {                                 // the headings, and what can be done with all of them
  const n = todo().length, undo = chip === 'conv' && here() ? rows.filter(canUndo).length : 0;      // not for every gig there ever was
  const can_go = chip === 'up' ? [...new Set(rows.map(oldOf))].filter(o => o && !o.why) : [], old = can_go.filter(o => !o.cues), cues = can_go.length - old.length;
  const what = working() && !gigging() ? ['stop', stopping ? 'Stopping' : 'Stop'] : ['fake', 'low', 'broken'].includes(chip) && n ? [UP()[0], `${UP()[1]} ${n === 1 ? 'it' : `all ${n}`}`] : undo ? ['back', `Undo all ${undo}`] : old.length ? ['bin', old.length === 1 ? 'Delete the old version' : 'Delete old versions', space(old.reduce((sum, o) => sum + o.size, 0)), cues, old.map(o => o.old)] : null;
  const shows = JSON.stringify([sort, dir, what, undoing]);
  $('save').hidden = chip !== 'fake' || !rows.length;
  if (shows === bar.shows) return;
  bar.shows = shows;
  const focus = [...$('head').children].findIndex(c => c.contains(document.activeElement));
  $('head').replaceChildren(...COLUMNS.map(([key, text, right], i) => {
    const cell = el('span', right ? 'right' : i === 7 ? 'last' : '');
    cell.setAttribute('role', 'columnheader');
    if (key) {
      const b = el('button', key === sort ? `on${dir < 0 ? ' down' : ''}` : '', text);
      if (key === 'mark') { b.title = 'Good or fake'; b.setAttribute('aria-label', b.title); if (key !== sort) b.append(icon('sort')); }
      b.onclick = () => { [sort, dir] = sort !== key ? [key, 1] : dir > 0 ? [key, -1] : ['', 1]; render(); $('list').scrollTop = 0; };
      if (key === sort) cell.setAttribute('aria-sort', dir > 0 ? 'ascending' : 'descending');
      cell.append(b);
    } else if (i === 7 && what) {
      const s = el('span'), b = button('pill', what[0], what[1], { stop: stop, back: () => takeBack(rows.filter(canUndo)), bin: () => discard(old, false) }[what[0]] || (() => upgrade(todo())));
      b.disabled = undoing || what[1] === 'Stopping'; b.id = 'every'; s.append(b);
      if (what[2]) {                              // how many and how big only when there is room
        const text = el('span', '', 'Delete ');
        text.append(el('span', 'weight', old.length > 1 ? `${old.length} ` : 'the '), old.length > 1 ? 'old versions' : 'old version', el('span', 'weight', `, ${what[2]}`)); b.lastChild.replaceWith(text);
        b.title = `${plural(old.length, 'file')}, ${what[2]}, for the Recycle Bin${cues ? `. ${plural(cues, 'old version')} with cues ${cues === 1 ? 'stays' : 'stay'}` : ''}`;
      }
      cell.append(s);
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
  box.r = r; r.box = box; r.shows = ''; paint(r);
  box.onpointerdown = () => { box.was = opened && cur === r; };       // the focus opens it before the click comes
  box.onclick = () => { const same = box.was ?? (opened && cur === r); box.was = null; focusOn(r); opened = !same; info(); };
  return box;
}

function paint(r) {                              // only what is different, so nothing jumps
  if (!r.box) return;
  const [what, text, more] = lastOf(r), kind = r.kept && r.said && r.said !== r.kept.said && ['can', 'undo'].includes(what) ? '' : what;     // no new button where Good or Fake was just pressed
  const shows = JSON.stringify([kind, text, more, r.state, r.bars, asks(r), folder === LIBRARY, ['up', 'conv'].includes(chip) && chip]);
  if (shows === r.shows) return;
  r.shows = shows;
  const c = r.box.children, last = c[7], doubt = asks(r);
  c[1].replaceChildren(doubt ? mark('unsure', r.job.text) : mark(r.state, r.state === 'unsure' && r.reason || MARKS[r.state]));
  c[4].replaceChildren(...r.bars ? [bars(r.bars)] : []);
  c[6].textContent = r.kbps || ''; c[6].classList.toggle('fake', r.state === 'fake');
  put(r, last, { ask: () => [group('', button('pill', '', 'Use it', () => answer(r, 'use')), button('pill', '', 'Keep old', () => answer(r, 'keep')))],
    sound: () => [group('shy', button('pill', 'check', 'Good', () => answer(r, 'good')), button('pill', 'x', 'Fake', () => answer(r, 'fake')))],
    busy: () => [progress(text)], undo: () => [undoer(r)], here: () => [group('', button('pill', 'folder', 'Show the file', () => pywebview.api.reveal(text)))],
    word: () => [group('word', el('span', '', text)), group('shy again', upgrader(r))], can: () => [group('shy', upgrader(r))] }[kind]?.() || [], more);
}
function lastOf(r) {                             // what the last column shows: its kind, a text, and what is under the mouse
  if (r.doing) return ['busy', r.doing, ''];
  if (asks(r)) return ['ask', '', r.job.text];
  if (busy(r)) return ['busy', word(r.job), r.job.text];
  if (doubtful(r) && !['up', 'conv'].includes(chip)) return ['sound', '', ''];      // those are for Undo
  if (canUndo(r) && (!can(r) || ['up', 'conv'].includes(chip))) return ['undo', r.was?.name, ''];      // a bad one still needs a better one
  if (settled(r) && r.job.new && folder !== LIBRARY) return ['here', r.job.new, r.job.new];
  if (settled(r) && outcome(r.job)) return ['word', outcome(r.job), r.job.text];
  return [can(r) ? 'can' : '', '', ''];
}
const group = (cls, ...nodes) => { const g = el('span', cls); g.append(...nodes); return g; };
const progress = (text, cls = '') => group(cls, el('span', 'spin'), text);
const upgrader = r => button('pill', ...UP(), () => upgrade([r]));
function undoer(r) {
  const g = group(r.kept || ['up', 'conv'].includes(chip) ? 'was' : 'shy', button('pill', 'back', 'Undo', () => takeBack([r])));      // it's there for good, so it only stands out where it's new
  if (r.was && (chip === 'conv' || chip === 'up' && r.became === 'Replaced')) g.prepend(el('span', 'sm', `was ${format(r.was.name)}`), ...r.was.state === 'fake' ? [mark('fake')] : []);
  return g;
}
function put(r, last, nodes, more) {             // the focus stays in the row when its button goes away
  const focus = last.contains(document.activeElement);
  last.replaceChildren(...nodes); last.title = more || '';
  for (const b of r.box.querySelectorAll('button')) b.tabIndex = r === tabbed ? 0 : -1;
  if (focus) r.box.focus({ preventScroll: true });
}

// the keyboard is on one row at a time: Tab goes through its buttons and then on, the arrows go to the next row
let tabbed = null;
const lineup = () => adding ? shelved : rows;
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
