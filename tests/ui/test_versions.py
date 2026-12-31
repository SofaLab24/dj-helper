"""python -m unittest - Versions on the right side: all files of a track, where they are, and which one is meant."""
import unittest

from tests.ui.world import FAKE, MISSING, Page, checked, playlists, track

MB = 2 ** 20
rows = [track('A - Undertow.mp3', FAKE, level=128, lists='12', size=16 * MB), track('A - Undertow (Original Mix).flac', claims='FLAC lossless', kbps=1012, lists='1', size=47 * MB),
        track('B - Alone.mp3', claims='MP3 192', level=192, kbps=192, lists='', size=5 * MB), track('C - Gone.mp3', MISSING, '', 0, lists='2', seconds=0, kbps=0), track('C - Gone.wav', claims='WAV lossless', kbps=1411, lists='1', size=50 * MB)]
elsewhere = [dict(track('Undertow.mp3', size=17 * MB), path=r'D:\Copies\Undertow.mp3', copy='Friday (CDJ-2000)'), dict(track('A - old.m4a', FAKE, 'AAC 256', 128, kbps=256, size=9 * MB), copy='')]
kin = dict(tracks=[[rows[1]['path'], rows[0]['path'].upper().replace('MUSIC', 'Music'), *(f['path'] for f in elsewhere)], [rows[3]['path'], rows[4]['path']]], files=elsewhere, cues={r'd:\music\a - undertow.mp3': 3, r'd:\music\b - alone.mp3': 1}, working=False)
FLAC, FRIDAY = '3 | FLAC, 47 MB | Gigs / Friday', '2 | MP3 320, 17 MB | Copy Friday (CDJ-2000)'
STEPS = r'''
  const at_ = async name => { row(name).box.click(); await wait(); const x = lines_(); return x; }, on = () => [...$('draw').querySelectorAll('.file.on b')].map(b => b.textContent);
  said.fake = await at_('A - Undertow.mp3'); said.on = on(); played(2); said.play = take(); said.words = $('draw').querySelector('.file .play').getAttribute('aria-label');
  said.good = (await at_('A - Undertow (')).length; said.on.push(...on()); said.alone = [await at_('B'), on()]; said.gone = [await at_('C - Gone.mp3'), text('draw').includes('Gigs / New')];
  shut(); asks_ = 0; answers.versions = { tracks: [], files: [], cues: {}, working: true }; await askVersions(); await at_('A - Undertow.mp3'); const before = lines_().length;
  answers.versions = { ...KIN, working: false }; await wait(2100); said.later = [before, lines_().length]; const n = asks_; await wait(2100); said.quiet = asks_ - n;
  answers.versions = { ...KIN, tracks: [] }; answers.undo = []; await takeBack([row('B')]); await wait(); said.undo = asks_ - n;
  answers.status.folder = 'D:\\House'; answers.status.playlists = []; answers.status.results = [{ ...answers.status.results[2], lists: undefined, folder: 'Deep' }]; const m = asks_; begin(); await wait(100); said.folder = [await at_('B'), asks_ - m];
'''


class Versions(Page):
    pages = dict(all=('let asks_ = 0; const KIN = answers.versions, api_ = window.pywebview.api; window.pywebview.api = new Proxy({}, { get: (_, name) => { if (name === "versions") asks_++; return api_[name]; } });' + STEPS,
                      dict(status=checked(rows, playlists(rows, ('0', 'Gigs', 0, '12'), ('1', 'Friday', 1, ''), ('2', 'New', 1, ''))), versions=kin)))

    def test_every_file_with_its_playlists_and_cues(self):
        """The best one first. The library may write a path in capitals."""
        self.says('all', fake=[FLAC, FRIDAY, '1 | MP3 fake, 16 MB | Gigs / Friday and Gigs / New. 3 cues', '1 | M4A fake, 9 MB | In no playlist'], good=4)

    def test_the_one_of_the_row_stands_out(self):
        self.says('all', on=['MP3 fake', 'FLAC'])

    def test_each_one_can_be_played(self):
        self.says('all', play=[['play', r'D:\Music\A - Undertow.mp3']], words='Play FLAC')

    def test_a_track_with_one_file_has_one_line(self):
        self.says('all', alone=[['1 | MP3 192, 5 MB | In no playlist. 1 cue'], []])

    def test_a_file_that_is_gone_has_no_line(self):
        self.says('all', gone=[['3 | WAV, 50 MB | Gigs / Friday'], False])

    def test_it_looks_again_while_the_sound_is_compared(self):
        self.says('all', later=[1, 4], quiet=0, undo=1)

    def test_a_folder_has_no_other_files(self):
        self.says('all', folder=[['1 | MP3 192, 5 MB | Deep'], 0])


if __name__ == '__main__':
    unittest.main()
