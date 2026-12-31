"""python -m unittest - the search for new tracks in the window, and how they get into a playlist."""
import unittest

from tests.ui.world import OPEN, SIZES, Page, checked, chips, few, playlists, some, track

HELP = r'''
  const v = (name, kind, kbps, state = '', text = '', new_ = '', adds = null) => ({ path: 'new: ' + name, name, seconds: 200, kind, kbps, people: 9, whole: /^MP3/.test(kind) ? 0 : 6, small: 4, into: '', state, text, new: new_, adds });
  const search = (text, versions, more) => ({ text, state: 'done', wait: 0, note: '', worse: 0, kinds: [], files: versions.length && 9, people: versions.length && 7, more: 0, versions, ...more });
  const to = (playlist, state = 'coming', text = '') => ({ playlist, state, text }), sees = e => +getComputedStyle(e).opacity;
  const box = name => [...versions.values()].find(x => x.name === name).box, end = name => box(name).lastChild.textContent, under = name => box(name).lastChild.title;
  const finds = (list, state = 'working', text = '') => { answers.finding = { state, text, new: [search('oru', list)] }; return follow(); };
  const comes = (path, lists, more) => { const old = answers.status.results[0], name = path.split('\\').at(-1);
    answers.changed.push({ old: '', new: !more?.known, rows: [{ ...old, path, name, state: 'good', bars: '2', verdict: 'OK', claims: 'MP3 320', kbps: 320, search: '', lists, became: 'Added', was: null, undo: [lists], ...more }] }); };
  const fakes = name => beside(name);
'''
NEW = HELP + r'''
  list('Friday').click(); type('search', 'oru copper'); press('Find “oru copper” as a new track'); await wait(); said.sent = [take(), text('title'), $('new').value, shown($('list')), text('done')];
  answers.finding = { state: 'working', text: '', new: [search('oru copper', [v('Oru (Dub)', 'WAV', 1411), v('Oru', 'MP3 320', 320)], { worse: 1, kinds: ['MP3 192'] })] }; await follow();
  const lines = () => [...$('versions').children].map(b => b.className === 'lead' ? [...b.querySelectorAll('h2, p')].map(e => e.textContent).join('') : [...b.children].map(c => c.textContent).join('|'));
  said.versions = lines(); said.grey = [box('Oru (Dub)').children[1].children.length, box('Oru (Dub)').children[4].firstChild.className, $('versions').querySelectorAll('i i, em').length];
  press('MP3 320', box('Oru')); await wait(); said.add = take();
  const now = (...more) => { answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, ...more); return follow(); };
  await now('downloading', 'Downloading 45%', '', to('1')); said.progress = [box('Oru').querySelector('.word').textContent, $('toActs').lastChild.textContent, text('shelfHead').includes('Stop')];
  const stop = box('Oru').querySelector('.shy button'); said.hidden = [stop.textContent, sees(stop.parentNode)];
  box('Oru').focus(); stop.focus(); said.keyboard = [stop.tabIndex, document.activeElement === stop];
  await now('downloading', 'Downloading 60%', '', to('1')); said.later = [document.activeElement === stop, box('Oru').querySelector('.word').textContent, under('Oru')];
  stop.click(); await wait(); said.stop = take();
  await now(); said.stopped = [end('Oru'), document.activeElement === box('Oru'), text('shelfHead').includes('Stop')];
  answers.finding.new.unshift(search('waits', [], { state: 'waiting' })); await follow(); press('Stop', $('versions').firstChild); await wait(); said.one = [take(), [...$('versions').querySelectorAll('.lead .pill')].map(shown)]; answers.finding.new.shift();
  const both = answers.finding.new[0].versions, [dub] = both; both[0] = v('Oru (Dub)', 'WAV', 1411, 'waiting', '', '', to('1')); await now('downloading', '', '', to('1')); press('Stop all', $('shelfHead')); await wait(); said.all = take(); both[0] = dub;
  await now('downloading', 'Downloading 60%', '', to('1'));
  $('done').click(); said.back = [shown($('list')), names(), $('search').value]; list('All tracks').click(); $('toNew').click(); said.stay = lines().length;
  await now('found', 'MP3 320', 'D:\\DJ\\oru.mp3');
  said.found = [box('Oru').querySelector('.word').textContent, box('Oru').children[1].firstChild.className, box('Oru').children[4].firstChild.className.trim(), under('Oru')];
  box('Oru').querySelector('.play').click(); said.file = take();
  answers.finding.new.unshift(search('ab cd', [], { state: 'waiting', wait: 20 })); type('new', 'ab cd'); $('ask').requestSubmit(); await wait(); said.next = [take(), lines()[0], shelved.map(x => x.name)];
  answers.look = 'short'; type('new', 'a'); $('ask').requestSubmit(); await wait(); said.short = text('said');
  said.messages = [{ state: 'looking' }, { state: 'done' }, { state: 'done', worse: 2, kinds: ['MP3 192', 'OGG'] }, { state: 'waiting' }].map(s => message(search('x', [], s)));
  const got = more => message(search('x', [v('One', 'FLAC', 900)], more)); said.counts = [got({ state: 'looking' }), got({ state: 'looking', files: 1, people: 1 }), got(), got({ worse: 2, kinds: ['OGG'], more: 3 }), got({ state: 'stopped' })];
  finding.state = 'connecting'; said.counts.push(message(search('x', [], { state: 'waiting', wait: 9 })));
  const at_ = (days, h, m) => { const d = new Date(); d.setDate(d.getDate() - days); return d.setHours(h, m, 5, 0) / 1000; };
  said.earlier = [got({ when: at_(0, 9, 5) }), got({ when: at_(1, 23, 45), worse: 1, kinds: ['OGG'] }), message(search('x', [], { when: at_(0, 9, 5), worse: 2, kinds: ['OGG'] }))];
  const had_ = answers.finding; answers.finding = { state: 'done', text: '', new: [search('oru', [v('One', 'FLAC', 900)])] }; answers.look = ''; await follow(); take(); const tools = () => [...$('versions').firstChild.firstChild.children].slice(1).map(shown), more_ = $('versions').querySelector('.lead .pill:last-child');
  said.again = [tools()]; more_.focus(); answers.finding = { state: 'working', text: '', new: [search('oru', [v('One', 'FLAC', 900)], { state: 'looking' })] }; more_.click(); await wait(); said.again.push(take(), tools(), document.activeElement.textContent); answers.finding = had_;
  said.owned = [owned('good e'), owned('nothing'), owned('b fake')];
  answers.finding = { state: 'working', text: '', new: [search('good e', [], { state: 'looking' })] }; await follow(); said.early = [...$('versions').firstChild.querySelectorAll('p')].map(p => p.textContent);
  answers.finding = { state: 'pausing', text: 'Soulseek sent us away. It goes on in 10 minutes', new: [] }; await follow(); said.pause = text('banner');
'''
# in the library: Kolm in Friday, Vesna only in Saturday, a fake one, and one that was added from a file
mine = [track('01 Kolm.wav', search='Kolm - Ninth Floor', claims='WAV lossless', kbps=1411, lists='1'), track('Vesna K - Lanterns (Extended Mix).mp3', lists='2'), track('Ferro - Engines.mp3', 'FAKE', level=128, lists='1')]
LONG = 'Friday night at the harbour with everybody from the old crew'
lists = playlists(mine, ('0', 'Gigs', 0, '12'), ('1', 'Friday', 1, ''), ('2', 'Saturday', 1, ''), ('3', LONG, 0, ''))
ROWS = HELP + r'''
  const all_ = [v('Kolm - Ninth Floor (Original Mix)', 'MP3 320', 320), { ...v('Kolm - Ninth Floor', 'MP3 320', 320), seconds: 204 }, v('Lanterns - Vesna K', 'WAV', 1411), v('Ferro - Engines', 'WAV', 1411),
    v('Loaded', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\loaded.mp3'), v('Failed', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\failed.mp3', to('1', 'failed', 'The disk is full')),
    v('Gone', 'MP3 320', 320, 'found', 'MP3 320'), v('Fakes', 'MP3 320', 320, 'only fakes'), v('Waits', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\waits.mp3', to('1', 'rekordbox', OPEN))];
  const ends = () => all_.map(x => [...box(x.name).lastChild.children].map(c => c.textContent).join('/'));
  list('Friday').click(); $('toNew').click(); await finds(all_); said.friday = ends();
  said.titles = ['Kolm - Ninth Floor (Original Mix)', 'Lanterns - Vesna K', 'Loaded', 'Failed', 'Waits'].map(under);
  const cells = name => { const c = box(name).children; return [c[1].firstChild?.className || '', c[4].firstChild.className.trim(), c[5].textContent, c[6].textContent, !!c[0].firstChild]; };
  said.own = [cells('Kolm - Ninth Floor (Original Mix)'), cells('Ferro - Engines')];
  const on = async (name, k) => { focusOn(versions.get('new: ' + name)); key(k); await wait(); return take(); };
  said.enter = [await on('Kolm - Ninth Floor (Original Mix)', 'Enter'), await on('Lanterns - Vesna K', 'Enter'), await on('Loaded', 'Enter'), await on('Waits', 'Enter'), await on('Ferro - Engines', 'Enter'), await on('Fakes', 'Enter')];
  said.space = [await on('Kolm - Ninth Floor (Original Mix)', ' '), await on('Loaded', ' '), await on('Ferro - Engines', ' ')];
  const kolm = box('Kolm - Ninth Floor (Original Mix)'); kolm.focus(); said.word = getComputedStyle(kolm.querySelector('.word')).visibility; const add_ = box('Loaded'); add_.focus(); said.swaps = getComputedStyle(add_.querySelector('.word')).visibility;
  said.lossless_ = cells('Lanterns - Vesna K'); said.both = [sees(box('Lanterns - Vesna K').querySelector('.picks')), [...box('Lanterns - Vesna K').querySelectorAll('.picks button')].map(b => b.title), $('shelfHead').lastChild.textContent];
  press('AIFF', box('Lanterns - Vesna K')); await wait(); said.lossless = [take()]; press('Your MP3', box('Lanterns - Vesna K')); await wait(); said.lossless.push(take());
  const vesna = more => finds(all_.map(x => x.name === 'Lanterns - Vesna K' ? { ...x, ...more } : x)), like_ = () => [box('Lanterns - Vesna K').children[5].textContent, ends()[2]];
  versions.get('new: Lanterns - Vesna K').mine = false; await vesna({ state: 'downloading', text: 'Downloading 5%', into: 'aiff', adds: to('1') }); said.lossless.push(like_()); await vesna({ state: 'only fakes', text: 'Only fakes, 3 of them' }); said.lossless.push([...like_(), under('Lanterns - Vesna K')]);
  await vesna({ state: 'found', text: 'AIFF', into: 'aiff', new: 'D:\\DJ\\v.aiff' }); said.lossless.push(like_()); press('AIFF', box('Lanterns - Vesna K')); await wait(); said.lossless.push(take());
  await vesna({ whole: 0, kind: 'MP3 320', kbps: 320 }); said.lossless.push(like_()); await finds(all_);
  $('done').click(); list('Saturday').click(); $('toNew').click(); said.saturday = ends(); press('Add', kolm); await wait(); said.second = take();
  $('done').click(); list('All tracks').click(); $('toNew').click(); said.everywhere = ends().slice(0, 5); press('Add', box('Loaded')); await wait(); said.alone = take();
  $('done').click(); list('Gigs').click(); $('toNew').click(); said.folder = ends().slice(0, 5); comes('D:\\DJ\\loaded.mp3', []); await follow(); press('Undo', box('Loaded')); await wait(); said.back = [ends()[4], take()];
  $('done').click(); list('Friday night').click(); 
'''.replace("list('Friday night').click(); ", f"list('{LONG}').click();") + r'''
  $('toNew').click(); comes('D:\\DJ\\loaded.mp3', ['3']); await follow();
  const long = box('Loaded').querySelector('.word span'), cell = box('Loaded').lastChild.getBoundingClientRect(); said.long = [long.textContent === `In ${addPlace.name}`, long.scrollWidth > long.clientWidth, long.getBoundingClientRect().left >= cell.left - 1, under('Loaded') === `In ${addPlace.full}`];
  said.wide = $('shelf').scrollWidth <= $('shelf').clientWidth;
'''
WAY = HELP + r'''
  list('Friday').click(); $('toNew').click();
  const one = (...more) => v('One', 'MP3 320', 320, ...more), two = (...more) => v('Two', 'MP3 320', 320, ...more), file = 'D:\\DJ\\one.mp3';
  await finds([one('downloading', 'Downloading 50%', '', to('1')), two('downloading', '', '', to('2'))]); await finds([one('downloading', 'Downloading 50%', '', to('1')), two('found', 'MP3 320', 'D:\\DJ\\two.mp3', to('2', 'rekordbox', OPEN))], 'rekordbox', OPEN);
  said.tabs = box('Two').querySelector('.play').tabIndex; said.both = [fakes('Friday'), fakes('Saturday'), fakes('All tracks'), end('Two')]; said.bar = [$('banner').children[0].textContent, $('banner').classList.contains('warn'), looking()];
  $('done').click(); said.outside = text('banner'); press('Stop', $('banner')); await wait(); said.quit = take(); $('toNew').click(); said.inside = shown($('banner').children[1]);
  $('done').click(); list('Saturday').click(); said.away = [fakes('Friday'), text('banner')]; list('Friday').click(); const order = names();
  run = { state: 'done', playlist: '1', goal: { sound: '320+', into: 'here' }, tracks: [] }; answers.getting_ready = run; past = false; gigButton(); said.gig = text('toGig');
  comes(file, ['1']); await finds([one('found', 'MP3 320', file), two('found', 'MP3 320', 'D:\\DJ\\two.mp3', to('2', 'rekordbox', OPEN))], 'rekordbox', OPEN);
  said.first = [text('said'), names() === order + 'o', fakes('Friday'), text('toGig'), tally, kinds(), last('one')];
  comes('D:\\DJ\\two.mp3', ['2']); await finds([one('found', 'MP3 320', file), two('found', 'MP3 320', 'D:\\DJ\\two.mp3')], 'done');
  said.last = [text('said'), text('banner'), fakes('Saturday')];
  $('toNew').click(); said.in = [box('One').lastChild.firstChild.textContent, box('One').lastChild.lastChild.textContent, end('Two')];
  said.many = [text('about')]; const gone = { ...answers.changed[0].rows[0], away: true, lists: [], undo: [], became: '' }; answers.undo = 'Close rekordbox first'; press('Undo', box('One')); said.doing = end('One'); await wait(); said.refused = [take(), text('said'), box('One').lastChild.firstChild.textContent];
  answers.undo = [gone]; answers.finding.new[0].versions[0].new = 'D:\\Back\\one.mp3'; press('Undo', box('One')); await wait(); said.place = under('One'); said.undone = [text('said'), end('One'), !!row('one'), fakes('Friday')]; take(); said.many.push(text('about'));
  answers.finding.new[0].versions[0].new = file; comes(file, ['1']); await follow(); said.many.push(text('about')); $('done').click(); said.again = [names() === order + 'o', text('said')];
  row('one').box.click(); await wait(); said.right = ['Undo, take it out again', 'Analyze Track'].map(t => text('draw').includes(t)); press('Undo, take it out again', $('draw')); await wait(); said.out = [take(), text('said'), names() === order, document.activeElement === rows.at(-1).box];
  comes(file, []); list('All tracks').click(); await follow(); press('Undo', row('one').box); await wait(); said.alone = [take(), text('said')];
  const had = { known: true }; comes(all[1].path, ['1'], had); await follow(); said.had = [text('said')]; comes(all[1].path, ['1'], had); comes(file, ['1']); await follow(); said.had.push(text('said')); go(whole); row(all[1].name).box.click(); await wait(); said.had.push(text('draw').includes('Analyze Track'));
'''
BESIDE = HELP + r'''
  const works = (state, text) => { answers.getting_ready = { state, text, playlist: '1', login: false, goal: { sound: 'upgrade' }, tracks: [{ path: all[2].path, do: 'find', state: 'checking', text: '', ask: '', new: '' }] }; };
  const one = (...more) => finds([v('One', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\one.mp3', ...more)], more.length ? 'rekordbox' : 'done', more.length ? OPEN : '');
  list('Friday').click(); works('working', ''); await one(to('2', 'rekordbox', OPEN));
  said.waits = [text('banner'), fakes('Friday'), fakes('Saturday')]; press('Stop', $('banner')); await wait(); said.quit = take();
  works('rekordbox', 'Close rekordbox for the upgrade'); await follow(); said.upgrade = text('banner'); press('Stop', $('banner')); await wait(); said.stop = take();
  answers.finding.state = 'problem'; answers.finding.text = 'The disk is full'; works('working', ''); await follow(); said.problem = text('banner'); press('Close', $('banner')); said.closed = [text('banner'), take()];
  const r = all[2], { box: _, job, homes: h, ...x } = r; answers.changed.push({ old: r.path, rows: [{ ...x, away: true, lists: [] }, { ...x, path: 'D:\\DJ\\f.wav', name: 'f.wav', state: 'good', became: 'Replaced', undo: [['1']], was: { name: r.name, state: 'fake' } }] });
  comes('D:\\DJ\\one.mp3', ['2']); answers.getting_ready = { state: 'done', goal: { sound: 'upgrade' }, tracks: [] }; await one(); said.over = text('said');
'''
LOGIN = HELP + r'''
  list('Friday').click(); $('toNew').click(); await finds([v('Oru', 'MP3 320', 320), v('Loaded', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\loaded.mp3')], 'done');
  answers.add = 'login'; press('MP3 320', box('Oru')); await wait(); said.asked = [$('login').open, take()];
  $('user').value = 'me'; $('password').value = 'secret'; answers.add = ''; $('enter').click(); await wait(); said.goes_on = [$('login').open, take()];
  refused = 'Wrong name or password'; press('MP3 320', box('Oru')); await wait(); said.refused = [$('login').open, take()]; $('cancel').click();
  press('Add', box('Loaded')); await wait(); said.there = [$('login').open, take()];
'''
# tracks that are in the library already and that people have better: only in Friday, in both, a fake, one that sounds like a 320, one below that, and one that a gig made small
worse = [track('Kolm - Ninth Floor.mp3', lists='1'), track('Ferro - Engines.mp3', 'FAKE', level=128, lists='1'), track('Paper Moths - Elevator.wav', 'FAKE', claims='WAV lossless', kbps=1411, lists='1'),
         track('Hale - Wind.mp3', claims='MP3 192', level=192, kbps=192, lists='1'), track('Selma - Undertow.mp3', lists='1', became='Converted', was=dict(name='Selma - Undertow.wav', state='good', path='x'), undo=[['1']]),
         track('Oru - Static.mp3', lists='1'), track('Oru - Static.wav', claims='WAV lossless', kbps=1411, lists='2')]
SWAP = HELP + r'''
  list('Friday').click(); $('toNew').click();
  const names_ = ['Kolm - Ninth Floor', 'Ferro - Engines', 'Paper Moths - Elevator', 'Hale - Wind', 'Selma - Undertow', 'Oru - Static'], lossless_ = names_.map(n => v(n, 'FLAC', 900)), kolm = (more, app) => finds(lossless_.map((x, i) => i ? x : { ...x, ...more }), app);
  const ends_ = () => names_.map(n => [...box(n).lastChild.children].map(c => c.textContent).join('/')), looks_ = () => { const c = box('Kolm - Ninth Floor').children; return [c[1].firstChild?.className || '', c[4].firstChild.className.trim(), c[5].textContent, ends_()[0]]; };
  const jobs = (state, ask = '', text = '', app = 'working') => { answers.getting_ready = { state: app, text: '', playlist: '1', login: false, goal: { sound: 'upgrade' }, tracks: [{ path: all[0].path, place: '1', do: 'find', state, text, ask, new: 'D:\\DJ\\k.aiff' }] }; return follow(); };
  await finds(lossless_, 'done'); said.words = ends_(); said.looks = looks_(); said.title = box('Kolm - Ninth Floor').querySelector('.picks button').title; said.fake = [...box('Ferro - Engines').querySelectorAll('.picks button')].map(b => b.title);
  focusOn(versions.get('new: Kolm - Ninth Floor')); key('Enter'); await wait(); said.enter = take(); press('AIFF', box('Kolm - Ninth Floor')); await wait(); press('MP3 320', box('Ferro - Engines')); await wait(); said.sends = take();
  refused = 'Wrong name or password'; press('AIFF', box('Kolm - Ninth Floor')); await wait(); said.login = [$('login').open]; $('cancel').click();
  await kolm({ state: 'found', text: 'AIFF lossless', into: 'aiff', new: 'D:\\DJ\\k.aiff' }, 'done'); press('AIFF', box('Kolm - Ninth Floor')); await wait(); said.login.push($('login').open, take()); refused = '';
  await kolm({ state: 'downloading', text: 'Downloading 45%', into: 'aiff', adds: to('1') }); said.way = [looks_()];
  await kolm({ state: 'found', text: 'AIFF lossless', into: 'aiff', new: 'D:\\DJ\\k.aiff', adds: to('1', 'waiting', 'Waits until Peak is ready for the gig') }); said.way.push(looks_()); said.waits = under('Kolm - Ninth Floor');
  await kolm({ state: 'found', text: 'AIFF lossless', into: 'aiff', new: 'D:\\DJ\\k.aiff' }, 'done'); await jobs('checking'); said.way.push(looks_());
  await jobs('ask', 'new', 'May be another version', 'almost'); said.ears = [text('said')]; $('done').click(); await jobs('checking'); await jobs('ask', 'new', 'May be another version', 'almost'); said.ears.push(text('said')); $('toNew').click(); said.asks = [looks_(), under('Kolm - Ninth Floor')]; take(); focusOn(versions.get('new: Kolm - Ninth Floor')); key(' '); press('Use new', box('Kolm - Ninth Floor')); await wait(); await jobs('ask', 'new', '', 'almost'); press('Keep old', box('Kolm - Ninth Floor')); await wait(); said.answers = take();
  await jobs('ready', '', 'You kept the old one', 'done'); said.kept = looks_(); await jobs('ready', '', 'Another program uses it', 'done'); said.failed = [ends_()[0], under('Kolm - Ninth Floor')];
  answers.getting_ready = { state: 'idle' }; run = answers.getting_ready; say('');
  const old = all[0], { box: _, job: j_, homes: h_, kept: k_, ...plain_ } = old, aiff = { ...plain_, path: 'D:\\Music\\k.aiff', name: 'k.aiff', claims: 'AIFF lossless', bars: '3', became: 'Replaced', undo: [['1']], was: { name: old.name, state: 'good' } };
  answers.changed.push({ old: '', new: false, rows: [{ ...plain_, became: 'Added', undo: [['1']] }] }, { old: old.path, rows: [{ ...plain_, away: true, lists: [] }, aiff] });
  await kolm({ state: 'found', text: 'AIFF lossless', into: 'aiff', new: aiff.path }, 'done'); said.replaced = [looks_(), text('said'), tally];
  const row_ = versions.get('new: Kolm - Ninth Floor').own; row_.doubt = 'May be another version'; tell(versions.get('new: Kolm - Ninth Floor')); said.doubt = [ends_()[0], under('Kolm - Ninth Floor')]; const it_ = versions.get('new: Kolm - Ninth Floor'), new_ = it_.new; row_.bars = '2'; row_.name = 'k.mp3'; it_.new = it_.state = ''; tell(it_); said.small = [ends_()[0]]; row_.doubt = ''; tell(it_); said.small.push(ends_()[0]); row_.doubt = 'May be another version'; row_.bars = '3'; row_.name = 'k.aiff'; it_.new = new_; it_.state = 'found'; tell(it_); $('done').click(); paint(row_); said.doubt.push(row_.box.lastChild.title); row_.box.click(); await wait(); said.doubt.push(text('draw').includes('Listen to it, and press Undo')); shut(); $('toNew').click(); row_.doubt = '';
  answers.undo = [{ ...aiff, lists: [], undo: [], became: '' }, { ...plain_, became: 'Added', undo: [['1']] }]; press('Undo', box('Kolm - Ninth Floor')); await wait(); said.back = [looks_(), take()]; press('Undo', box('Kolm - Ninth Floor')); await wait(); said.out = take();
  await finds([v('Paper Moths - Elevator', 'MP3 320', 320), { ...v('Ferro - Engines', 'MP3 320', 320, 'only fakes', '2 not good enough', 'D:\\DJ\\f.aiff'), into: 'aiff' }, { ...v('Loaded', 'FLAC', 900, 'only fakes', '2 not good enough', 'D:\\DJ\\l.aiff'), into: 'aiff' }], 'done'); said.nothing = ['Paper Moths - Elevator', 'Ferro - Engines', 'Loaded'].map(n => [...box(n).lastChild.children].map(c => c.textContent).join('/')); said.first = box('Loaded').children[5].textContent;
  $('done').click(); list('Saturday').click(); $('toNew').click(); said.saturday = [...box('Paper Moths - Elevator').lastChild.children].map(c => c.textContent).join('/');
  take(); focusOn(versions.get('new: Paper Moths - Elevator')); key('Enter'); await wait(); said.mine = take();
'''
# a search from Enter until it's over, and what can be done with its versions meanwhile
SEARCH = HELP + r'''
  list('Friday').click(); $('toNew').click(); const lead = () => $('versions').firstChild, wheel = () => lead().querySelector('.spin'), line = () => [shown(wheel()), lead().lastChild.textContent];
  let let_go; const api_ = pywebview.api; window.pywebview = { api: new Proxy({}, { get: (_, name) => name === 'look' ? () => new Promise(done => let_go = done) : api_[name] }) };
  type('new', 'oru'); $('ask').requestSubmit(); const first = wheel(), box_ = lead(); said.enter = line();
  const flac = (name, more) => ({ ...v(name, 'FLAC', 900), ...more }), list_ = [...Array(20)].map((_, i) => flac('Track ' + i)), says = (state, more, app = 'working') => { answers.finding = { state: app, text: '', new: [search('oru', list_, { state, ...more })] }; return follow(); };
  answers.finding = { state: 'connecting', text: '', new: [search('oru', [], { state: 'waiting', wait: 9 })] }; let_go(''); await wait(); said.login = line();
  await says('looking'); said.looking = line();
  const shelf = $('shelf'), at_ = () => box('Track 5').getBoundingClientRect().top, two = box('Track 5').querySelectorAll('.picks button');
  focusOn(versions.get('new: Track 5')); two[1].focus(); shelf.scrollTop = 80; const was = at_(), scrolled = shelf.scrollTop, stop = lead().querySelector('button');
  list_.push(flac('Late', { seconds: 100 })); Object.assign(list_[5], { name: 'Track 5b (Dub)', seconds: 245, people: 12, whole: 1, small: 0 }); await says('looking', { files: 30, people: 12 });
  const five = versions.get('new: Track 5').box; said.late = [shelved.at(-1).name, shelf.scrollTop === scrolled && scrolled > 0, five.getBoundingClientRect().top === was, document.activeElement === two[1], lead().querySelector('button') === stop && shown(stop)];
  said.renamed = [five.children[2].textContent, five.children[2].title, five.children[3].textContent, versions.get('new: Track 5').key, five.children[7].title, box('Late').children[7].title];
  said.heading = [text('shelfHead').split('Bit rate')[1]]; two[0].click(); await wait(); two[1].click(); await wait(); said.sends = take(); said.titles = [...two].map(b => b.title);
  said.same = wheel() === first && lead() === box_; const high = lead().offsetHeight; comes('D:\\DJ\\oru.mp3', ['1'], { search: 'Oru' }); await says('done', {}, 'done'); said.jumps = [lead().offsetHeight - high, owned('oru')]; said.over = [...line(), wheel() === first]; said.heading.push(text('shelfHead').split('Bit rate')[1]);
  const inside = e => { const cell = e.closest('.last').getBoundingClientRect(), b = [...e.children].map(x => x.getBoundingClientRect()); return b.length === 2 && b[0].left >= cell.left && b[1].right <= cell.right && b[0].right <= b[1].left && b[0].top === b[1].top; };
  said.fits = [inside(box('Late').querySelector('.picks')), box('Late').children[2].clientWidth >= 180, shelf.scrollWidth <= shelf.clientWidth, sees(box('Late').querySelector('.picks'))];
  const like = (more) => { list_.length = 1; Object.assign(list_[0], more); return says('done'); }, cells = () => { const c = box('Track 0').children; return [c[4].firstChild.className.trim(), c[5].textContent, c[6].textContent, c[8].textContent]; };
  await like({ state: 'downloading', text: 'Downloading 5%', into: 'mp3', adds: to('1') }); said.kinds = [cells()]; await like({ state: 'converting', into: '' }); said.kinds.push(cells());
  await like({ state: 'found', text: 'AIFF lossless', into: 'aiff', new: 'D:\\DJ\\0.aiff', adds: null }); said.kinds.push(cells()); await like({ text: 'MP3 320', into: 'mp3', new: 'D:\\DJ\\0.mp3' }); said.kinds.push(cells()); said.heading.push(text('shelfHead').split('Bit rate')[1]);
  press('AIFF', box('Track 0')); await wait(); press('Add', box('Track 0')); await wait(); said.other = take(); await like({ state: 'downloading', text: '', into: 'aiff', new: '' }); said.kinds.push(cells());
  await like({ state: 'only fakes', text: '', into: '', new: '' }); const picks_ = box('Track 0').querySelector('.picks'); said.failed = [cells()[3], sees(picks_)]; box('Track 0').focus(); said.failed.push(sees(picks_));
  answers.finding.new = [search('oru', [v('Small', 'MP3 320', 320)])]; await follow(); said.heading.push(text('shelfHead').split('Bit rate')[1]);
  $('done').click(); list('All tracks').click(); $('toNew').click(); said.everywhere = box('Small').querySelector('.picks button').title;
'''


class NewTracks(Page):
    pages = dict(new=(NEW, dict(status=checked(some, few))), way=(WAY, dict(status=checked(mine, lists))), swap=(SWAP, dict(status=checked(worse, playlists(worse, ('1', 'Friday', 0, ''), ('2', 'Saturday', 0, ''))))), beside=(BESIDE, dict(status=checked(mine, lists))), login=(LOGIN, dict(status=checked(mine, lists))),
                 **{f'rows{size[0]}': (ROWS, dict(status=checked(mine, lists), size=size)) for size in SIZES},
                 **{f'search{size[0]}': (SEARCH, dict(status=checked(mine, lists), size=size)) for size in SIZES})

    def rows(self, **steps):
        for size in SIZES:
            self.says(f'rows{size[0]}', **steps)

    def search(self, **steps):
        for size in SIZES:
            self.says(f'search{size[0]}', **steps)

    def test_the_wheel_turns_from_enter_until_it_is_over(self):
        self.search(enter=[True, 'Starts in a moment'], login=[True, 'Logging in to Soulseek'], looking=[True, '9 files from 7 people so far, in 20 versions'], over=[False, '9 files from 7 people, in 21 versions', True])

    def test_the_wheel_does_not_start_again(self):
        self.search(same=True)

    def test_the_end_of_a_search_moves_nothing(self):
        """Also when the first track is in the library by now."""
        self.search(jumps=[0, 'You already have oru (Friday)'])

    def test_late_versions_move_nothing(self):
        """The new one is at the end, and the scrolling, the row, the focus and the buttons stay."""
        self.search(late=['Late', True, True, True, True])

    def test_a_name_that_changes_while_it_searches(self):
        self.search(renamed=['Track 5b (Dub)', 'Track 5b (Dub)', '4:05', '5b dub track', '1 person has it lossless', '6 people have it lossless, 4 as MP3'])

    def test_aiff_or_mp3(self):
        self.search(sends=[['add', 'new: Track 5', '1', '', False], ['add', 'new: Track 5', '1', '', True]], titles=['Get it as AIFF and put it into Friday', 'Get it as MP3 320 and put it into Friday'],
                    everywhere='Get it as MP3 320 and put it into your rekordbox library')

    def test_both_buttons_fit(self):
        self.search(fits=[True, True, True, 1])

    def test_the_heading_above_the_buttons(self):
        """Add as, also while it searches, and nothing when no row has both."""
        self.search(heading=['Add as', 'Add as', '', ''])

    def test_what_a_row_shows_on_the_way_to_a_file(self):
        self.search(kinds=[['bars b2 raw', 'MP3', '320', '5%Stop'], ['bars b3 raw', 'FLAC', '', 'ConvertingStop'], ['bars b3', 'AIFF', '', 'DownloadedAddMP3 320'], ['bars b2', 'MP3', '320', 'DownloadedAddAIFF'], ['bars b3 raw', 'AIFF', '', 'WaitingStop']])

    def test_the_other_format_after_a_download(self):
        self.search(other=[['add', 'new: Track 0', '1', '', False], ['add', 'new: Track 0', '1', '', None]])

    def test_what_you_have_is_there_from_the_start(self):
        self.says('new', early=['You already have E good (Friday)', 'Searching'])

    def test_both_buttons_again_after_a_failure(self):
        self.search(failed=['Only fakesAIFFMP3 320', 0, 1])

    def test_from_the_track_search(self):
        self.says('new', sent=[[['look', 'oru copper', False]], 'Friday', 'oru copper', False, 'Done'])

    def test_versions(self):
        self.says('new', versions=['oru copper9 files from 7 people, in 2 versions. 1 more version is only there as MP3 192.', '||Oru (Dub)|3:20||WAV||9|AIFFMP3 320', '||Oru|3:20||MP3|320|9|MP3 320'],
                  grey=[0, 'bars b3 raw', 0])

    def test_add(self):
        self.says('new', add=[['add', 'new: Oru', '1', '', True]], progress=['45%', '1 left', False], found=['Downloaded', 'st good', 'bars b2', r'D:\DJ\oru.mp3'], file=[['play', r'D:\DJ\oru.mp3']])

    def test_stop_in_a_row(self):
        self.says('new', hidden=['Stop', 0], keyboard=[0, True], later=[True, '60%', 'Downloading 60%'], stop=[['stop_finding', ['new: Oru']]], stopped=['MP3 320', True, False])

    def test_stop_next_to_the_wheel_ends_only_that_search(self):
        self.says('new', one=[[['stop_finding', None, 'waits']], [True, False, False, True]])

    def test_stop_all_above_the_versions(self):
        """Only the downloads, and only when there are several."""
        self.says('new', all=[['stop_finding', ['new: Oru (Dub)', 'new: Oru']]])

    def test_going_away_and_back(self):
        self.says('new', back=[True, 'BCDEFG', ''], stay=3)

    def test_the_next_search_goes_on_top(self):
        self.says('new', next=[[['look', 'ab cd', False]], 'ab cdStarts in 20 seconds. Soulseek blocks people who search too quickly.', ['Oru']], short='Type at least 3 letters or digits.')

    def test_what_a_search_says(self):
        self.says('new', messages=['Searching', 'Nobody has it right now. Check the spelling, or try fewer words.', 'People only have it as MP3 192 and OGG.',
                                   'Starts in a moment'],
                  counts=['9 files from 7 people so far, all the same version', '1 file from 1 person so far', '9 files from 7 people, all the same version', '9 files from 7 people, in 4 versions. 2 more versions are only there as OGG. These are the first 1 versions. Type more words to find others.',
                          'Stopped. Search again to go on.', 'Logging in to Soulseek'],
                  owned=['You already have E good (Friday)', '', 'You already have B fake (a fake, Friday)'], pause='Soulseek sent us away. It goes on in 10 minutesStop')

    def test_answers_from_earlier_say_so(self):
        """Otherwise it looks as if Enter did nothing."""
        self.says('new', earlier=['9 files from 7 people, all the same version. Searched at 09:05.', '9 files from 7 people, all the same version. Searched yesterday at 23:45. 1 more version is only there as OGG.', 'People only have it as OGG. Searched at 09:05.'])

    def test_search_again(self):
        self.says('new', again=[[False, False, True], [['look', 'oru', True]], [True, True, False], 'Stop'])

    def test_the_words_in_a_row(self):
        self.rows(friday=['In Friday', 'MP3 320', 'AIFFYour MP3', 'AIFFMP3 320', 'Downloaded/Add', 'Not added/Add', 'File is gone/MP3 320', 'Only fakes/MP3 320', 'Waiting/Stop'],
                  titles=['In Gigs / Friday', '', r'D:\DJ\loaded.mp3', 'The disk is full', OPEN])

    def test_you_have_the_mp3_and_people_have_it_lossless(self):
        name, file = 'new: Lanterns - Vesna K', r'D:\Music\Vesna K - Lanterns (Extended Mix).mp3'
        self.rows(both=[1, ['Get it as AIFF. It takes the place of your MP3 in every playlist, and goes into Friday', 'The one you have. Put it into Friday, without a download'], 'Add as'],
                  lossless=[[['add', name, '1', file, False]], [['add', name, '1', file, None]], ['AIFF', '5%/Stop'], ['WAV', 'Only fakes/AIFFYour MP3', 'Only fakes, 3 of them'],
                            ['AIFF', 'AIFFYour MP3'], [['add', name, '1', file, False]], ['MP3', 'You have it/Add']])

    def test_the_buttons_for_a_track_that_is_there_already(self):
        """Not when a gig made it small, or when a lossless one is in the library too."""
        self.says('swap', words=['In Friday/AIFF', 'AIFFMP3 320', 'AIFF', 'AIFFMP3 320', 'In Friday/Undo', 'In Friday'], looks=['st good', 'bars b2', 'MP3', 'In Friday/AIFF'],
                  title='Get it as AIFF. It takes the place of your MP3 in every playlist', fake=[f'Get it as {x}. It takes the place of your fake in every playlist' for x in ('AIFF', 'MP3 320')])

    def test_a_better_one_takes_the_place_of_the_old_one(self):
        """Enter does nothing for a good track that is in the playlist."""
        self.says('swap', enter=[], sends=[['add', 'new: Kolm - Ninth Floor', '1', r'D:\Music\Kolm - Ninth Floor.mp3', False], ['add', 'new: Ferro - Engines', '1', r'D:\Music\Ferro - Engines.mp3', True]])

    def test_a_downloaded_one_needs_no_login(self):
        self.says('swap', login=[True, False, [['add', 'new: Kolm - Ninth Floor', '1', r'D:\Music\Kolm - Ninth Floor.mp3', False]]])

    def test_the_row_until_it_is_replaced(self):
        self.says('swap', way=[['', 'bars b3 raw', 'AIFF', '45%/Stop'], ['st good', 'bars b3', 'AIFF', 'Waiting/Stop'], ['st good', 'bars b3', 'AIFF', 'Checking']], waits='Waits until Peak is ready for the gig',
                  replaced=[['st good', 'bars b3', 'AIFF', 'In Friday/Undo'], '1 track upgraded. In rekordbox, select it and choose Analyze Track.', 0])

    def test_the_question_is_in_the_row_too(self):
        path = r'D:\Music\Kolm - Ninth Floor.mp3'
        self.says('swap', asks=[['st good', 'bars b3', 'AIFF', 'Use newKeep old'], 'May be another version'], answers=[['play', r'D:\DJ\k.aiff'], ['answer', path, 'use', False], ['answer', path, 'keep', False]],
                  kept=['st good', 'bars b2', 'MP3', 'In Friday/AIFF'], failed=['Not added/AIFF', 'Another program uses it'])

    def test_it_only_says_where_the_question_is_when_you_do_not_see_it(self):
        self.says('swap', ears=['1 needs your ears.', '1 needs your ears: look in Activity.'])

    def test_it_may_be_another_version(self):
        """The owner chose it, so it's in, and says so next to Undo, also while the mouse is on the row."""
        listen = "May be another version. Listen to it, and press Undo if it's the wrong one"
        self.says('swap', doubt=['May be another versionUndo', f'In Friday. {listen}', listen, True])

    def test_it_also_says_so_for_an_mp3_320_that_people_have_lossless(self):
        self.says('swap', small=['May be another versionUndo', 'In Friday/UndoAIFF'])

    def test_undo_twice(self):
        """The first one brings the old track back, and the second one takes it out. The AIFF that stays in the collection isn't in the way."""
        self.says('swap', back=[['st good', 'bars b2', 'MP3', 'In Friday/UndoAIFF'], [['undo', r'D:\Music\k.aiff', ['1']]]], out=[['undo', r'D:\Music\Kolm - Ninth Floor.mp3', ['1']]])

    def test_nobody_has_a_better_one(self):
        self.says('swap', nothing=['In Friday', 'Only fakes/AIFFMP3 320', 'Only fakes/AddMP3 320'], saturday='You have it/Add', mine=[['add', 'new: Paper Moths - Elevator', '2', r'D:\Music\Paper Moths - Elevator.wav', None]])

    def test_the_first_file_is_still_there_when_the_other_format_does_not_work_out(self):
        self.says('swap', first='AIFF')

    def test_its_row_shows_what_people_have(self):
        """With the bars and the format of your MP3, the AIFF next to it would look like a fake."""
        self.rows(lossless_=['', 'bars b3 raw', 'WAV', '', True])

    def test_a_word_only_leaves_for_a_button(self):
        self.rows(word='visible', swaps='hidden')

    def test_the_words_are_about_the_playlist_of_now(self):
        self.rows(saturday=['You have it/Add', 'MP3 320', 'In Saturday/AIFF', 'AIFFMP3 320', 'Downloaded/Add', 'Downloaded/Add', 'File is gone/MP3 320', 'Only fakes/MP3 320', 'Waiting/Stop'],
                  second=[['add', 'new: Kolm - Ninth Floor (Original Mix)', '2', r'D:\Music\01 Kolm.wav', None]])

    def test_only_the_collection(self):
        words = ['In rekordbox', 'MP3 320', 'In rekordbox/AIFF', 'AIFFMP3 320', 'Downloaded/Add']
        self.rows(everywhere=words, folder=words, back=['In rekordbox/Undo', [['undo', r'D:\DJ\loaded.mp3', None]]], alone=[['add', 'new: Loaded', None, '', None]])

    def test_a_row_shows_the_track_that_is_there(self):
        self.rows(own=[['st good', 'bars b3', 'WAV', '1411', True], ['', 'bars b3 raw', 'WAV', '', True]])

    def test_keys(self):
        self.rows(enter=[[], [['add', 'new: Lanterns - Vesna K', '1', r'D:\Music\Vesna K - Lanterns (Extended Mix).mp3', None]], [['add', 'new: Loaded', '1', '', None]], [], [['add', 'new: Ferro - Engines', '1', r'D:\Music\Ferro - Engines.mp3', False]], [['add', 'new: Fakes', '1', '', True]]],
                  space=[[['play', r'D:\Music\01 Kolm.wav']], [['play', r'D:\DJ\loaded.mp3']], [['play', r'D:\Music\Ferro - Engines.mp3']]])

    def test_a_long_name_is_cut_off(self):
        self.rows(long=[True, True, True, True], wide=True)

    def test_the_playlists_only_count_fakes(self):
        self.says('way', tabs=-1, both=['1', '', '1', 'WaitingStop'], away=['1', OPEN + 'Stop'])

    def test_rekordbox_is_open(self):
        self.says('way', bar=[OPEN, True, True], outside=OPEN + 'Stop', inside=False, quit=[['stop_finding', None]])

    def test_it_goes_to_the_end_of_the_playlist(self):
        self.says('way', gig='Gig-ready', first=['', True, '1', 'Get gig-ready', 0, chips('All 3', 'Fake 1', '320 1', 'Lossless 1'), 'Undo'], again=[True, '1 track added. In rekordbox, select it and choose Analyze Track.'])

    def test_when_the_last_one_is_in(self):
        self.says('way', last=['2 tracks added. In rekordbox, select them and choose Analyze Track.', '', ''], **{'in': ['In Friday', 'Undo', 'You have itAdd']})

    def test_one_that_rekordbox_had_already_needs_nothing(self):
        self.says('way', had=['1 track added.', '2 tracks added. In rekordbox, select the new one and choose Analyze Track.', False])

    def test_how_many_are_in_the_playlist(self):
        """Also while the versions are there."""
        self.says('way', many=['3 tracks, 0 MB', '2 tracks, 0 MB', '3 tracks, 0 MB'])

    def test_undo_in_the_row(self):
        self.says('way', doing='Undoing', refused=[[['undo', r'D:\DJ\one.mp3', ['1']]], 'Close rekordbox first', 'In Friday'], undone=["It's out of the playlist again", 'DownloadedAdd', False, '1'])

    def test_undo_moves_the_file_so_the_row_has_the_new_place(self):
        self.says('way', place=r'D:\Back\one.mp3')

    def test_undo_in_the_list_and_on_the_right(self):
        self.says('way', right=[True, True], out=[[['undo', r'D:\DJ\one.mp3', ['1']]], "It's out of the playlist again", True, True], alone=[[['undo', r'D:\DJ\one.mp3', None]], "It's out of rekordbox again"])

    def test_an_upgrade_next_to_it(self):
        self.says('beside', waits=[OPEN + 'Stop', '1', ''], quit=[['stop_finding', None]], upgrade='Close rekordbox for the upgradeStop', stop=[['stop_getting_ready']], problem='The disk is fullClose', closed=['', []],
                  over='1 track upgraded, 1 track added. In rekordbox, select them and choose Analyze Track.')

    def test_only_a_download_needs_the_login(self):
        asked = ['add', 'new: Oru', '1', '', True]
        self.says('login', asked=[True, [asked]], goes_on=[False, [['log_in', 'me', 'secret'], asked]], refused=[True, []], there=[False, [['add', 'new: Loaded', '1', '', None]]])


if __name__ == '__main__':
    unittest.main()
