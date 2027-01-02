"""python -m unittest - Upgrade and Get gig-ready in the window, when there is a better file of a track already."""
import unittest

from tests.ui.world import FAKE, GIG, Page, checked, playlists, track

SET = 'You kept both. Set the cues'
rows = [track('A - In use.mp3', FAKE, level=128, lists='1'), track('A - In use.flac', claims='FLAC lossless', kbps=900, lists='2'),
        track('B - In no playlist.mp3', FAKE, level=128, lists='1', tried='Nobody has a better one'),
        track('C - Kept.mp3', FAKE, level=128, lists='1', tried=SET), track('C - Kept.aiff', claims='AIFF lossless', kbps=1411, lists='2'),
        track('D - Good.mp3', lists='1'), track('D - Good.wav', claims='WAV lossless', kbps=1411, lists='2'),
        track('E - Loud fake.mp3', FAKE, lists='1', tried='Nobody has a better one'), track('E - Loud fake (2).mp3', lists='2'),
        track('F - In a copy.mp3', FAKE, level=128, lists='1', tried='Nobody has a better one'),
        track('G - Two.mp3', lists='1'), track('G - Two (2).mp3', lists='2')]
path = {r['name']: r['path'] for r in rows}
loose = [dict(track('B - In no playlist.aiff', claims='AIFF lossless', kbps=1411), copy=''), dict(track('F - In a copy.aiff', claims='AIFF lossless', kbps=1411), copy='Friday (CDJ-2000)')]
of = lambda letter: [r['path'] for r in [*rows, *loose] if r['name'][0] == letter]
versions = dict(tracks=[of(x) for x in 'ABCDEFG'], asks=[], said=[], files=loose, better=[r['path'] for r in rows if r['name'][0] in 'ABCD' and r['name'].endswith('.mp3')], cues={}, working=False)
STEPS = GIG + r'''
  const sent = () => take().map(([what, paths]) => [what, paths.map(p => p.split('\\').at(-1))]);
  go(playlists[0]); await wait(); said.all = [text('up'), $('up').title]; $('up').click(); await wait(); said.every = sent(); for (const r of all) { r.job = null; leave(r, r.tried); }
  go(playlists[0], 'mp3'); await wait(); said.small = text('up'); $('up').click(); await wait(); said.whole = sent(); for (const r of all) { r.job = null; leave(r, r.tried); }
  const many_ = rows = [...Array.from({ length: 90 }, () => row('A - In use.mp3')), ...Array.from({ length: 30 }, () => ({ ...row('G'), state: 'low', path: 'x' }))]; chip = 'all'; offer(); said.takes = $('up').title.split('. ')[2];
  refused = 'Wrong name or password'; await upgrade([row('A - In use.mp3')]); said.noLogin = [$('login').open, take().length]; await upgrade([row('A - In use.mp3'), row('G')]); said.login = [$('login').open, take().length]; $('cancel').click();
  for (const r of all) { r.job = null; leave(r, r.tried); }
  go(playlists[0]); await wait(); const under = () => [...$('gig').querySelectorAll('.tile > .sm')].at(-1).textContent, set = too => { answers.plan = { goal: goal({ into: 'here' }), copy: COPY, kind: 'CDJ-2000', tracks: [{ path: all[0].path, do: 'find', ...too && { too } }], size: 1, seconds: 3 }; };
  set(); await open(); said.changes = [under()]; $('gigClose').click(); await wait(); set([all[1].path]); await open(); said.changes.push(under());
  $('gig').querySelector('.start').click(); await wait(); said.gig = [$('login').open, take().map(c => c[0])];
  $('gigClose').click(); refused = '';
  const now_ = state => ({ state, text: '', playlist: '1', name: '', goal: { sound: 'upgrade', into: 'here' }, folder: '', kind: '', login: false, done: 0, total: 1, tracks: [] }), new_ = { ...all[1], box: null, job: null, path: 'D:\\Music\\A.aiff', name: 'A - In use.aiff' };
  answers.getting_ready = now_('working'); await follow(); tally = 0;
  answers.changed = [1, 0].map(i => ({ old: answers.status.results[i].path, new: !!i, how: i ? 'Converted' : 'Replaced', rows: [{ ...answers.status.results[i], lists: [], away: true }, { ...answers.status.results[1], path: new_.path, name: new_.name, lists: ['1', '2'] }] }));
  answers.getting_ready = now_('done'); await follow(); await wait(); said.over = text('said');
  answers.getting_ready = now_('working'); await follow(); answers.changed.push({ ...answers.changed.at(-1), new: false });
  answers.getting_ready = now_('done'); await follow(); await wait(); said.known = text('said');
  answers.changed = []; answers.status = { ...answers.status, folder: 'D:\\House', playlists: [], results: answers.status.results.filter(r => r.name === 'A - In use.mp3').map(({ lists, ...r }) => r) }; begin(); await wait(100); go(whole); await wait();
  take(); refused = 'Wrong name or password'; $('up').click(); await wait(); said.folder = [folder, all.filter(yours).length, $('login').open, take().length];
'''


class YoursUI(Page):
    pages = dict(main=(STEPS, dict(status=checked(rows, playlists(rows, ('1', 'Friday', 0, ''), ('2', 'Warm-up', 0, ''))), versions=versions)))

    def test_the_button_counts_a_track_with_a_better_file(self):
        """Also when nobody had it on Soulseek. Not what the owner kept, and not when only the file of a copy is better, or an MP3 320 that a loud fake gains nothing from."""
        self.says('main', every=[['upgrade', ['A - In use.mp3', 'B - In no playlist.mp3']]])
        self.assertEqual(self.said['main']['all'][0], 'Upgrade 2')

    def test_under_320_it_counts_an_mp3_with_a_lossless_twin_and_one_to_search(self):
        self.says('main', small='Upgrade 2', whole=[['upgrade', ['D - Good.mp3', 'G - Two.mp3']]])

    def test_only_searches_take_minutes(self):
        self.says('main', takes='At least 10 minutes')

    def test_no_login_without_a_search(self):
        self.says('main', noLogin=[False, 1], login=[True, 0], gig=[False, ['plan', 'plan', 'get_ready']])

    def test_a_folder_knows_nothing_from_the_library(self):
        self.says('main', folder=[r'D:\House', 0, True, 0])

    def test_a_track_counts_once_when_two_files_left(self):
        self.says('main', over='1 track upgraded. In rekordbox, select it and choose Analyze Track.')

    def test_a_file_that_rekordbox_had_already_needs_no_analysis(self):
        self.says('main', known='1 track upgraded.')

    def test_change_it_says_that_the_playlist_of_the_better_file_changes_too(self):
        self.says('main', changes=['Friday changes', 'Changes 2 playlists'])


if __name__ == '__main__':
    unittest.main()
