"""python -m unittest - the search for new tracks in the window, and how they get into a playlist."""
import unittest

from tests.window.world import OPEN, SIZES, Page, checked, few, playlists, some, track

HELP = r'''
  const v = (name, kind, kbps, state = '', text = '', new_ = '', adds = null) => ({ path: 'new: ' + name, name, seconds: 200, kind, kbps, people: 9, state, text, new: new_, adds });
  const search = (text, versions, more) => ({ text, state: 'done', wait: 0, note: '', worse: 0, kinds: [], versions, ...more });
  const to = (playlist, state = 'coming', text = '') => ({ playlist, state, text }), sees = e => +getComputedStyle(e).opacity;
  const box = name => [...versions.values()].find(x => x.name === name).box, end = name => box(name).lastChild.textContent, under = name => box(name).lastChild.title;
  const finds = (list, state = 'working', text = '') => { answers.finding = { state, text, new: [search('oru', list)] }; return follow(); };
  const comes = (path, lists, more) => { const old = answers.status.results[0], name = path.split('\\').at(-1);
    answers.changed.push({ old: '', new: !more?.known, rows: [{ ...old, path, name, state: 'good', bars: '2', verdict: 'OK', claims: 'MP3 320', kbps: 320, search: '', lists, became: 'Added', was: null, undo: [lists], ...more }] }); };
  const percent = name => list(name).lastChild.textContent;
'''
NEW = HELP + r'''
  list('Friday').click(); type('search', 'oru copper'); press('Find “oru copper” as a new track'); await wait(); said.sent = [take(), text('title'), $('new').value, shown($('list')), text('done')];
  answers.finding = { state: 'working', text: '', new: [search('oru copper', [v('Oru (Dub)', 'WAV', 1411), v('Oru', 'MP3 320', 320)], { worse: 1, kinds: ['MP3 192'] })] }; await follow();
  const lines = () => [...$('versions').children].map(b => b.className === 'lead' ? b.textContent : [...b.children].map(c => c.textContent).join('|'));
  said.versions = lines(); said.grey = [box('Oru (Dub)').children[1].firstChild.className, box('Oru (Dub)').children[4].firstChild.className, $('versions').querySelectorAll('i i, em').length];
  press('Add', box('Oru')); await wait(); said.add = take();
  const now = (...more) => { answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, ...more); return follow(); };
  await now('downloading', 'Downloading 45%', '', to('1')); said.progress = [box('Oru').querySelector('.word').textContent, percent('Friday'), text('shelfHead').includes('Stop')];
  const stop = box('Oru').querySelector('.shy button'); said.hidden = [stop.textContent, sees(stop.parentNode)];
  box('Oru').focus(); stop.focus(); said.keyboard = [stop.tabIndex, document.activeElement === stop];
  await now('downloading', 'Downloading 60%', '', to('1')); said.later = [document.activeElement === stop, box('Oru').querySelector('.word').textContent, under('Oru')];
  stop.click(); await wait(); said.stop = take();
  await now(); said.stopped = [end('Oru'), document.activeElement === box('Oru'), text('shelfHead').includes('Stop')];
  answers.finding.new.unshift(search('waits', [], { state: 'waiting' })); await follow(); press('Stop', $('shelfHead')); await wait(); said.all = take(); answers.finding.new.shift();
  await now('downloading', 'Downloading 60%', '', to('1'));
  $('done').click(); said.back = [shown($('list')), names(), $('search').value]; list('All tracks').click(); $('toNew').click(); said.stay = lines().length;
  await now('found', 'MP3 320', 'D:\\DJ\\oru.mp3');
  said.found = [box('Oru').querySelector('.word').textContent, box('Oru').children[1].firstChild.className, box('Oru').children[4].firstChild.className.trim(), under('Oru')];
  box('Oru').querySelector('.play').click(); said.file = take();
  answers.finding.new.unshift(search('ab cd', [], { state: 'waiting', wait: 20 })); type('new', 'ab cd'); $('ask').requestSubmit(); await wait(); said.next = [take(), lines()[0], shelved.map(x => x.name)];
  answers.look = 'short'; type('new', 'a'); $('ask').requestSubmit(); await wait(); said.short = text('said');
  said.messages = [{ state: 'looking' }, { state: 'done' }, { state: 'done', worse: 2, kinds: ['MP3 192', 'OGG'] }, { state: 'again', note: '18:00' }].map(s => message(search('x', [], s)));
  said.owned = [owned('good e'), owned('nothing'), owned('b fake')];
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
  const cells = name => { const c = box(name).children; return [c[1].firstChild.className, c[4].firstChild.className.trim(), c[5].textContent, c[6].textContent, !!c[0].firstChild]; };
  said.own = [cells('Kolm - Ninth Floor (Original Mix)'), cells('Ferro - Engines')];
  const on = async (name, k) => { focusOn(versions.get('new: ' + name)); key(k); await wait(); return take(); };
  said.enter = [await on('Kolm - Ninth Floor (Original Mix)', 'Enter'), await on('Lanterns - Vesna K', 'Enter'), await on('Loaded', 'Enter'), await on('Waits', 'Enter')];
  said.space = [await on('Kolm - Ninth Floor (Original Mix)', ' '), await on('Loaded', ' '), await on('Ferro - Engines', ' ')];
  const kolm = box('Kolm - Ninth Floor (Original Mix)'); kolm.focus(); said.word = getComputedStyle(kolm.querySelector('.word')).visibility; const add_ = box('Loaded'); add_.focus(); said.swaps = getComputedStyle(add_.querySelector('.word')).visibility;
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
  said.tabs = box('Two').querySelector('.play').tabIndex; said.both = [percent('Friday'), percent('Saturday'), percent('All tracks'), end('Two')]; said.bar = [$('banner').children[0].textContent, $('banner').classList.contains('warn'), looking()];
  $('done').click(); said.outside = text('banner'); press('Stop', $('banner')); await wait(); said.quit = take(); $('toNew').click(); said.inside = shown($('banner').children[1]);
  $('done').click(); list('Saturday').click(); said.away = [percent('Friday'), text('banner')]; list('Friday').click(); const order = names();
  run = { state: 'done', playlist: '1', goal: { sound: '320+', into: 'here' }, tracks: [] }; answers.getting_ready = run; past = false; gigButton(); said.gig = text('toGig');
  comes(file, ['1']); await finds([one('found', 'MP3 320', file), two('found', 'MP3 320', 'D:\\DJ\\two.mp3', to('2', 'rekordbox', OPEN))], 'rekordbox', OPEN);
  said.first = [text('said'), names() === order + 'o', percent('Friday'), text('toGig'), tally, kinds(), last('one')];
  comes('D:\\DJ\\two.mp3', ['2']); await finds([one('found', 'MP3 320', file), two('found', 'MP3 320', 'D:\\DJ\\two.mp3')], 'done');
  said.last = [text('said'), text('banner'), percent('Saturday')];
  $('toNew').click(); said.in = [box('One').lastChild.firstChild.textContent, box('One').lastChild.lastChild.textContent, end('Two')];
  said.many = [text('about')]; const gone = { ...answers.changed[0].rows[0], away: true, lists: [], undo: [], became: '' }; answers.undo = 'Close rekordbox first'; press('Undo', box('One')); said.doing = end('One'); await wait(); said.refused = [take(), text('said'), box('One').lastChild.firstChild.textContent];
  answers.undo = [gone]; press('Undo', box('One')); await wait(); said.undone = [text('said'), end('One'), !!row('one'), percent('Friday')]; take(); said.many.push(text('about'));
  answers.finding.new[0].versions[0].new = file; comes(file, ['1']); await follow(); said.many.push(text('about')); $('done').click(); said.again = [names() === order + 'o', text('said')];
  row('one').box.click(); await wait(); said.right = ['Undo, take it out again', 'Analyze Track'].map(t => text('draw').includes(t)); press('Undo, take it out again', $('draw')); await wait(); said.out = [take(), text('said'), names() === order, document.activeElement === rows.at(-1).box];
  comes(file, []); list('All tracks').click(); await follow(); press('Undo', row('one').box); await wait(); said.alone = [take(), text('said')];
  const had = { known: true }; comes(all[1].path, ['1'], had); await follow(); said.had = [text('said')]; comes(all[1].path, ['1'], had); comes(file, ['1']); await follow(); said.had.push(text('said')); go(whole); row(all[1].name).box.click(); await wait(); said.had.push(text('draw').includes('Analyze Track'));
'''
BESIDE = HELP + r'''
  const works = (state, text) => { answers.getting_ready = { state, text, playlist: '1', login: false, goal: { sound: 'upgrade' }, tracks: [{ path: all[2].path, do: 'find', state: 'checking', text: '', ask: '', new: '' }] }; };
  const one = (...more) => finds([v('One', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\one.mp3', ...more)], more.length ? 'rekordbox' : 'done', more.length ? OPEN : '');
  list('Friday').click(); works('working', ''); await one(to('2', 'rekordbox', OPEN));
  said.waits = [text('banner'), percent('Friday'), percent('Saturday')]; press('Stop', $('banner')); await wait(); said.quit = take();
  works('rekordbox', 'Close rekordbox for the upgrade'); await follow(); said.upgrade = text('banner'); press('Stop', $('banner')); await wait(); said.stop = take();
  answers.finding.state = 'problem'; answers.finding.text = 'The disk is full'; works('working', ''); await follow(); said.problem = text('banner'); press('Close', $('banner')); said.closed = [text('banner'), take()];
  const r = all[2], { box: _, job, homes: h, ...x } = r; answers.changed.push({ old: r.path, rows: [{ ...x, away: true, lists: [] }, { ...x, path: 'D:\\DJ\\f.wav', name: 'f.wav', state: 'good', became: 'Replaced', undo: [['1']], was: { name: r.name, state: 'fake' } }] });
  comes('D:\\DJ\\one.mp3', ['2']); answers.getting_ready = { state: 'done', goal: { sound: 'upgrade' }, tracks: [] }; await one(); said.over = text('said');
'''
LOGIN = HELP + r'''
  list('Friday').click(); $('toNew').click(); await finds([v('Oru', 'MP3 320', 320), v('Loaded', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\loaded.mp3')], 'done');
  answers.add = 'login'; press('Add', box('Oru')); await wait(); said.asked = [$('login').open, take()];
  $('user').value = 'me'; $('password').value = 'secret'; answers.add = ''; $('enter').click(); await wait(); said.goes_on = [$('login').open, take()];
  refused = 'Wrong name or password'; press('Add', box('Oru')); await wait(); said.refused = [$('login').open, take()]; $('cancel').click();
  press('Add', box('Loaded')); await wait(); said.there = [$('login').open, take()];
'''


class NewTracks(Page):
    pages = dict(new=(NEW, dict(status=checked(some, few))), way=(WAY, dict(status=checked(mine, lists))), beside=(BESIDE, dict(status=checked(mine, lists))), login=(LOGIN, dict(status=checked(mine, lists))),
                 **{f'rows{size[0]}': (ROWS, dict(status=checked(mine, lists), size=size)) for size in SIZES})

    def rows(self, **steps):
        for size in SIZES:
            self.says(f'rows{size[0]}', **steps)

    def test_from_the_track_search(self):
        self.says('new', sent=[[['look', 'oru copper']], 'Friday', 'oru copper', False, 'Done'])

    def test_versions(self):
        self.says('new', versions=['oru copper1 more version is only there as MP3 192.', '||Oru (Dub)|3:20||WAV|1411|9|Add', '||Oru|3:20||MP3|320|9|Add'],
                  grey=['st raw', 'bars b3 raw', 0])

    def test_add(self):
        self.says('new', add=[['add', 'new: Oru', '1', '']], progress=['45%', '46%', True], found=['Downloaded', 'st good', 'bars b2', r'D:\DJ\oru.mp3'], file=[['play', r'D:\DJ\oru.mp3']])

    def test_stop_in_a_row(self):
        self.says('new', hidden=['Stop', 0], keyboard=[0, True], later=[True, '60%', 'Downloading 60%'], stop=[['stop_finding', 'new: Oru']], stopped=['Add', True, False])

    def test_stop_above_the_versions(self):
        self.says('new', all=[['stop_finding']])

    def test_going_away_and_back(self):
        self.says('new', back=[True, 'BCDEFG', ''], stay=3)

    def test_the_next_search_goes_on_top(self):
        self.says('new', next=[[['look', 'ab cd']], 'ab cdStarts in 20 seconds. Soulseek blocks people who search too quickly.', ['Oru']], short='Type at least 3 letters or digits.')

    def test_what_a_search_says(self):
        self.says('new', messages=['Searching. This takes 12 seconds.', 'Nobody has it right now. Check the spelling, or try fewer words.', 'People only have it as MP3 192 and OGG.',
                                   'Already searched for today. It can search again after 18:00.'],
                  owned=['You already have E good (Friday)', '', 'You already have B fake (a fake, Friday)'], pause='Soulseek sent us away. It goes on in 10 minutesStop')

    def test_the_words_in_a_row(self):
        self.rows(friday=['In Friday', 'Add', 'You have it/Add', 'Add', 'Downloaded/Add', 'Not added/Add', 'File is gone/Add', 'Only fakes/Add', 'Waiting/Stop'],
                  titles=['In Gigs / Friday', 'In Gigs / Saturday', r'D:\DJ\loaded.mp3', 'The disk is full', OPEN])

    def test_a_word_only_leaves_for_a_button(self):
        self.rows(word='visible', swaps='hidden')

    def test_the_words_are_about_the_playlist_of_now(self):
        self.rows(saturday=['You have it/Add', 'Add', 'In Saturday', 'Add', 'Downloaded/Add', 'Downloaded/Add', 'File is gone/Add', 'Only fakes/Add', 'Waiting/Stop'],
                  second=[['add', 'new: Kolm - Ninth Floor (Original Mix)', '2', r'D:\Music\01 Kolm.wav']])

    def test_only_the_collection(self):
        words = ['In rekordbox', 'Add', 'In rekordbox', 'Add', 'Downloaded/Add']
        self.rows(everywhere=words, folder=words, back=['In rekordbox/Undo', [['undo', r'D:\DJ\loaded.mp3', None]]], alone=[['add', 'new: Loaded', None, '']])

    def test_a_row_shows_the_track_that_is_there(self):
        self.rows(own=[['st good', 'bars b3', 'WAV', '1411', True], ['st raw', 'bars b3 raw', 'WAV', '1411', False]])

    def test_keys(self):
        self.rows(enter=[[], [['add', 'new: Lanterns - Vesna K', '1', r'D:\Music\Vesna K - Lanterns (Extended Mix).mp3']], [['add', 'new: Loaded', '1', '']], []],
                  space=[[['play', r'D:\Music\01 Kolm.wav']], [['play', r'D:\DJ\loaded.mp3']], []])

    def test_a_long_name_is_cut_off(self):
        self.rows(long=[True, True, True, True], wide=True)

    def test_each_playlist_shows_its_own(self):
        self.says('way', tabs=-1, both=['50%', '95%', '1', 'WaitingStop'], away=['50%', OPEN + 'Stop'])

    def test_rekordbox_is_open(self):
        self.says('way', bar=[OPEN, True, True], outside=OPEN + 'Stop', inside=False, quit=[['stop_finding']])

    def test_it_goes_to_the_end_of_the_playlist(self):
        self.says('way', gig='Gig-ready', first=['', True, '1', 'Get gig-ready', 0, ['All 3', 'Fake 1'], 'Undo'], again=[True, '1 track added. In rekordbox, select it and choose Analyze Track.'])

    def test_when_the_last_one_is_in(self):
        self.says('way', last=['2 tracks added. In rekordbox, select them and choose Analyze Track.', '', ''], **{'in': ['In Friday', 'Undo', 'You have itAdd']})

    def test_one_that_rekordbox_had_already_needs_nothing(self):
        self.says('way', had=['1 track added.', '2 tracks added. In rekordbox, select the new one and choose Analyze Track.', False])

    def test_how_many_are_in_the_playlist(self):
        """Also while the versions are there."""
        self.says('way', many=['3 tracks, 0 MB', '2 tracks, 0 MB', '3 tracks, 0 MB'])

    def test_undo_in_the_row(self):
        self.says('way', doing='Undoing', refused=[[['undo', r'D:\DJ\one.mp3', ['1']]], 'Close rekordbox first', 'In Friday'], undone=["It's out of the playlist again", 'DownloadedAdd', False, '1'])

    def test_undo_in_the_list_and_on_the_right(self):
        self.says('way', right=[True, True], out=[[['undo', r'D:\DJ\one.mp3', ['1']]], "It's out of the playlist again", True, True], alone=[[['undo', r'D:\DJ\one.mp3', None]], "It's out of rekordbox again"])

    def test_an_upgrade_next_to_it(self):
        self.says('beside', waits=[OPEN + 'Stop', '95%', '95%'], quit=[['stop_finding']], upgrade='Close rekordbox for the upgradeStop', stop=[['stop_getting_ready']], problem='The disk is fullClose', closed=['', []],
                  over='1 track upgraded, 1 track added. In rekordbox, select them and choose Analyze Track.')

    def test_only_a_download_needs_the_login(self):
        asked = ['add', 'new: Oru', '1', '']
        self.says('login', asked=[True, [asked]], goes_on=[False, [['log_in', 'me', 'secret'], asked]], refused=[True, []], there=[False, [['add', 'new: Loaded', '1', '']]])


if __name__ == '__main__':
    unittest.main()
