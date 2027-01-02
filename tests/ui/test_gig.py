"""python -m unittest - the export window, from its settings to the finished playlist, and the copies on the left."""
import unittest

from tests.ui.world import FAKE, GIG, OPEN, Page, checked, chips, playlists, some, track

gigs = playlists(some, ('0', 'Gigs', 0, '1'), ('1', 'Friday', 1, ''), ('2', '<i>Odd</i>', 0, ''))
LEFT = ['All tracks 3 1', 'Gigs 3 1', 'Friday 3 1', '<i>Odd</i>']
SETTINGS = GIG + r'''
  said.where = ['All tracks', 'Gigs', 'Friday'].map(n => { list(n).click(); return text('toGig'); }); $('toNew').click(); said.where.push(text('toGig')); $('done').click();
  row('B').box.click(); plan(['find', 'aiff', 'ask', '', 'find', 'find']); await open();
  said.open = [take(), on(), box()[0], [...$('gig').querySelectorAll('.what > *')].map(e => e.textContent.replace(/^\?/, '')), [...$('gig').querySelectorAll('.tile > .sm')].map(e => e.textContent), document.activeElement.textContent];
  said.players = [...$('gig').querySelectorAll('option')].map(o => o.textContent); said.dashed = left();
  key('Escape'); said.escape = [shown($('draw')), $('gig').open];
  const grey = () => [...$('gig').querySelectorAll('.opt')].filter(b => b.disabled || b.title).map(b => [b.textContent, b.disabled, b.title]);
  plan(['find', 'mp3', 'ask', '', 'find', 'find'], { sound: 'MP3 320', size: 40 * 2 ** 20, seconds: 20 }); press('MP3 320', $('gig')); await wait(); said.sound = [take(), on(), [...$('gig').querySelectorAll('.what > *, .tile > .sm')].map(e => e.textContent), document.activeElement.textContent, text('gigBody').includes('less than a minute')]; said.small = grey();
  plan(['find'], { sound: 'Lossless' }); press('Lossless', $('gig')); await wait(); said.whole = grey(); said.lossless = [take(), on(), [...$('gig').querySelectorAll('.opt')].map(b => b.textContent), $('gig').querySelector('.start').textContent];
  plan(['find'], { player: '', into: 'here' }); press('Change it', $('gig')); await wait(); said.here = [take()[0][2].into, on(), box()[1].includes('Friday changes'), left()];
  const odd = playlists.find(p => p.id === '2'), B_ = row('B'); B_.homes.push(odd); const under = async (does, more) => { plan([does], { into: 'here', ...more }); await choose(playlists.find(p => p.id === '1'), {}); await wait(); const e = [...$('gig').querySelectorAll('.tile > .sm')].at(-1); return [e.textContent, e.title]; };
  said.changes = [await under('find'), await under('aiff'), await under('mp3'), await under('find', { into: 'copy' })]; B_.homes.pop(); take(); plan(['find'], { player: '', into: 'here' }); await choose(playlists.find(p => p.id === '1'), {}); await wait(); take();
  const select = $('gig').querySelector('select'); select.value = 'CDJ-3000'; select.dispatchEvent(new Event('change')); await wait(); said.player = take()[0][2].player;
  answers.plan = 'Only checked in part'; press('New copy', $('gig')); await wait(); said.cannot = [$('gig').querySelector('.what').textContent, $('gig').querySelector('.start').disabled, left()]; $('gigClose').click(); await wait();
  plan(['find']); await open(); answers.get_ready = 'DJ Helper is upgrading tracks'; take(); $('gig').querySelector('.start').click(); await wait(); said.why = [$('gig').querySelector('.wrong').textContent, $('gig').querySelector('.start').disabled]; take();
  answers.get_ready = 'login'; answers.account.name = ''; $('gig').querySelector('.start').click(); await wait(); said.login = [$('login').open, $('gig').open, take(), text('skip')];
  key('Escape'); $('cancel').click(); said.top = [$('login').open, $('gig').open]; $('gig').querySelector('.start').click(); await wait(); take();
  answers.get_ready = ''; answers.account.name = 'me'; works('working', [job(path('B'), 'looking')]); $('user').value = 'me'; $('password').value = 'x'; $('enter').click(); await wait(); said.goes_on = [take(), $('login').open, box()];
  works('failed', [job(path('B'), 'waiting')], { login: true, text: 'Wrong name or password' }); await wait(1200); said.refused = [$('login').open, $('wrong').textContent]; $('cancel').click();
  press('Try again'); await wait(); said.again = [box()[0], (take(), 0)]; $('gig').querySelector('.start').click(); await wait(); said.once = [take(), $('login').open];
  works('working', [job(path('B'), 'waiting')]); $('skip').click(); await wait(); said.skip = [take(), $('login').open, box()[0]]; works('stopped', []); await follow(); $('gigClose').click(); await wait(); said.closed = [box(), left()];
'''
WORKING = GIG + r'''
  list('Friday').click(); plan(['find']); await open(); const before = [names(), ...all.map(r => r.box.lastChild.textContent)].join('|');
  const some = [job(path('B'), 'ready'), job(path('C'), 'downloading', 'Downloading 50%'), job(path('F'), 'waiting'), job(path('D'), 'ask', 'Nobody knows', 'sound')];
  works('working', some); $('gig').querySelector('.start').click(); await wait(); said.ring = [box(), $('gig').querySelector('circle + circle').getAttribute('stroke-dasharray'), left()];
  $('gigClose').click(); await wait(); said.away = [box(), text('toGig'), text('halt'), text('head').includes('Stop')]; take(); await open(); said.back = [box()[0], take()];
  said.rows = [names(), ...all.map(r => r.box.lastChild.textContent)].join('|') === before && !all.some(r => r.job);
  works('rekordbox', some, { text: OPEN }); await wait(1200); said.rekordbox = [$('gig').querySelector('.now.warn').textContent, text('banner')]; $('gigClose').click(); await wait(); said.outside = text('banner');
  works('working', some, { text: 'It goes on at 21:40.' }); await wait(1200); await open(); press('Skip', $('gig')); await wait(); said.down = [box()[1], take()]; $('gigClose').click(); await wait();
  const asks_ = [job(path('B'), 'ready'), job(path('D'), 'ask', 'Nobody knows', 'sound'), job(path('F'), 'ask', 'May be another version', 'new', 'D:\\DJ\\f.wav')];
  works('almost', asks_); await wait(1200); said.ears = [text('said'), text('toGig'), kinds(), left()]; await open(); said.almost = [box(), [...$('gigBody').querySelectorAll('.none')].map(e => [...e.querySelectorAll('button')].map(b => b.textContent || b.title))]; take();
  line(0).querySelector('.play').click(); press('Old', line(1)); press('New', line(1)); said.played = take();
  works('working', [asks_[0], job(path('D'), 'downloading', 'Downloading 45%'), asks_[2]]); answers.answer = { rows: [], login: true }; answers.account.name = ''; press('Fake', line(0)); await wait(); said.skip = [$('login').open, text('skip')]; answers.answer = { rows: [], gig: true }; answers.account.name = 'me'; $('skip').click(); await wait(); said.fake = [take(), [...$('gigBody').querySelectorAll('.none')].map(e => e.textContent)];
  works('working', [asks_[0], job(path('D'), 'ready'), job(path('F'), 'converting')]); press('Keep old', line(1)); await wait(); said.keep = [take(), box()[1]];
  answers.copies = [made_(COPY, '1')]; works('done', [job(path('B'), 'ready', 'Nobody has a better one'), job(path('F'), 'ready'), job(path('C'), 'ready', 'It is an MP3 320 now', '', 'D:\\DJ\\c.mp3'), job(path('G'), 'ready', 'You kept the old one', '', path('G'))]); await wait(1200);
  said.done = [box(), [...$('gigBody').querySelectorAll('.none')].map(e => e.firstChild.className), left()]; press('1Open rekordbox'); press('Show the file'); said.steps = take(); $('gigClose').click(); await wait(); said.after = text('toGig');
  works('almost', [asks_[2]], { goal: goal({ into: 'here' }), folder: '' }); await follow(); await open(); works('working', [job(path('F'), 'converting')], { goal: goal({ into: 'here' }), folder: '' }); press('Use new', line(0)); await wait(); said.use = [take(), left()];
  works('done', [], { goal: goal({ into: 'here' }), folder: '' }); choice.rekordbox = false; await wait(1200); said.changed = [box(), $('gigBody').querySelectorAll('button').length]; $('gigClose').click(); await wait();
  const begin_ = async () => { past = true; works('working', some); await open(); $('gig').querySelector('.start').click(); await wait(); take(); };
  await begin_(); press('Stop', $('gig')); said.stopping = $('gigBody').textContent.includes('Stopping'); works('stopped', some); await wait(1200); said.stopped = [take(), box(), text('said')];
  await begin_(); works('failed', some, { text: 'The disk is full' }); await wait(1200); said.failed = box(); press('Try again'); await wait(); said.retry = box()[0]; $('gigClose').click(); await wait();
  await begin_(); $('gigClose').click(); await wait(); works('done', []); await wait(1200); said.toast = text('said');
  answers.copies = [{ ...made_(COPY, '1'), state: 'changed', added: 1, removed: 0 }]; await begin_(); works('done', []); await wait(1200); said.changed_run = [box(), !$('gigBody').querySelector('.stamp'), $('gigBody').querySelector('.now.fresh')?.textContent];
  plan(['find']); press('Start again'); await wait(); said.changed_again = box()[0]; $('gigClose').click(); await wait();
  await begin_(); $('gigClose').click(); await wait(); works('done', []); await wait(1200); said.changed_toast = text('said'); answers.copies = [];
  works('working', [job(path('G'), 'ask', 'May be another', 'new', 'x')], { goal: { sound: 'upgrade' }, folder: '' }); await follow(); list('<i>Odd</i>').click(); answers.getting_ready.state = 'almost'; await wait(1200); said.elsewhere = text('said');
  const here_ = async () => { begun({}); works('done', [], { goal: goal({ into: 'here' }), folder: '' }); await follow(); };
  list('Friday').click(); await here_(); said.stays = [text('toGig')]; await open(); said.stays.push(box()[1].includes('Open rekordbox')); press('Start again'); await wait(); said.stays.push(box()[0]); $('gigClose').click(); await wait(); said.stays.push(text('toGig'));
  answers.undo = 'rekordbox is open'; await takeBack([row('B')]); said.stays.push(text('toGig')); answers.undo = [answers.status.results[0]]; await takeBack([row('B')]); said.undone = text('toGig');
  await here_(); said.checked = [text('toGig')]; await lookAgain(); await wait(100); list('Friday').click(); said.checked.push(text('toGig'));
'''


class Gig(Page):
    pages = dict(
        settings=(SETTINGS, dict(status=checked([dict(r, size=2 ** 20) for r in some], gigs))),
        working=(WORKING, dict(status=checked(some, gigs))))

    GOAL = dict(sound='320+', player='CDJ-2000', into='copy')

    def left(self, line):
        return [*LEFT[:3], line, LEFT[3]]

    def test_only_a_playlist_can_get_ready(self):
        self.says('settings', where=['', '', 'Get gig-ready', ''])

    def test_the_settings_of_the_last_time(self):
        self.says('settings', players=['CDJ-3000', 'CDJ-2000', 'Every player'], dashed=self.left('CDJ-2000 dashed'),
                  open=[[['plan', '1', None]], ['CDJ-2000', '320+', 'New copy'], 'Get Friday gig-ready', ['1stays', '1to AIFF', '3upgrade', '1for your ears'],
                        ['Player', 'Sound', '6 MB → 512 MB', 'Playlist', 'Friday (CDJ-2000)'], 'Startabout 4 min'])

    def test_which_playlists_change(self):
        all_ = ['Changes 2 playlists', 'Gigs / Friday and <i>Odd</i>']
        self.says('settings', changes=[all_, all_, all_, ['Friday (CDJ-2000)'] * 2])

    def test_each_click_asks_for_a_new_plan(self):
        self.says('settings', sound=[[['plan', '1', dict(self.GOAL, sound='MP3 320')]], ['CDJ-2000', 'MP3 320', 'New copy'],
                                     ['Player', 'Sound', '6 MB → 40 MB', 'Playlist', 'Friday (CDJ-2000)', '1stays', '1to MP3', '3upgrade', '?1for your ears'], 'Startless than a minute', True],
                  lossless=[[['plan', '1', dict(self.GOAL, sound='Lossless')]], ['CDJ-2000', 'Lossless', 'New copy'], ['MP3 320', '320+', 'Lossless', 'New copy', 'Change it'], 'Startat least 4 min'],
                  here=['here', ['', '320+', 'Change it'], True, LEFT], player='CDJ-3000')

    def test_mp3_320_is_always_a_copy(self):
        self.says('settings', small=[['Change it', True, 'MP3 320 is always a copy']], whole=[])

    def test_why_it_can_not_start(self):
        self.says('settings', cannot=['Only checked in part', True, LEFT], why=['DJ Helper is upgrading tracks', False])

    def test_a_gig_that_needs_a_login_starts_after_it(self):
        self.says('settings', login=[True, True, [['get_ready', '1', self.GOAL, False]], 'Skip'], goes_on=[[['log_in', 'me', 'x'], ['get_ready', '1', self.GOAL, False]], False, ['Friday (CDJ-2000)', '0of 1Finding a better oneB fakeStop']],
                  refused=[True, 'Wrong name or password'], again=['Get Friday gig-ready', 0], once=[[], True])

    def test_a_gig_without_soulseek(self):
        self.says('settings', skip=[[['get_ready', '1', self.GOAL, True]], False, 'Friday (CDJ-2000)'])
        self.says('working', skip=[True, 'Skip'])

    def test_only_the_top_window_closes(self):
        self.says('settings', escape=[True, True], top=[False, True], closed=['closed', LEFT])

    def test_how_far_it_is(self):
        self.says('working', ring=[['Friday (CDJ-2000)', '1of 4Finding a better oneC fakeStop'], '25 100', self.left('CDJ-2000')], rows=True)

    def test_it_goes_on_without_the_window(self):
        self.says('working', away=['closed', '25%', '', False], back=['Friday (CDJ-2000)', []], toast='Friday is gig-ready',
                  changed_run=[['Friday (CDJ-2000)', 'The playlist changed: 1 newStart again1Open rekordbox2File > Import > Import PlaylistShow the file3export to your stick'], True, 'The playlist changed: 1 newStart again'],
                  changed_again='Get Friday gig-ready', changed_toast='Friday changed: 1 new')

    def test_a_gig_waits_for_rekordbox(self):
        self.says('working', rekordbox=[OPEN, ''], outside=OPEN + 'Stop')

    def test_almost(self):
        self.says('working', ears=['Friday needs your ears: look in Activity', 'Almost', chips('All 6', 'Fake 3', 'Not sure 1', 'Below 320 1', '320 1'), self.left('CDJ-2000')],
                  almost=[['Friday (CDJ-2000)', 'Almost?D maybeNobody knowsGoodFake?F smallMay be another versionOldNewUse newKeep old'], [['Play', 'Good', 'Fake'], ['Old', 'New', 'Use new', 'Keep old']]],
                  played=[['play', r'D:\Music\D maybe.mp3'], ['play', r'D:\Music\F small.mp3'], ['play', r'D:\DJ\f.wav']])

    def test_the_answers(self):
        self.says('working', fake=[[['answer', r'D:\Music\D maybe.mp3', 'fake', False], ['answer', r'D:\Music\D maybe.mp3', 'fake', True]], ['?D maybe45%', '?F smallMay be another versionOldNewUse newKeep old']],
                  keep=[[['answer', r'D:\Music\F small.mp3', 'keep', False]], '2of 3ConvertingF smallStop'],
                  use=[[['answer', r'D:\Music\F small.mp3', 'use', False]], ['All tracks 3 1', 'Gigs 3 1', 'Friday 3 1', 'CDJ-2000', '<i>Odd</i>']])

    def test_a_copy_is_ready(self):
        steps = 'Gig-ready1Open rekordbox2File > Import > Import PlaylistShow the file3export to your stick'
        self.says('working', done=[['Friday (CDJ-2000)', steps + 'B fakeNobody has a better oneC fakeIt is an MP3 320 nowG fakeYou kept the old one'], ['st fake', 'st good', 'st fake'], self.left('CDJ-2000')],
                  steps=[['open_rekordbox'], ['show_copy', 'Friday (CDJ-2000)']], after='Get gig-ready')

    def test_a_changed_playlist_is_ready(self):
        self.says('working', changed=[['Friday', 'Gig-ready1Open rekordbox2select the new tracks, analyze3export to your stickStart again'], 1])
        self.says('working', stays=['Gig-ready', True, 'Get Friday gig-ready', 'Gig-ready', 'Gig-ready'], undone='Get gig-ready', checked=['Gig-ready', 'Get gig-ready'])

    def test_soulseek_is_down(self):
        self.says('working', down=['1of 4Finding a better oneC fakeIt goes on at 21:40.StopSkip', [['skip_soulseek']]])

    def test_stopped_and_failed(self):
        self.says('working', stopping=True, stopped=[[['stop_getting_ready']], 'closed', 'Stopped. Start again to go on'],
                  failed=['Friday (CDJ-2000)', 'The disk is fullTry again'], retry='Get Friday gig-ready')

    def test_a_doubt_in_another_list(self):
        self.says('working', elsewhere='1 needs your ears: look in Activity.')


made = [dict(folder=n, playlist=p, kind='CDJ-2000' if n[-1] == ')' else n, when=1, tracks=1, size=1, state=s, goal=dict(sound='MP3 320' if s else '320+', into='copy')) for n, p, s in (('Friday (CDJ-2000)', '1', ''), ('<b>Friday</b>', '1', 'unfinished'), ('Old party (CDJ-3000)', '9', ''))]
copied = [{k: v for k, v in track(n, **more).items() if k not in ('lists', 'undo')} for n, more in (
    ('G fake.mp3', dict(verdict=FAKE, level=128, size=2 ** 20)), ('E <i>odd</i>.mp3', dict(size=2 ** 20)), ('B fake.aiff', dict(verdict=FAKE, claims='AIFF lossless', level=160)))]
COPIES = GIG + r'''
  await wait(); said.left = left(); said.steps = lines.map(c => parseFloat(c.button.style.paddingLeft) - (from(c) ? parseFloat(from(c).button.style.paddingLeft) : 8) > 0);
  type('find', 'cdj-2000'); said.name = left(); said.mouse = copy(COPY).button.title; type('find', 'friday'); said.playlist = left(); type('find', '');
  copy(COPY).button.click(); await wait(); said.header = [text('title'), text('about'), names(), kinds(), text('toGig'), text('toss'), text('toNew')];
  const G = rows.find(r => r.name[0] === 'G').box; press('Fake 2'); G.click(); await wait(); said.quiet = [names(), text('up'), G.lastChild.textContent, [...$('draw').querySelectorAll('button')].filter(shown).map(b => b.textContent)]; shut(); press('All 3');
  type('search', 'odd'); said.search = [names(), text('more'), $('rows').querySelectorAll('i i, b').length]; type('search', '');
  $('head').children[2].querySelector('button').click(); said.sorted = names(); sort = ''; render();
  await open(); said.old = [box(), $('gigBody').querySelectorAll('.none').length, $('gigBody').querySelectorAll('.none b, .none i').length]; $('gigClose').click(); await wait(); take();
  works('done', []); answers.copies[0] = { ...answers.copies[0], state: 'changed', added: 2, removed: 1 }; answers.changed = [{ old: '', new: true, rows: [answers.status.results[0]] }]; await follow(); answers.changed = [];
  said.changed = [text('about'), $('about').querySelector('span')?.textContent, text('toGig')]; plan([]); take(); await open(); said.changed_click = [box()[0], take()];
  said.update = [on()]; plan([], { player: 'CDJ-3000' }); answers.plan.copy = 'Friday (CDJ-3000)'; const s = $('gig').querySelector('select'); s.value = 'CDJ-3000'; s.dispatchEvent(new Event('change')); await wait(); said.update.push(on());
  plan([], { sound: 'Lossless' }); answers.plan.copy = 'Friday (CDJ-2000 lossless)'; press('Lossless', $('gig')); await wait(); said.update.push(on());
  plan([]); press('320+', $('gig')); await wait(); said.update.push(on()); take(); $('gigClose').click(); await wait();
  answers.copies[0] = { ...answers.copies[0], state: 'changed', added: 0, removed: 0 }; await copies(); said.order = text('about');
  answers.copies[0] = { ...answers.copies[0], state: '' }; answers.undo = [answers.status.results[0]]; await takeBack([all[0]]); said.undo_copy = [text('about'), text('toGig')]; answers.undo = []; take();
  works('almost', [job(all[0].path, 'ask', 'x', 'sound')]); await follow(); said.almost = text('toGig'); works('stopped', []);
  answers.copies.shift(); $('toss').click(); await wait(60); said.deleted = [take(), text('title'), text('said'), left()]; await wait(9000); said.long = !!text('said');
  answers.delete_copy = { used: ['a.mp3'], original: ['b.mp3', 'c.mp3'] }; copy('Old party (CDJ-3000)').button.click(); await wait(); answers.copies.pop(); $('toss').click(); await wait(60); said.stay = [text('title'), text('said')];
  copy('<b>Friday</b>').button.click(); await wait(); said.unfinished = [text('title'), text('toGig')]; plan([]); take(); await open(); said.again = take(); $('gigClose').click(); list('Friday').click(); await open(); said.again.push(...take()); $('gigClose').click(); await wait(); copy('<b>Friday</b>').button.click(); await wait(); answers.delete_copy = 'It could not be written down'; $('toss').click(); await wait(60); said.cannot = [text('title'), text('said')];
'''
# deleting a copy takes a moment when a file in it has to be compared, and then one of them stays
DELETING = GIG + r'''
  await wait(); const api_ = pywebview.api; let over; window.pywebview = { api: new Proxy({}, { get: (_, name) => name === 'delete_copy' ? () => new Promise(r => over = r) : api_[name] }) };
  const toss = () => [text('toss'), $('toss').disabled, !!$('toss').querySelector('.spin'), text('toGig')];
  copy(COPY).button.click(); await wait(); said.before = toss(); $('toss').click(); await wait(60); said.first = toss(); await wait(400); said.slow = toss();
  copy('Old party (CDJ-3000)').button.click(); await wait(); said.other = toss(); copy(COPY).button.click(); await wait(); said.back = toss();
  over('DJ Helper is making a copy'); await wait(60); said.refused = [text('title'), text('said'), ...toss()]; $('toss').click(); await wait(60);
  answers.copies.shift(); over({ changed: ['a.mp3'] }); await wait(60); said.over = [text('title'), text('said'), $('toss').disabled];
  answers.copies.unshift({ ...answers.copies[0], folder: COPY, playlist: '1' }); await copies(); list('Friday').click(); works('working', []); await follow(); works('done', [], { stays: 2 }); await follow(); await wait(1200); said.started = text('said');
'''
# the names of copies on the left, and then under the same playlist with another name
CALLED = GIG + r'''
  await wait(); said.friday = lines.map(c => c.button.children[1].textContent);
  answers.status.playlists[1].name = 'Friday Night'; await lookAgain(); await wait(400); said.renamed = lines.map(c => c.button.children[1].textContent);
'''
FOLDERS = [('Friday (CDJ-2000)', 'CDJ-2000', '1'), ('Friday (CDJ-2000 lossless)', 'CDJ-2000 lossless', '1'), ('Party (CDJ-3000)', 'CDJ-3000', '1'),
           ('Friday (MP3 320)', 'MP3 320', '1'), ('Party (MP3 320)', 'MP3 320', '1'), ('Odd (CDJ-2000) (2)', 'CDJ-2000', '2')]


# saved reasons in Gig-ready after a restart, including missing files and reloading copy_tracks
REASONS_LEFT = [
    dict(path=r'D:\Music\G fake.mp3', new='', text='You kept the old one', mark='fake'),
    dict(path=r'D:\Music\E <i>odd</i>.mp3', new='', text='You kept the old one', mark='good'),
    dict(path=r'D:\Music\Old.flac', new=r'D:\DJ\Spare.mp3', text='Nobody has it lossless, so this is an MP3 320', mark='good'),
    dict(path=r'D:\Music\E good.mp3', new='', text="Your file is gone, so it isn't in the copy", mark='broken'),
    dict(path=r'D:\Music\C fake.mp3', new='', text='You kept the old one', mark='fake'),
]
REASONS_TRACKS = [
    {**{k: v for k, v in track('G fake.aiff', verdict=FAKE, claims='AIFF lossless', level=128).items() if k not in ('lists', 'undo')}, 'original': r'D:\Music\G fake.mp3'},
    {**{k: v for k, v in track('E <i>odd</i>.mp3').items() if k not in ('lists', 'undo')}, 'original': r'D:\Music\E <i>odd</i>.mp3'},
    {**{k: v for k, v in track('Spare.mp3').items() if k not in ('lists', 'undo')}, 'path': r'D:\DJ\Spare.mp3', 'original': r'D:\DJ\Spare.mp3'},
    {**{k: v for k, v in track('C fake.mp3', verdict='MISSING').items() if k not in ('lists', 'undo')}, 'original': r'D:\Music\C fake.mp3'},
    {**{k: v for k, v in track('B fake.mp3', verdict='MISSING').items() if k not in ('lists', 'undo')}, 'original': r'D:\Music\B fake.mp3'},
]
REASONS = GIG + r'''
  await wait(); copy(COPY).button.click(); await wait();
  await open();
  said.rows = [...$('gigBody').querySelectorAll('.none')].map(n => [n.firstChild.className, n.children[1].textContent, n.children[2].textContent]);
  said.safe = $('gigBody').querySelectorAll('.none b, .none i').length;
  $('gigClose').click(); await wait();
  answers.copy_tracks = answers.copy_tracks.slice(0, 2);
  await open();
  said.reloaded = [...$('gigBody').querySelectorAll('.none')].map(n => [n.children[1].textContent, n.children[2].textContent]);
'''


class Copies(Page):
    pages = dict(copies=(COPIES, dict(status=checked(some, gigs), copies=made, copy_tracks=copied)),
                 deleting=(DELETING, dict(status=checked(some, gigs), copies=made, copy_tracks=copied)),
                 called=(CALLED, dict(status=checked(some, gigs), copies=[dict(made[0], folder=f, kind=k, playlist=p) for f, k, p in FOLDERS])),
                 reasons=(REASONS, dict(status=checked(some, gigs), copies=[dict(made[0], left=REASONS_LEFT)], copy_tracks=REASONS_TRACKS)))

    def test_deleting_takes_a_moment(self):
        idle, rest = ['Delete this copy', False, False, 'Gig-ready'], 'If you imported the copy, delete its playlist in rekordbox too. Then plug in your drives, and delete what is under File > Display All Missing Files.'
        self.says('deleting', before=idle, first=['Delete this copy', True, False, ''], slow=['Deleting', True, True, ''], back=['Deleting', True, True, ''],
                  refused=['Friday (CDJ-2000)', 'DJ Helper is making a copy', *idle],
                  over=['Friday', f'The copy is deleted. 1 file stays in the folder “Friday (CDJ-2000)”, because it may be another recording now. {rest}', False],
                  started='Friday is gig-ready. 2 files stay in the folder “Friday (CDJ-2000)”, because they may be another recording now.')
        self.assertEqual(self.said['deleting']['other'][:3], ['Delete this copy', True, False], 'another copy has to wait')

    def test_a_copy_only_says_what_it_is_for(self):
        names = ['CDJ-2000', 'CDJ-2000 lossless', 'CDJ-3000', 'Friday (MP3 320)', 'Party (MP3 320)', 'CDJ-2000']
        self.says('called', friday=names, renamed=names)
        self.says('copies', mouse='Friday (CDJ-2000)')

    def test_copies_on_the_left(self):
        self.says('copies', left=[*LEFT[:3], 'CDJ-2000', '<b>Friday</b>', '<i>Odd</i>', 'Old party (CDJ-3000)'], steps=[True, True, False],
                  name=['Gigs 3 1', 'Friday 3 1', 'CDJ-2000'], playlist=['Gigs 3 1', 'Friday 3 1', 'CDJ-2000', '<b>Friday</b>'])

    def test_the_page_of_a_copy(self):
        self.says('copies', header=['Friday (CDJ-2000)', '3 tracks, 2 MB', 'GEB', chips('All 3', 'Fake 2', '320 1'), 'Gig-ready', 'Delete this copy', ''], quiet=['GB', 'Upgrade 0', '', ['', '', 'Show the file']],
                  search=['E', '', 0], sorted='BEG', unfinished=['<b>Friday</b>', 'Get gig-ready'])

    def test_get_ready_opens_the_choices_of_the_copy(self):
        self.says('copies', again=[['plan', '1', dict(sound='MP3 320', into='copy')], ['plan', '1', None]])

    def test_an_old_copy(self):
        self.says('copies', almost='Almost', old=[['Friday (CDJ-2000)', 'Gig-ready1Open rekordbox2File > Import > Import PlaylistShow the file3export to your stickG fakesounds like 128B fakesounds like 160'], 2, 0])

    def test_saved_reasons(self):
        self.says('reasons', rows=[
            ['st fake', 'G fake', 'You kept the old one'],
            ['st good', 'E <i>odd</i>', 'You kept the old one'],
            ['st good', 'Old', 'Nobody has it lossless, so this is an MP3 320'],
            ['st broken', 'E good', "Your file is gone, so it isn't in the copy"],
            ['st broken', 'C fake', 'the file is gone'],
            ['st broken', 'B fake', 'the file is gone'],
        ], safe=0, reloaded=[
            ['G fake', 'You kept the old one'],
            ['E <i>odd</i>', 'You kept the old one'],
            ['Old', 'Nobody has it lossless, so this is an MP3 320'],
            ['E good', "Your file is gone, so it isn't in the copy"],
            ['C fake', 'You kept the old one'],
        ])

    def test_a_changed_copy(self):
        self.says('copies', changed=['3 tracks, 2 MB. The playlist changed: 2 new, 1 gone', 'The playlist changed: 2 new, 1 gone', 'Get gig-ready'],
                  changed_click=['Get Friday gig-ready', [['plan', '1', dict(sound='320+', into='copy')]]],
                  order='3 tracks, 2 MB. The playlist changed: another order',
                  undo_copy=['3 tracks, 2 MB', 'Gig-ready'])

    def test_a_copy_that_is_there_gets_updated(self):
        self.says('copies', update=[['CDJ-2000', '320+', 'Update copy'], ['CDJ-3000', '320+', 'New copy'], ['CDJ-2000', 'Lossless', 'New copy'], ['CDJ-2000', '320+', 'Update copy']])

    def test_delete_a_copy(self):
        rest = 'If you imported the copy, delete its playlist in rekordbox too. Then plug in your drives, and delete what is under File > Display All Missing Files.'
        self.says('copies', deleted=[[['stop_getting_ready'], ['delete_copy', 'Friday (CDJ-2000)']], 'Friday', f'The copy is deleted. {rest}', [*LEFT[:3], '<b>Friday</b>', '<i>Odd</i>', 'Old party (CDJ-3000)']],
                  long=True, stay=['All tracks', f'The copy is deleted, apart from 1 track that another program uses and 2 tracks whose original is gone or was changed. {rest}'],
                  cannot=['<b>Friday</b>', 'It could not be written down'])


if __name__ == '__main__':
    unittest.main()
