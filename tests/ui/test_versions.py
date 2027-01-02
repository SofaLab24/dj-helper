"""python -m unittest - Versions on the right side: all files of a track, where they are, and which one is meant."""
import unittest

from tests.ui.world import FAKE, MISSING, Page, checked, chips, did, playlists, track

MB = 2 ** 20
rows = [track('A - Undertow.mp3', FAKE, level=128, lists='12', size=16 * MB), track('A - Undertow (Original Mix).flac', claims='FLAC lossless', kbps=1012, lists='1', size=47 * MB),
        track('B - Alone.mp3', claims='MP3 192', level=192, kbps=192, lists='', size=5 * MB), track('C - Gone.mp3', MISSING, '', 0, lists='2', seconds=0, kbps=0), track('C - Gone.wav', claims='WAV lossless', kbps=1411, lists='1', size=50 * MB),
        track('D - New.aiff', MISSING, '', 0, lists='2', seconds=0, kbps=0, became='Replaced', undo=[['2']], was=dict(name='D - Old.mp3', state='fake', path=r'D:\Music\D - Old.mp3'))]
elsewhere = [dict(track('Undertow.mp3', size=17 * MB), path=r'D:\Copies\Undertow.mp3', copy='Friday (CDJ-2000)'), dict(track('A - old.m4a', FAKE, 'AAC 256', 128, kbps=256, size=9 * MB), copy=''), dict(track('D - Old.mp3', FAKE, level=128, size=9 * MB), copy='')]
kin = dict(tracks=[[rows[1]['path'], rows[0]['path'].upper().replace('MUSIC', 'Music'), *(f['path'] for f in elsewhere[:2])]], asks=[], files=elsewhere, cues={r'd:\music\a - undertow.mp3': 3, r'd:\music\b - alone.mp3': 1}, working=False)
FLAC, FRIDAY = '3 | FLAC, 47 MB | Gigs / Friday', '2 | MP3 320, 17 MB | Copy Friday (CDJ-2000)'
STEPS = r'''
  const at_ = async name => { row(name).box.click(); await wait(); const x = lines_(); return x; }, on = () => [...$('draw').querySelectorAll('.file.on b')].map(b => b.textContent);
  said.fake = await at_('A - Undertow.mp3'); said.on = on(); played(2); said.play = take(); said.words = $('draw').querySelector('.file .play').getAttribute('aria-label');
  said.good = (await at_('A - Undertow (')).length; said.on.push(...on()); said.alone = [await at_('B'), on()]; said.gone = [await at_('C - Gone.mp3'), await at_('D'), text('draw').includes('In Gigs / New')];
  shut(); asks_ = 0; answers.versions = { tracks: [], asks: [], files: [], cues: {}, working: true }; await askVersions(); await at_('A - Undertow.mp3'); const before = lines_().length;
  answers.versions = { ...KIN, working: false }; await wait(2100); said.later = [before, lines_().length]; const n = asks_; await wait(2100); said.quiet = asks_ - n;
  answers.versions = { ...KIN, tracks: [] }; answers.undo = []; await takeBack([row('B')]); await wait(); said.undo = asks_ - n;
  answers.versions = { ...KIN, working: true }; const run_ = state => { answers.getting_ready = { state, text: '', playlist: '1', goal: { sound: 'upgrade' }, tracks: [], total: 0, done: 0 }; return follow(); };
  await run_('working'); await askVersions(); const k = asks_; await wait(2100); said.meanwhile = asks_ - k; answers.versions = KIN; await run_('done'); await wait(); said.after = asks_ - k;
  answers.versions = { ...KIN, working: true }; await askVersions(); shut(); await at_('A - Undertow.mp3'); await wait(300); looks = 0; await askVersions(); await wait(50); said.olds = [looks]; answers.versions = KIN; await askVersions(); await askVersions(); await wait(50); said.olds.push(looks);
  answers.status.folder = 'D:\\House'; answers.status.playlists = []; answers.status.results = [{ ...answers.status.results[2], lists: undefined, folder: 'Deep' }]; const m = asks_; begin(); await wait(100); said.folder = [await at_('B'), asks_ - m];
'''


FOCUS = r'''
  const near = () => { const b = document.activeElement; return [b.matches('.play'), b.closest('.file')?.title]; }, job = percent => { answers.getting_ready = { state: 'working', text: '', playlist: '1', goal: { sound: 'upgrade' }, total: 1, done: 0, tracks: [{ path: row('A').path, do: 'find', state: 'downloading', text: `Downloading ${percent}%`, ask: '', new: '' }] }; return follow(); };
  row('A').box.click(); await wait(); const every = [...$('draw').querySelectorAll('.file .play')]; every[1].focus(); said.before = near(); await job(45); said.percent = [text('draw').includes('45%'), near()];
  answers.versions = { ...answers.versions, cues: { [near()[1].toLowerCase()]: 2 } }; await askVersions(); said.answer = [text('draw').includes('2 cues'), near()]; await job(46); every.length = 0; key('Escape'); said.closes = shown($('draw'));
'''
twins = [track('A - Twin.mp3', lists='1'), track('A - Twin (Original Mix).mp3', lists='1')]
FOLDER = r'''
  row('B').box.click(); await wait(); const job = new_ => { answers.getting_ready = { state: 'done', text: '', playlist: null, goal: { sound: 'upgrade' }, folder: '', total: 1, done: 1, tracks: [{ path: row('B').path, do: 'find', state: 'ready', text: '', ask: '', new: new_ }] }; return follow(); };
  said.before = lines_(); await job('D:\\Loose\\B.aiff'); said.aiff = lines_(); played(0); said.plays = take(); await job('D:\\Loose\\B.mp3'); said.mp3 = lines_();
'''
loose = [{k: v for k, v in dict(track('B fake.mp3', FAKE, level=160, size=3 * MB), folder='House').items() if k != 'lists'}]


# A fake in Friday, and good files of the same track in New and in no playlist. B is in Friday twice. C may be the same as D and as E
several = [track('Z - First.mp3', lists='1', size=MB), track('B - Twice (Original Mix).wav', claims='WAV lossless', kbps=1411, lists='1', size=5 * MB), track('A - Under.mp3', FAKE, level=128, lists='1', size=MB), track('B - Twice.mp3', claims='MP3 192', level=192, kbps=192, lists='1', size=MB),
           track('A - Under (Extended Mix).flac', claims='FLAC lossless', kbps=1012, lists='2', size=4 * MB), track('A - Loose.mp3', FAKE, level=160, size=2 * MB), track('C - Maybe.mp3', lists='2', size=MB, seconds=226), track('D - Maybe.mp3', lists='1', size=MB, seconds=228), track('E - Other.mp3', lists='2', size=MB)]
p_ = [r['path'] for r in several]
old_ = {k: v for k, v in dict(track('E - Before.mp3', size=MB), copy='').items() if k != 'seconds'}      # like from the app
same = dict(tracks=[[p_[4], p_[2], p_[5]], [p_[1], p_[3]], [p_[8], old_['path']]], asks=[dict(pair='c|d', paths=[p_[6], p_[7]], same=False), dict(pair='c|e', paths=[p_[6], p_[8]], same=True)], files=[old_], cues={}, working=False)
ROWS = r"""
  const seen_ = () => rows.map(r => title(r).replace(/ - /, ' ')).join(', '), sees = () => [seen_(), kinds()[0], text('about').replace(/^.*?(\d+ track)/, '$1'), $('up').textContent.trim()], left = () => ['All tracks', 'Gigs', 'Friday', 'New'].map(beside);
  const SAME = answers.versions, first = { ...SAME, tracks: [], asks: [], working: false };
  answers.versions = first; await askVersions(); said.apart = [rows.length, kinds()[0], left()];
  row('A - Under (').box.click(); await wait(); $('draw').querySelector('.x').focus(); answers.versions = SAME; await askVersions();
  said.merged = [rows.length, title(cur), cur.box.classList.contains('open'), text('draw').includes('Under'), $('draw').contains(document.activeElement)]; shut();
  answers.versions = first; await askVersions(); focusOn(row('A - Under (')); answers.versions = SAME; await askVersions(); said.focus = [title(cur), document.activeElement === cur.box]; key('ArrowDown'); said.next = title(cur); key(' '); said.space = take();
  go(whole); answers.versions = first; await askVersions(); press('Lossless 2'); row('A - Under (').box.click(); await wait(); answers.versions = SAME; await askVersions();
  said.stays = [seen_(), cur && title(cur), cur?.state, text('draw').includes('MP3 fake'), kinds()[6]]; go(whole, 'whole'); said.leaves = seen_(); go(whole);
  said.all = [sees(), left(), kinds()]; press('Fake 1'); said.fake = seen_(); press('Lossless 0'); said.lossless = seen_();
  list('Gigs').click(); said.folder = sees(); list('New').click(); said.new = sees(); list('Friday').click(); said.friday = sees(); $('head').children[2].querySelector('button').click(); said.sorted = seen_(); sort = ''; dir = 1; render();
  type('search', 'original'); said.search = seen_(); type('search', '');
  $('up').click(); await wait(); said.upgrade = take();
"""
AFTER = r"""
  const change = async (old, name, more) => { const r = known(old), n = { ...r, box: null, job: null, kept: null, name, path: `D:\\Music\\${name}`, state: 'good', bars: '3', claims: 'WAV lossless', became: 'Replaced', upgraded: true, undo: [r.lists], was: null, ...more };
    answers.changed.push({ old, rows: [{ ...r, box: null, homes: null, lists: [], away: true }, n].map(({ box, kept, homes, ...x }) => x) }); await follow(); };
  const now = () => rows.map(r => [title(r), r.state, r.box.lastChild.textContent].join(' ')).filter(t => /^A/.test(t)), A = row('A - Under.mp3').path, numbers__ = () => [beside('All tracks'), beside('Friday'), kinds()[0]];
  row('A - Under.mp3').box.click(); const at_ = rows.indexOf(cur); const ask_ = askVersions; askVersions = async () => {};      // it may answer much later
  await change(A, 'A - New.wav'); said.upgraded = [now(), rows.indexOf(row('A - New')) === at_, title(cur), numbers__()];
  askVersions = ask_; answers.versions = { ...answers.versions, tracks: [[...answers.versions.tracks[0], 'D:\\Music\\A - New.wav'], answers.versions.tracks[1]] }; await askVersions(); said.asked = now(); go(whole); said.later = now();
  answers.undo = [{ ...known('D:\\Music\\A - New.wav'), box: null, kept: null, homes: null, away: true, lists: [] }, { ...KEPT, back: true }]; list('Friday').click(); await takeBack([row('A - New')]); go(whole); said.undone = [now(), numbers__()];
  const good = row('A - Under.mp3'), loose = row('A - Under ('); loose.state = 'low'; paint(loose); go(whole, 'fake'); answers.answer = { rows: [{ path: A, said: 'good', state: 'good', bars: '2' }], gig: false, login: false }; good.box.click(); await answer(good, 'good'); await wait(); said.good = [now(), title(cur), numbers__()];
  askVersions = async () => {}; await change(loose.path, 'A - Maybe.wav', { doubt: 'May be another version' }); said.doubt = now().length;
"""
ASKS = r"""
  const ALL = answers.versions, line = () => acted.map(a => [a.name, a.kind, ...[...a.box.lastChild.querySelectorAll('button')].map(b => b.textContent)].join(' | ')), left = () => $('toActs').children[3].textContent;
  said.marks = [row('C').box.children[1].firstChild.className, beside('New'), kinds()]; said.left = left(); $('toActs').click(); await wait(); said.asks = [line(), text('about'), kinds()];
  acted[0].box.click(); await wait(); said.right = [text('draw').includes("The name fits, but the sound may be different"), lines_(), [...$('draw').querySelectorAll('.big')].map(b => b.textContent)]; played(1); said.plays = take();
  const called_ = name => { known(acted[0].twin.path).name = name; drawActs(); return [acted[0].name, lines_()[1].split(' | ')[2]]; }; said.alike = called_('C - Maybe.mp3'); said.artist = called_('C - Maybe (Dub).mp3'); called_('D - Maybe.mp3');
  acted[1].box.click(); await wait(); said.names = lines_().map(t => t.split(' | ')[2]); acted[0].box.click(); await wait(); answers.versions = { ...answers.versions, asks: answers.versions.asks.slice(1) }; [...$('draw').querySelectorAll('.big')][0].focus(); press('Same track', $('draw')); said.gone = [acted.length, left(), document.activeElement === acted[0].box]; await wait(); said.answer = [take(), text('said'), line().length];
  answers.versions = ALL; press('Undo', $('said')); await wait(); said.undo = [take(), text('said'), acted.length, left()]; answers.versions = { ...ALL, asks: ALL.asks.slice(1) }; press('Another track', acted[1].box); await wait(); said.other = [take(), text('said')];
  answers.same_track = 'The disk is full'; press('Same track', acted[0].box); await wait(); said.full = [text('said'), acted.length];
"""


class Rows(Page):
    """One row for each track. The questions are about two files that may be the same track."""
    _lists = playlists(several, ('0', 'Gigs', 0, '12'), ('1', 'Friday', 1, ''), ('2', 'New', 1, ''))
    _lists[1]['tracks'] = [p_[i] for i in (0, 3, 2, 1, 7)]      # the check found the WAV of B first, and the playlist has the MP3 first
    _more = dict(status=checked(several, _lists), versions=same, same_track='')
    pages = dict(rows=(ROWS, _more), after=('await wait(); const KEPT = structuredClone(answers.status.results[2]);' + AFTER, _more), asks=(ASKS, _more))

    def test_the_rows_come_together_when_the_sound_was_compared(self):
        """The one that was open or had the keyboard is still that track."""
        self.says('rows', apart=[9, 'All 9', ['2', '1', '1', '']], merged=[6, 'A - Under', True, True, True], focus=['A - Under', True], next='B - Twice', space=[['play', p_[3]]])

    def test_what_is_open_stays_when_it_does_not_fit_the_chip_anymore(self):
        """The FLAC was open under Lossless, and belongs to a fake. It leaves with the next chip."""
        self.says('rows', stays=['A Under', 'A - Under', 'fake', True, 'Lossless 0'], leaves='')

    def test_the_worst_file_that_is_used_there(self):
        """A - Loose is a fake too, but in no playlist. All tracks still counts its size."""
        every, upgrade = 'A Under, B Twice, C Maybe, D Maybe, E Other, Z First', 'Upgrade 2'
        self.says('rows', all=[[every, 'All 6', '6 tracks, 17 MB', upgrade], ['1', '1', '1', ''], chips('All 6', 'Fake 1', 'Below 320 1', '320 4')], fake='A Under', lossless='')
        self.says('rows', folder=[every, 'All 6', '6 tracks, 15 MB', upgrade], new=['A Under (Extended Mix), C Maybe, E Other', 'All 3', '3 tracks, 6 MB', 'Upgrade 0'])

    def test_two_in_one_playlist_are_one_row_in_the_place_of_the_first(self):
        self.says('rows', friday=['Z First, B Twice, A Under, D Maybe', 'All 4', '4 tracks, 9 MB', 'Upgrade 2'], sorted='A Under, B Twice, D Maybe, Z First')

    def test_the_search_finds_every_name_of_the_track(self):
        self.says('rows', search='B Twice')

    def test_upgrade_takes_the_file_of_the_row(self):
        self.says('rows', upgrade=[['upgrade', [r'D:\Music\B - Twice.mp3', r'D:\Music\A - Under.mp3'], '1']])

    def test_a_new_file_keeps_the_row(self):
        """After that, All tracks shows it or the other good one, but only one of them."""
        self.says('after', upgraded=[['A - New good AIFF everywhere'], True, 'A - New', ['', '', 'All 6']], asked=['A - New good AIFF everywhere'], later=['A - Under (Extended Mix) good AIFF everywhere'], undone=[['A - Under fake AIFF everywhere'], ['1', '1', 'All 6']])

    def test_a_new_file_that_may_be_another_version_stays_apart(self):
        self.says('after', doubt=2)

    def test_after_good_the_row_is_about_what_is_worse_now(self):
        self.says('after', good=[['A - Under (Extended Mix) low MP3 320 everywhere'], 'A - Under (Extended Mix)', ['', '', 'All 6']])

    def test_a_question_is_in_activity_and_changes_nothing_in_the_list(self):
        two = ' | Same track | Another track'
        self.says('asks', marks=['st good', '', chips('All 6', 'Fake 1', 'Below 320 1', '320 4')], left='2 need you',
                  asks=[['C - Maybe or D - Maybe | 2 versions, 3:46 and 3:48' + two, 'C - Maybe or E - Other | 2 versions, 3:46 and 3:20' + two], '2 need your ears', did('All 2', 'Needs you 2')])

    def test_both_files_are_on_the_right(self):
        self.says('asks', right=[True, ['2 | MP3 320, 1 MB | Maybe, 3:46. Gigs / New', '2 | MP3 320, 1 MB | D - Maybe, 3:48. Gigs / Friday'], ['Same track', 'Another track']], plays=[['play', p_[7]]], names=['Maybe, 3:46. Gigs / New', 'E - Other, 3:20. Gigs / New', 'E - Before. In no playlist'])

    def test_the_names_are_only_there_when_they_differ(self):
        """Without the artist when it's the same one, so that the end isn't cut off."""
        self.says('asks', alike=['C - Maybe', '3:48. Gigs / Friday'], artist=['C - Maybe or Maybe (Dub)', 'Maybe (Dub), 3:48. Gigs / Friday'])

    def test_the_answers(self):
        self.says('asks', gone=[1, '1 needs you', True], answer=[[['same_track', 'c|d', 'same']], "You said it's the same track.Undo", 1], undo=[[['same_track', 'c|d', '']], '', 2, '2 need you'],
                  other=[[['same_track', 'c|e', 'other']], "You said it's another track.Undo"], full=['The disk is full', 1])


class Versions(Page):
    pages = dict(focus=(FOCUS, dict(status=checked(twins, playlists(twins, ('1', 'Friday', 0, ''))), versions=dict(tracks=[[r['path'] for r in twins]], asks=[], files=[], cues={}, working=False))),
                 folder=(FOLDER, dict(status=checked(loose, folder=r'D:\Music\House'))),
                 all=('let asks_ = 0; const KIN = answers.versions, api_ = window.pywebview.api; window.pywebview.api = new Proxy({}, { get: (_, name) => { if (name === "versions") asks_++; return api_[name]; } });' + STEPS,
                      dict(status=checked(rows, playlists(rows, ('0', 'Gigs', 0, '12'), ('1', 'Friday', 1, ''), ('2', 'New', 1, ''))), versions=kin)))

    def test_every_file_with_its_playlists_and_cues(self):
        """The best one first. The library may write a path in capitals."""
        self.says('all', fake=[FLAC, FRIDAY, '1 | MP3 fake, 16 MB | Gigs / Friday and Gigs / New. 3 cues', '1 | M4A fake, 9 MB | In no playlist'], good=4)

    def test_the_one_of_the_row_stands_out(self):
        self.says('all', on=['MP3 fake', 'FLAC'])

    def test_each_one_can_be_played(self):
        self.says('all', play=[['play', r'D:\Music\A - Undertow.mp3']], words=r'Play D:\Music\A - Undertow (Original Mix).flac')

    def test_a_track_with_one_file_has_one_line(self):
        self.says('all', alone=[['1 | MP3 192, 5 MB | In no playlist. 1 cue'], []])

    def test_a_file_that_is_gone_has_no_line(self):
        """The playlists that need it are still there, also when the old file is the only one left."""
        self.says('all', gone=[[], ['1 | MP3 fake, 9 MB | In no playlist'], True])

    def test_it_looks_again_while_the_sound_is_compared(self):
        self.says('all', later=[1, 4], quiet=0, undo=1, olds=[0, 1])

    def test_nothing_is_asked_while_an_upgrade_works(self):
        """The sound isn't compared then. It asks once more when that's over."""
        self.says('all', meanwhile=0, after=1)

    def test_the_focus_stays_on_the_same_play_button(self):
        twin = [True, twins[1]['path']]
        self.says('focus', before=twin, percent=[True, twin], answer=[True, twin], closes=False)

    def test_a_download_in_a_folder_is_the_new_one(self):
        old = '1 | MP3 fake, 3 MB | House'
        self.says('folder', before=[old], aiff=['3 | AIFF | The new one', old], plays=[['play', r'D:\Loose\B.aiff']], mp3=['2 | MP3 | The new one', old])

    def test_a_folder_has_no_other_files(self):
        self.says('all', folder=[['1 | MP3 192, 5 MB | Deep'], 0])


if __name__ == '__main__':
    unittest.main()
