"""python -m unittest - Activity: what is running, what needs an answer, what is finished, and the way back from there."""
import unittest

from tests.ui.world import FAKE, GIG, OPEN, SIZES, Page, checked, chips, did, playlists, track

new = lambda n, became, lists='1', **more: track(n, became=became, undo=[[i for i in lists]], lists=lists, claims='AIFF lossless', kbps=1411, **more)
rows = [track('B fake.mp3', FAKE, level=160, lists='1', search='B fake'), track('C fake.mp3', FAKE, level=128, lists='1', search='C fake'), track('E good.mp3', lists='1'),
        track('G fake.mp3', FAKE, level=128, lists='2', search='G fake'), new('U new.aiff', 'Replaced', '12', was=dict(name='U.mp3', state='fake', path='U.mp3')), new('N <b>new</b>.aiff', 'Added', '2'),
        new('H one.aiff', 'Converted'), new('I two.aiff', 'Replaced', '12'), new('O before.aiff', 'Replaced'), new('P before.aiff', 'Converted', '12'), new('Q before.aiff', 'Added')]
FULL = {r['name'][0]: r['path'] for r in rows}


def entry(id, what, days=0, state='done', **more):
    """days: how long ago, and the page turns that into when"""
    return {**dict(id=id, when=days, what=what, state=state, name=id, place='1', was='', now='', path='', paths=[], text='', into=''), **more}


log = [entry('U was', 'upgrade', was='1', now='3', path=FULL['U']), entry('N <b>new</b>', 'new', place='2', now='3', path=FULL['N']), entry('G fake', 'upgrade', state='failed', place='2', was='1', path=FULL['G'], text='Nobody has a better one'),
       entry('Lost', 'new', state='failed', place='2', text='Only fakes'), entry('Friday', 'gig', 1, into='here', text='CDJ-2000', paths=[FULL['H'], FULL['I']]), entry('Friday 2', 'gig', 1, into='copy', text='CDJ-2000'),
       entry('Friday 3', 'gig', 1, into='copy', text='CDJ-3000'), entry('Broke', 'gig', 9, 'failed', into='copy', text='The disk is full'), entry('U before', 'upgrade', 9, was='1', now='3', path=FULL['U'])]
given = dict(status=checked(rows, playlists(rows, ('1', 'Friday', 0, ''), ('2', 'Acid', 0, ''), ('3', '<i>Odd</i>', 0, ''))), activity=log)

HELP = GIG + r'''
  answers.activity = answers.activity.map(e => ({ ...e, when: new Date().setHours(12, 0, 0, 0) / 1000 - e.when * 86400 }));
  const up = (tracks, state = 'working', more) => works(state, tracks.map(t => ({ place: '1', ...t })), { goal: { sound: 'upgrade' }, folder: '', ...more }), F = 'D:\\DJ\\f.aiff', asks_ = name => job(path(name), 'ask', 'May be another version', 'new', F);
  const fresh = (name, state, text = '', adds = 'coming', to = '2') => ({ path: 'new: ' + name, name, seconds: 200, kind: 'WAV', kbps: 1411, people: 3, whole: 3, small: 0, into: 'aiff', state, text, new: '', adds: adds && { playlist: to, state: adds, text: '' } });
  const seeks = (text, state, more) => ({ text, state, when: 0, asked: Date.now() / 1000, wait: 0, worse: 0, kinds: [], files: 0, people: 0, more: 0, versions: [], ...more });
  const finds = (...list) => { answers.finding = { state: list.length ? 'working' : 'done', text: '', new: list.length ? [seeks('x', 'done', { versions: list })] : [], waiting: [] }; };
  const deed_ = name => doings.find(a => a.name.startsWith(name)), box_ = name => deed_(name).box, end = name => box_(name).lastChild.textContent, cells = name => [...box_(name).children].map(c => c.textContent);
  const lines = () => { const found = {}; let part; for (const e of $('doings').children) if (e.matches('.part')) found[part = e.textContent] = []; else found[part].push(e.firstChild.textContent); return found; };
  const bars_ = name => [...box_(name).children[2].querySelectorAll('.bars')].map(e => e.className.trim()), left_ = () => [$('toActs').lastChild.textContent, $('toActs').lastChild.className, shown($('toActs').querySelector('.spin'))];
  const enter = async () => { $('toActs').click(); await wait(); };
'''
KINDS = HELP + r'''
  await wait(); said.calm = [left_(), asked]; answers.copies = [made_(COPY, '1')]; await copies();
  up([job(path('B'), 'downloading', 'Downloading 45%'), asks_('C'), job(path('E'), 'ready', 'Nobody')]); finds(fresh('Fen <b>x</b>', 'converting'), fresh('Later', 'waiting', '', 'waiting', null), fresh('Idle', '', '', '')); await follow();
  said.left = [left_(), [...$('lists').children].map(numbers_)]; await enter();
  said.header = [text('title'), text('about'), text('stopAll'), kinds(), text('toNew'), text('toGig'), shown($('search')), $('toActs').getAttribute('aria-current'), $('lists').querySelectorAll('[aria-current=true]').length, $('lists').querySelectorAll('[tabindex="0"]').length];
  said.lines = lines(); said.asked = asked;
  said.rows = Object.fromEntries(['B fake', 'C fake', 'Fen', 'Later', 'U was', 'N', 'G fake', 'Lost', 'Friday', 'Friday 2', 'Friday 3', 'Broke', 'U before', 'O', 'P', 'Q'].map(n => [n, [cells(n)[1], bars_(n).join(' '), cells(n)[3]]]));
  said.why = [box_('C fake').lastChild.title, box_('G fake').lastChild.title, box_('B fake').firstChild.title]; said.tags = $('doings').querySelectorAll('b, .r i i').length;
  said.chips = {}; for (const k of ['Needs you 1', 'Now 3', 'Done 6', 'Gigs 4', "Didn't work 3"]) { press(k); await wait(); said.chips[k] = acted.map(a => a.name); } said.still = asked; press('All 16');
  box_('U was').click(); await wait(); said.right = [$('draw').querySelector('h2').textContent, box_('U was').classList.contains('open')]; box_('U was').click(); said.shut = [$('draw').hidden, box_('U was').classList.contains('open')]; box_('Lost').click(); said.lost = $('draw').hidden;
  list('Friday').click(); said.away = [shown($('list')), shown($('acts')), kinds(), text('bin'), text('stopAll'), $('toActs').getAttribute('aria-current')];
  up([asks_('C'), asks_('B')], 'almost'); finds(); await follow(); said.ears = left_(); await enter(); said.only = [text('about'), text('stopAll')];
  works('idle', []); await follow(); said.over = [left_(), text('about')];
'''
BUTTONS = HELP + r'''
  up([job(path('B'), 'looking'), asks_('C')]); finds(fresh('Fen', 'downloading', 'Downloading 5%'), fresh('Two', 'waiting')); await follow(); await enter(); take();
  press('Stop', box_('Fen')); await wait(); said.stop = take(); box_('C fake').querySelector('.play').click(); said.play = [take(), box_('C fake').querySelector('.play').title];
  press('Use new', box_('C fake')); await wait(); said.use = take(); press('Keep old', box_('C fake')); await wait(); said.keep = take();
  $('stopAll').click(); said.stopping = [text('stopAll'), $('stopAll').disabled]; await wait(); said.all = take(); up([asks_('C')], 'almost'); await follow(); $('stopAll').click(); const word_ = text('stopAll'); await wait(); said.fresh = [word_, ...take()]; finds(); await follow();
  press('Try again', box_('G fake')); await wait(); said.again = take(); up([job(path('G'), 'looking')]); await follow(); said.running = box_('G fake').lastChild.textContent + doings.filter(a => a.name === 'G fake').map(a => ends(a)[0]).join();
  works('idle', []); await follow();
  const u_ = all.find(r => r.path === log.find(e => e.name === 'U was').path); u_.doubt = log.find(e => e.name === 'U was').text = 'May be another version'; drawActs(); said.doubt = [end('U was'), box_('U was').lastChild.title]; u_.doubt = log.find(e => e.name === 'U was').text = ''; drawActs();
  answers.undo = 'Close rekordbox first'; press('Undo', box_('U was')); said.doing = end('U was'); await wait(); said.undo = [take(), text('said'), end('U was')]; press('Undo', box_('N')); await wait(); said.new_ = take(); press('Undo', box_('P')); await wait(); said.before = take();
  const back = (name, to) => { const { box, homes, kept, words, ...r } = row(name); return [{ ...r, undo: [], away: true, lists: [] }, ...to ? [{ ...r, path: to, name: to, undo: [], became: '', back: true }] : []]; };
  const api_ = window.pywebview.api; let hidden = all.find(r => r.name[0] === 'I'); all.splice(all.indexOf(hidden), 1);      // it was upgraded and then converted, so it's only there again after the first Undo
  window.pywebview.api = new Proxy({}, { get: (_, name) => name === 'undo' ? async (...args) => { calls.push(['undo', ...args]); const first = args[0] === path_h; if (first) { const { box, homes, ...r } = hidden; return [...back('H'), r]; } answers.activity = answers.activity.filter(e => e.paths.length < 2); return back('I', 'I.mp3'); } : api_[name] });
  const path_h = path('H'); drawActs(); const before = asked; press('Undo all', box_('Friday')); await wait(60); said.gig = [take(), text('said'), !!doings.find(a => a.name === 'Friday'), asked - before]; window.pywebview.api = api_;
  answers.plan = 'x'; press('Try again', box_('Broke')); await wait(); said.choose = [take(), $('gigTitle').textContent]; shutGig(); press('Try again', box_('Lost')); await wait(); said.search = [take(), text('title'), $('new').value]; $('done').click();
'''
# one track of an upgrade is stopped, and then the last one. The first one still waits for its cues
STOPS = HELP + r'''
  const waits_ = name => job(path(name), 'waiting'), tried_ = name => row(name).job?.text ?? null; up([waits_('B'), waits_('G'), asks_('C')]); await follow(); await enter(); said.rows = ['B', 'G', 'C'].map(end);
  answers.tried = { [path('B')]: 'You kept both. Set the cues' }; up([waits_('G'), asks_('C')]); take(); press('Stop', box_('B fake')); await wait(); said.one = [take(), lines().Now, doings.filter(a => a.state === 'failed').map(a => a.name), tried_('B')];
  answers.getting_ready = { ...answers.getting_ready, state: 'rekordbox', text: OPEN }; await follow(); said.bar = text('banner'); up([], 'done'); take(); press('Stop', box_('G fake')); await wait(); said.last = [take(), lines().Now ?? '', text('banner'), tried_('G'), left_()[0]];
  works('working', [{ ...job(path('E'), 'converting'), olds: [], as_: 'AIFF' }], { goal: { sound: 'same' } }); await follow(); said.convert = cells('E')[1] + ', ' + end('E'); take(); press('Stop', box_('E')); await wait(); said.converted = take();
  stopping = true; drawActs(); said.all = end('E'); stopping = false;
  up([job(path('G'), 'stopping')]); await follow(); said.ends = [end('G'), left_()[0]];
'''
# two copies for the same player, the newest first, and their playlist has another name by now
RENAMED = HELP + r'''
  answers.copies = ['Night (CDJ-2000)', 'Party (CDJ-2000)'].map(f => ({ ...made_(f, '1'), goal: { sound: f } })); const gig_ = answers.activity.find(e => e.name === 'Friday 2');
  answers.activity = [{ ...gig_, id: 'p', name: 'Party', path: 'Party (CDJ-2000)' }, { ...gig_, id: 'g', name: 'Deleted', path: 'Deleted (CDJ-2000)' }, ...answers.activity];
  await copies(); await enter(); said.opens = [];
  for (const name of ['Party', 'Friday 2', 'Deleted', 'Friday 3']) { box_(name).click(); await wait(); said.opens.push($('gig').open && $('gigTitle').textContent); if ($('gig').open) shutGig(); await wait(); }
  answers.activity = ['Party (CDJ-2000)', 'Deleted (CDJ-2000)', ''].map(path => ({ ...gig_, id: path, name: path || 'Before', path, state: 'failed', text: 'Not answered' })); await askActs(); answers.plan = 'x'; take();
  said.again = []; for (const a of answers.activity) { press('Try again', box_(a.name)); await wait(); said.again.push(...take()); shutGig(); await wait(); }
'''
GIGS = HELP + r'''
  answers.copies = [made_(COPY, '1')]; const some = [job(path('B'), 'ready'), job(path('C'), 'looking'), job(path('G'), 'waiting'), job(path('E'), 'ask', 'Nobody knows', 'sound')];
  works('working', some); await follow(); await copies(); await enter(); said.runs = [left_(), text('about'), lines().Now, cells('Friday').slice(1), kinds().slice(0, 3)]; const wheel = box_('Friday').querySelector('.spin'), stop_ = box_('Friday').querySelector('.pill');
  works('working', some, { done: 2 }); await follow(); said.later = [end('Friday'), wheel === box_('Friday').querySelector('.spin'), stop_ === box_('Friday').querySelector('.pill')]; box_('Friday').click(); await wait(); said.window = box()[0]; shutGig(); await wait();
  take(); press('Stop', box_('Friday')); said.stopping = end('Friday'); await wait(); said.stop = take(); stopping = false; works('rekordbox', some, { text: OPEN }); await follow(); said.waits = [end('Friday'), box_('Friday').lastChild.title];
  const earlier = () => lines().Earlier; said.made = [earlier()]; works('almost', [...some, job(path('P'), 'ready', '', '', path('P'))]); await follow(); said.made.push(earlier()); works('almost', some); await follow(); said.almost = [left_(), text('about'), lines()['Needs you'], end('Friday'), text('stopAll')]; press('Almost', box_('Friday')); await wait(); said.questions = box()[1].includes('Nobody knows'); shutGig(); await wait();
  works('idle', []); await follow(); answers.copy_tracks = []; press('Gig-ready', box_('Friday 2')); await wait(); said.ready = [box(), text('title')]; shutGig(); works('working', some, { goal: goal({ into: 'here' }), folder: '' }); await follow(); said.here = cells('Friday')[1];
  const two = [job(path('B'), 'ready'), job(path('E'), 'ask', 'Nobody knows', 'sound'), job(path('C'), 'ask', 'May be another version', 'new', 'D:\\DJ\\f.aiff')];
  works('almost', two); await follow(); await wait(); said.two = [text('about'), left_()[0], kinds()[1], end('Friday'), text('said')];
  answers.activity = [{ ...answers.activity[0], id: 'left', what: 'gig', state: 'failed', name: 'Left', path: '', was: '', now: '', text: 'Not answered', into: 'copy' }, ...answers.activity]; up([job(path('G'), 'looking')]);
  press('Try again', box_('G fake')); await wait(); said.gone = [lines()['Needs you'] ?? '', cells('Left').slice(1)];
  up([job(path('B'), 'looking'), { ...job(path('G'), 'looking'), place: '2' }, { ...job(path('C'), 'looking'), place: null }]); await follow(); said.places = ['B', 'G fake', 'C'].map(n => cells(n)[1]);
'''
MOVES = HELP + r'''
  const jobs = (...names) => names.map(n => job(path(n), 'downloading', 'Downloading 5%')), top = name => Math.round(box_(name).getBoundingClientRect().top), view = $('acts');
  up(jobs('B', 'C')); await follow(); await enter(); const same = box_('B fake'), wheel = same.querySelector('.spin'), text_ = wheel.nextSibling; let redrawn = 0;
  new MutationObserver(list => redrawn += list.length).observe($('doings'), { childList: true, subtree: true }); const old = asked;
  await follow(); await wait(); said.nothing = [redrawn, asked - old]; up([job(path('B'), 'downloading', 'Downloading 60%'), ...jobs('C')]); await follow(); await wait(); said.percent = [redrawn, text_.data, same === box_('B fake'), wheel === same.querySelector('.spin'), asked - old];
  box_('O').scrollIntoView({ block: 'center' }); box_('P').focus({ preventScroll: true }); let was = top('P'); const at_ = view.scrollTop;
  up([...jobs('B', 'C'), asks_('G')]); await follow(); said.question = [top('P') - was, view.scrollTop > at_, document.activeElement === box_('P'), acted[0].name];
  answers.activity = [{ ...answers.activity[0], id: 'x', name: 'Fresh', path: '' }, { ...answers.activity[0], id: 'y', name: 'Other', path: '' }, ...answers.activity]; up([...jobs('B'), asks_('G')]); await follow(); await wait(); said.finished = [top('P') - was, asked - old, lines().Today.slice(0, 2)];
  document.activeElement.blur(); view.scrollTop = 200; const first = acted.find(a => a.box.getBoundingClientRect().top >= view.getBoundingClientRect().top).name; was = top(first); up(jobs('B')); await follow(); await wait(); said.scrolled = top(first) - was;
  view.scrollTop = 0; up([...jobs('B'), asks_('C')]); await follow(); said.start = [view.scrollTop, acted[0].name];
'''
KEYS = HELP + r'''
  up([asks_('C'), job(path('B'), 'looking')]); await follow(); await enter(); $('toActs').focus(); key('ArrowDown'); said.first = [cur.name, document.activeElement === box_('C fake')]; take(); key(' '); said.space = take();
  key('ArrowDown'); said.next = cur.name; key('Enter'); await wait(); said.enter = $('draw').querySelector('h2').textContent; key(' '); said.old = take(); key('Escape'); said.escape = [$('draw').hidden, document.activeElement === box_('B fake')];
  said.tab = [box_('B fake').tabIndex, [...box_('C fake').querySelectorAll('button')].map(b => b.tabIndex), box_('C fake').tabIndex]; key('ArrowUp'); said.up = [...box_('C fake').querySelectorAll('button')].map(b => b.tabIndex);
  box_('C fake').querySelectorAll('button')[1].focus(); up([job(path('B'), 'looking')]); await follow(); await wait(); said.gone = [cur.name, document.activeElement === box_('B fake')];
  focusOn(deed_('Broke')); key('Enter'); said.nothing = [$('draw').hidden, $('gig').open]; $('find').focus(); key('ArrowDown'); said.find = document.activeElement === list('All tracks');
'''
MORE = HELP + r'''
  answers.copies = [{ ...made_(COPY, '1'), state: 'unfinished' }]; await copies(); await enter(); said.unfinished = end('Friday 2'); const log_ = answers.activity; answers.activity = [{ ...log_[4], id: 'half', name: 'Half', state: 'failed', text: 'You stopped it', paths: [path('O'), path('Q')] }, ...log_]; await askActs();
  said.half = [cells('Half').slice(1), box_('Half').querySelector('.word').textContent, doings.filter(a => a.part === 'Earlier').map(a => a.name)]; take(); press('Undo all', box_('Half')); await wait(60); said.halfway = take(); answers.activity = log_; await askActs(); $('acts').scrollTop = 0; box_('Lost').focus({ preventScroll: true }); const top = Math.round(box_('Lost').getBoundingClientRect().top);
  up([job(path('C'), 'ask', 'x', 'new', 'D:\\DJ\\c.mp3'), job(path('G'), 'looking')]); await follow(); said.focus = Math.round(box_('Lost').getBoundingClientRect().top) - top; said.mp3 = bars_('C fake').join(' ');
  said.busy = [...$('doings').querySelectorAll('.r')].filter(e => e.firstChild.textContent === 'G fake').map(e => e.lastChild.textContent);
  $('stopAll').click(); await wait(); said.stopping = [text('stopAll'), $('stopAll').disabled]; let was = asked; await follow(); said.same = asked - was;
  const { box: b_, homes, ...e } = row('E'); answers.changed = [{ old: '', new: true, rows: [{ ...e, path: 'x.mp3', name: 'x.mp3' }] }]; await follow(); said.news = asked - was; const c = asks_('C');
  up([c, job(path('G'), 'waiting')], 'almost'); await follow(); await wait(); said.over = [lines().Now ?? '', text('said')];
  let slow; const api_ = window.pywebview.api, rest = answers.activity; window.pywebview.api = new Proxy({}, { get: (_, name) => name === 'activity' ? () => new Promise(done => slow = done) : api_[name] });
  askActs(); const first = slow; askActs(); slow(rest.slice(0, 1)); await wait(); first(rest); await wait(); said.late = log.length; window.pywebview.api = api_;
  works('working', []); await follow(); focusOn(deed_('Friday')); key('Enter'); await wait(); said.enter = $('gig').open;
  works('idle', []); answers.finding = { state: 'rekordbox', text: OPEN, new: [], waiting: [fresh('Oru - Night Ferry', 'found', '', 'rekordbox', '1')] }; await follow(); take();
  said.waited = [left_(), text('banner'), lines().Now, cells('Oru').slice(1)];
  toNew(''); said.bannerStop = shown($('banner').querySelector('button')); back(); await enter();
  press('Stop', box_('Oru')); await wait(); said.waitedStop = take();
  const twoW = [fresh('Oru', 'found', '', 'waiting', '1'), fresh('Naktis', 'found', '', 'waiting', '1')];
  say(''); answers.finding = { state: 'working', text: '', new: [], waiting: twoW }; await follow();
  answers.changed = [...answers.changed, { old: '', new: true, rows: [{ ...e, path: 'o.aiff', name: 'o.aiff' }] }]; answers.finding = { state: 'working', text: '', new: [], waiting: [twoW[1]] }; await follow(); const mid = text('said');
  answers.changed = [...answers.changed, { old: '', new: true, rows: [{ ...e, path: 'n.aiff', name: 'n.aiff' }] }]; answers.finding = { state: 'idle', text: '', new: [], waiting: [] }; await follow();
  said.twoWaited = [mid, text('said')];
'''
SEARCH = HELP + r'''
  const v = name => ({ ...fresh(name, '', '', ''), path: 'new: ' + name }), find_ = (...list) => { answers.finding = { state: 'working', text: '', new: list }; };
  list('Friday').click(); $('toNew').click(); find_(seeks('fen <b>x</b>', 'looking')); type('new', 'fen <b>x</b>'); $('ask').requestSubmit(); await wait(); $('done').click(); await enter(); take();
  const name_ = 'fen <b>x</b>'; said.runs = [left_(), text('about'), lines().Now, cells(name_).slice(1), text('stopAll'), kinds()];
  const wheel = box_(name_).querySelector('.spin'); find_(seeks(name_, 'looking', { files: 12, people: 9, versions: [v('One'), v('Two')] })); await follow(); said.more = [end(name_), wheel === box_(name_).querySelector('.spin'), box_(name_).lastChild.title];
  press('Stop', box_(name_)); await wait(); said.stop = take(); find_(seeks(name_, 'looking'), seeks('later', 'waiting', { wait: 20 })); await follow(); said.waits = [left_()[0], end('later')]; $('stopAll').click(); await wait(); said.all = take();
  const over_ = [seeks(name_, 'done', { files: 12, people: 9, versions: [v('One'), v('Two')], more: 3 }), seeks('nobody', 'done'), seeks('poor', 'done', { worse: 1, kinds: ['MP3 192'] }), seeks('halt', 'stopped'), seeks('old', 'done', { versions: [v('Four')], asked: Date.now() / 1000 - 86400 * 9 }), seeks('taken', 'done', { versions: [{ ...v('Three'), state: 'found', new: 'D:\\\\t.aiff' }] })];
  find_(...over_); answers.finding.state = 'done'; await follow(); await wait(); const today = lines().Today;
  said.over = [left_()[0], today.filter(n => over_.some(s => s.text === n)), [name_, 'nobody', 'poor', 'halt', 'old'].map(n => cells(n).at(-1)), today.includes('old'), doings.some(a => a.name === 'taken')];
  press("Didn't work 6"); await wait(); said.failed = acted.map(a => a.name).filter(n => over_.some(s => s.text === n)); press('All 17');
  press('5 versions', box_(name_)); await wait(); said.opens = [text('title'), [...$('versions').querySelectorAll('h2')][0].textContent, take()]; go(acts); await wait(); box_(name_).click(); await wait(); said.click = [adding, addPlace.name, $('draw').hidden]; go(acts); await wait();
  press('Try again', box_('nobody')); await wait(); said.again = [take(), $('new').value, text('title')];
'''
SIZE = HELP + r'''
  up([asks_('C'), job(path('B'), 'downloading', 'Downloading 45%')]); await follow(); await enter();
  const wide = e => e.scrollWidth <= e.clientWidth + 1, whole_ = b => { const x = b.getBoundingClientRect(), y = b.closest('.last').getBoundingClientRect(); return x.left >= y.left - 1 && x.right <= y.right + 1; };
  said.fits = [wide($('acts')), [...$('doings').querySelectorAll('button')].filter(b => !whole_(b)).map(b => b.textContent), ['Gig, changed', 'Gig, copy for CDJ-2000'].filter(t => ![...$('doings').querySelectorAll('.sm')].filter(e => e.textContent === t).every(wide))];
  said.before = shown(box_('U was').querySelector('.before')); said.name = box_('B fake').firstChild.offsetWidth > 150; said.line = $('toActs').getBoundingClientRect().bottom <= $('settings').getBoundingClientRect().top;
  works('almost', all.slice(0, 2).map(r => job(r.path, 'ask', 'Nobody knows', 'sound'))); await follow(); const [ears, almost] = box_('Friday').lastChild.firstChild.children;
  said.gig = [ears, almost].map(e => [e.textContent, wide(e) && whole_(e) && getComputedStyle(e).visibility === 'visible' && !e.closest('.shy')]);
'''
FOLDER = HELP + r'''
  await wait(); said.line = shown($('toActs')); await enter(); go(whole); up([job(path('B'), 'looking')]); await follow(); await enter(); said.rows = [lines().Now, left_()[0], looks, end('Lost')];
'''

# downloads from a folder: one that is finished, one whose file is gone, one that didn't work, and an upgrade that didn't. The first file is in the list, and has an Undo from something else
LOOSE = HELP + r'''
  await wait(); await enter(); said.rows = ['Had', 'Lost it', 'B fake', 'C fake'].map(n => [cells(n)[1], bars_(n).join(' '), cells(n)[3]]); said.title = box_('Had').lastChild.title; said.tags = $('doings').querySelectorAll('.r i i').length;
  take(); const before = asked; answers.activity = answers.activity.map(e => e.name.startsWith('Had') ? { ...e, path: '' } : e); press('Show the file', box_('Had')); await wait(); said.pressed = [take(), asked - before, end('Had')];
  const goal_ = { goal: { sound: 'upgrade', into: 'loose' } }; up([job(path('B'), 'downloading', 'Downloading 45%'), job(path('G'), 'looking')], 'working', goal_); await follow(); said.runs = ['B', 'G'].map(n => cells(n).slice(1));
  take(); press('Stop', box_('G')); await wait(); said.stop = take();
'''
loose = [entry('Had <i>it</i>', 'upgrade', into='loose', place=None, was='1', now='3', path=FULL['U']), entry('Lost it', 'upgrade', into='loose', place=None, was='1', now='3'),
         entry('B fake', 'upgrade', state='failed', into='loose', place=None, was='1', path=FULL['B'], text='Nobody has a better one'), entry('C fake', 'upgrade', state='failed', was='1', path=FULL['C'], text='Nobody has a better one')]


class Activity(Page):
    pages = dict(loose=(LOOSE, dict(given, activity=loose)), loose_folder=(LOOSE, dict(given, activity=loose, status=checked(rows, folder=r'D:\Music'))), renamed=(RENAMED, given), kinds=(KINDS, given), buttons=(BUTTONS, given), stops=(STOPS, given), gigs=(GIGS, given), moves=(MOVES, given), keys=(KEYS, given), more=(MORE, given), search=(SEARCH, given),
                 folder=(FOLDER, dict(given, status=checked(rows, folder=r'D:\Music'))), **{str(size): (SIZE, dict(given, size=size)) for size in SIZES})

    def test_the_line_on_the_left(self):
        self.says('kinds', calm=[['', 'ears', False], 0], left=[['3 left', 'busy', True], ['2 1', '1 1', '', '1', '']], ears=['2 need you', 'ears', False], over=[['', 'ears', False], 'Nothing is running'])

    def test_what_is_above_the_list(self):
        self.says('kinds', header=['Activity', '3 left, 1 needs your ears', 'Stop all', did('All 16', 'Needs you 1', 'Now 3', 'Done 6', 'Gigs 4', "Didn't work 3"), '', '', False, 'true', 0, 1], only=['2 need your ears', ''])

    def test_the_parts_and_their_order(self):
        parts = self.said['kinds']['lines']
        self.assertEqual([*parts][:4] + [*parts][5:], ['Needs you', 'Now', 'Today', 'Yesterday', 'Earlier'])
        self.assertRegex([*parts][4], r'^\d+ \w+ \d{4}$')
        self.assertEqual([*parts.values()], [['C fake'], ['Fen <b>x</b>', 'Later', 'B fake'], ['U was', 'N <b>new</b>', 'G fake', 'Lost'], ['Friday', 'Friday 2', 'Friday 3'], ['Broke', 'U before'], ['O before', 'P before', 'Q before']])

    def test_each_kind_of_row(self):
        rows = {'B fake': ['Upgrade, Friday', 'bars b1', '45%Stop'], 'C fake': ['Upgrade, Friday', 'bars b1 bars b3', 'Use newKeep old'], 'Fen': ['New, Acid', '', 'ConvertingStop'], 'Later': ['New', '', 'WaitingStop'],
                'U was': ['Upgrade, Friday', 'bars b1 bars b3', 'Undo'], 'N': ['New, Acid', 'bars b3', 'Undo'], 'G fake': ['Upgrade, Acid', 'bars b1', 'Nobody has a better oneTry again'], 'Lost': ['New, Acid', '', 'Only fakesTry again'],
                'Friday': ['Gig, changed', '', 'Undo all'], 'Friday 2': ['Gig, copy for CDJ-2000', '', 'Gig-ready'], 'Friday 3': ['Gig, copy for CDJ-3000', '', ''], 'Broke': ['Gig', '', 'The disk is fullTry again'],
                'U before': ['Upgrade, Friday', 'bars b1 bars b3', ''], 'O': ['Upgrade, Friday', 'bars b3', 'Undo'], 'P': ['Converted', 'bars b3', 'Undo'], 'Q': ['New, Friday', 'bars b3', 'Undo']}
        for name, cells in rows.items():
            with self.subTest(name):
                self.assertEqual(self.said['kinds']['rows'][name], cells)
        self.says('kinds', why=['May be another version', 'Nobody has a better one', 'B fake'], tags=0)

    def test_the_chips(self):
        self.says('kinds', chips={'Needs you 1': ['C fake'], 'Now 3': ['Fen <b>x</b>', 'Later', 'B fake'], 'Done 6': ['U was', 'N <b>new</b>', 'U before', 'O before', 'P before', 'Q before'],
                                  'Gigs 4': ['Friday', 'Friday 2', 'Friday 3', 'Broke'], "Didn't work 3": ['G fake', 'Lost', 'Broke']})

    def test_when_the_app_is_asked(self):
        self.says('kinds', asked=1, still=1)
        self.says('moves', nothing=[0, 0], percent=[0, '60%', True, True, 0])

    def test_a_click_opens_the_track(self):
        self.says('kinds', right=['U new', True], shut=[True, False], lost=True)

    def test_back_to_a_playlist(self):
        self.says('kinds', away=[True, False, chips('All 9', 'Fake 1', 'Not sure 1', '320 1', 'Lossless 6'), '', '', 'false'])

    def test_stop(self):
        self.says('buttons', stop=[['stop_finding', ['new: Fen']]], stopping=['Stopping', True], all=[['stop_getting_ready'], ['stop_finding', ['new: Fen', 'new: Two']]], fresh=['Stopping', ['stop_finding', ['new: Fen', 'new: Two']]])

    def test_stop_for_one_track_of_an_upgrade(self):
        self.says('stops', rows=['WaitingStop', 'WaitingStop', 'Use newKeep old'], one=[[['stop_track', FULL['B']]], ['G fake'], ['G fake', 'Lost', 'Broke'], 'You kept both. Set the cues'],
                  bar=OPEN + 'Stop', last=[[['stop_track', FULL['G']]], '', '', None, ''], convert='Convert to AIFF, ConvertingStop', converted=[['stop_track', FULL['E']]], all='Converting', ends=['Stopping', '1 left'])

    def test_an_answer(self):
        self.says('buttons', play=[[['play', r'D:\DJ\f.aiff']], 'Play new'], use=[['answer', FULL['C'], 'use', False]], keep=[['answer', FULL['C'], 'keep', False]])

    def test_one_that_may_be_another_version(self):
        self.says('buttons', doubt=['May be another versionUndo', "May be another version. Listen to it, and press Undo if it's the wrong one"])

    def test_undo(self):
        self.says('buttons', doing='Undoing', undo=[[['undo', FULL['U'], None]], 'Close rekordbox first', 'Undo'], new_=[['undo', FULL['N'], ['2']]], before=[['undo', FULL['P'], None]])

    def test_undo_all_of_a_gig(self):
        self.says('buttons', gig=[[['undo', FULL['H'], ['1'], True], ['undo', FULL['I'], ['1'], True]], '2 tracks are back as they were', False, 1])

    def test_try_again(self):
        self.says('buttons', again=[['upgrade', [FULL['G']], '2']], choose=[[['plan', '1', None]], 'Get Friday gig-ready'], search=[[['look', 'Lost', False]], 'Acid', 'Lost'])

    def test_a_gig_opens_its_copy_after_the_playlist_got_another_name(self):
        self.says('renamed', opens=['Party (CDJ-2000)', 'Night (CDJ-2000)', False, False])

    def test_try_again_opens_the_choices_of_the_copy(self):
        self.says('renamed', again=[['plan', '1', dict(sound='Party (CDJ-2000)')], ['plan', '1', None], ['plan', '1', None]])

    def test_a_gig_is_one_row(self):
        self.says('gigs', runs=[['2 left', 'busy', True], '2 left', ['Friday'], ['Gig, copy for CDJ-2000', '', '25%Stop'], did('All 13', 'Now 2')[:3]], later=['50%Stop', True, True], window='Friday (CDJ-2000)',
                  stopping='Stopping', stop=[['stop_getting_ready']], waits=['WaitingStop', OPEN], here='Gig')

    def test_a_gig_with_questions(self):
        self.says('gigs', almost=[['1 needs you', 'ears', False], '1 needs your ears', ['Friday'], '1 needs your earsAlmost', ''], questions=True,
                  two=['2 need your ears', '2 need you', 'Needs you 2', '2 need your earsAlmost', 'Friday needs your ears'])

    def test_a_gig_that_nobody_answered(self):
        """Something else was started from here, so its line has to be there right away."""
        self.says('gigs', gone=['', ['Gig', '', 'Not answeredTry again']])

    def test_the_playlist_where_the_button_was(self):
        self.says('gigs', places=['Upgrade, Friday', 'Upgrade, Acid', 'Upgrade'])

    def test_what_a_gig_made_until_now_is_not_from_earlier(self):
        self.says('gigs', made=[['O before', 'P before', 'Q before'], ['O before', 'Q before']])

    def test_the_last_steps_of_a_copy(self):
        self.says('gigs', ready=[['Friday (CDJ-2000)', 'Gig-ready1Open rekordbox2File > Import > Import PlaylistShow the file3export to your stick'], 'Activity'])

    def test_nothing_moves_away_from_the_mouse(self):
        self.says('moves', question=[0, True, True, 'G fake'], finished=[0, 1, ['Fresh', 'Other']], scrolled=0, start=[0, 'C fake'])

    def test_the_keys(self):
        self.says('keys', first=['C fake', True], space=[['play', r'D:\DJ\f.aiff']], next='B fake', enter='B fake', old=[['play', FULL['B']]], escape=[True, True],
                  tab=[0, [-1, -1, -1], -1], up=[0, 0, 0], gone=['B fake', True], nothing=[True, False], find=True)

    def test_an_unfinished_copy_is_not_ready(self):
        self.says('more', unfinished='')

    def test_a_gig_that_was_stopped_halfway(self):
        self.says('more', half=[['Gig, changed', '', 'You stopped itTry againUndo all'], 'You stopped it', ['P before']], halfway=[['undo', FULL['O'], ['1'], True], ['undo', FULL['Q'], ['1'], True]])

    def test_what_has_the_focus_does_not_move(self):
        self.says('more', focus=0)

    def test_more_about_a_run(self):
        self.says('more', mp3='bars b1 bars b2', busy=['SearchingStop', 'Nobody has a better one'], stopping=['Stopping', True], same=0, over=['', '1 needs your ears.'], enter=True)

    def test_a_waiting_track_after_restart(self):
        self.says('more', waited=[['1 left', 'busy', True], OPEN + 'Stop', ['Oru - Night Ferry'], ['New, Friday', '', 'WaitingStop']], bannerStop=True,
                  waitedStop=[['stop_finding', ['new: Oru - Night Ferry']]], twoWaited=['', '2 tracks added. In rekordbox, select them and choose Analyze Track.'])

    def test_a_new_track_asks_again_and_a_late_answer_does_not_count(self):
        self.says('more', news=1, late=1)

    def test_a_search_that_runs(self):
        name = 'fen <b>x</b>'
        self.says('search', runs=[['1 left', 'busy', True], '1 left', [name], ['Search, Friday', '', 'SearchingStop'], 'Stop all', did('All 13', 'Now 1', 'Done 6', 'Gigs 4', "Didn't work 3")],
                  more=['12 filesStop', True, '12 files from 9 people so far, in 2 versions'], stop=[['stop_finding', None, name]], waits=['2 left', 'WaitingStop'], all=[['stop_finding', None]])

    def test_a_search_that_is_over(self):
        name = 'fen <b>x</b>'
        self.says('search', over=['', [name, 'nobody', 'poor', 'halt'], ['5 versions', 'Nobody has itTry again', 'Only as MP3 192Try again', 'StoppedTry again', '1 version'], False, False], failed=['nobody', 'poor', 'halt'],
                  opens=['Friday', name, []], click=[True, 'Friday', True], again=[[['look', 'nobody', False]], 'nobody', 'All tracks'])

    def test_both_sizes(self):
        for size in SIZES:
            self.says(str(size), fits=[True, [], []], before=True, name=True, line=True, gig=[['2 need your ears', True], ['Almost', True]])

    def test_a_download_from_a_folder(self):
        for page, download, upgrade, place in (('loose', '', 'Try again', ', Friday'), ('loose_folder', 'Try again', '', '')):      # a folder has no playlists
            self.says(page, rows=[['Download', 'bars b1 bars b3', 'Show the file'], ['Download', 'bars b1 bars b3', ''], ['Download', 'bars b1', 'Nobody has a better one' + download],
                                  ['Upgrade' + place, 'bars b1', 'Nobody has a better one' + upgrade]], title=FULL['U'], tags=0, pressed=[[['reveal', FULL['U']]], 1, ''],
                      runs=[['Download', '', '45%Stop'], ['Download', '', 'SearchingStop']], stop=[['stop_track', FULL['G']]])

    def test_in_a_folder(self):
        self.says('folder', line=True, rows=[['B fake'], '1 left', 0, 'Only fakes'])


if __name__ == '__main__':
    unittest.main()
