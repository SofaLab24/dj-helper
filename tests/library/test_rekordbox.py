"""python -m unittest - makes small rekordbox libraries and reads them."""
import contextlib
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from library import rekordbox
from tests.library import world as library


class Library(unittest.TestCase):
    kind = 'slow'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, 'rekordbox', 'master.db')
        os.mkdir(os.path.dirname(self.path))
        self.db = library.make(self.path)
        self.addCleanup(self.db.close)

    def playlist(self, i, name, parent='root', kind=0, seq=1, deleted=0):
        library.add(self.db, 'djmdPlaylist', ID=i, Name=name, ParentID=parent, Attribute=kind, Seq=seq, rb_local_deleted=deleted)

    def track(self, i, path, *playlists, deleted=0):
        library.track(self.db, i, path, *playlists, deleted=deleted)

    def read(self):
        self.db.commit()
        return rekordbox.read(self.path)

    def test_the_newest_program(self):
        old, new = (os.path.join(self.tmp.name, v, 'rekordbox.exe') for v in ('6.8.6', '7.2.19'))
        for exe in (old, new):
            os.makedirs(os.path.dirname(exe))
            open(exe, 'w').close()
        found = {new: '7.2.19.0342', old: '6.8.6.0307', os.path.join(self.tmp.name, 'gone', 'rekordbox.exe'): '8.0', self.path: '9.0'}
        with mock.patch.object(rekordbox, '_installed', lambda: found):
            self.assertEqual(rekordbox.program(), new)
        with mock.patch.object(rekordbox, '_installed', dict):
            self.assertEqual(rekordbox.program(), '')

    def test_what_windows_knows_about_programs(self):
        place = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
        programs = {'Another one': dict(DisplayIcon='other.exe', DisplayVersion='1.0'), 'rekordbox 6.8.6': dict(DisplayIcon='6.exe'),
                    'rekordbox 7.2.19': dict(DisplayIcon='7.exe', DisplayVersion='7.2.19.0342')}
        keys = {place: programs, **{rf'{place}\{name}': values for name, values in programs.items()}}

        def look(found, name):
            if name not in found:
                raise FileNotFoundError(name)
            return found[name]
        registry = mock.Mock(HKEY_LOCAL_MACHINE='all users', QueryInfoKey=lambda key: (len(key), 1, 2), EnumKey=lambda key, i: list(key)[i],
                             OpenKey=lambda root, path: contextlib.nullcontext(look(keys if root == 'all users' else {}, path)),
                             QueryValueEx=lambda key, name: (look(key, name), 1))
        with mock.patch.object(rekordbox, 'winreg', registry):
            self.assertEqual(rekordbox._installed(), {'7.exe': '7.2.19.0342'})
            del keys[place]
            self.assertEqual(rekordbox._installed(), {})

    def test_playlists_keep_order_and_folders(self):
        self.playlist('2', 'Last', seq=2)
        self.playlist('1', 'Gigs', kind=1, seq=1)
        self.playlist('3', 'Saturday', parent='1', seq=2)
        self.playlist('4', 'Friday', parent='1', seq=1)
        playlists = self.read()[1]
        self.assertEqual([(p['full'], p['depth'], p['folder']) for p in playlists],
                         [('Gigs', 0, True), ('Gigs / Friday', 1, False), ('Gigs / Saturday', 1, False), ('Last', 0, False)])
        self.assertEqual(playlists[0]['holds'], ['1', '4', '3'])

    def test_cues(self):
        self.track('10', 'C:/Music/Žąsis.mp3')
        self.track('11', 'C:/Music/none.mp3')
        self.track('12', 'C:/Music/deleted.mp3', deleted=1)
        self.track('13', r'C:\Music\Žąsis.mp3')
        for i, (track, deleted) in enumerate((('10', 0), ('10', 0), ('10', 1), ('12', 0), ('13', 0), ('99', 0))):
            library.add(self.db, 'djmdCue', ID=str(i), ContentID=track, rb_local_deleted=deleted)
        self.db.commit()
        self.assertEqual(rekordbox.cues(self.path), {r'C:\Music\Žąsis.mp3': 3}, 'also while it is open here')
        with self.assertRaises(RuntimeError):
            rekordbox.cues(self.path + 'x')

    def test_tracks_know_their_playlists(self):
        self.playlist('1', 'A', seq=1)
        self.playlist('2', 'B', seq=2)
        self.track('10', 'C:/Music/Žąsis & 100% é.mp3', '2', '1', '1')
        self.track('11', 'D:/none.wav')
        self.assertEqual(self.read()[0], {r'C:\Music\Žąsis & 100% é.mp3': ['1', '2'], r'D:\none.wav': []})

    def test_same_file_twice_is_one_track(self):
        self.playlist('1', 'A', seq=1)
        self.playlist('2', 'B', seq=2)
        self.track('10', 'C:/a.mp3', '1')
        self.track('11', 'C:/a.mp3', '2')
        self.assertEqual(self.read()[0], {r'C:\a.mp3': ['1', '2']})

    def test_deleted_things_are_left_out(self):
        self.playlist('1', 'Gone', deleted=1)
        self.track('10', 'C:/a.mp3', '1')
        self.track('11', 'C:/b.mp3', deleted=1)
        self.assertEqual(self.read(), ({r'C:\a.mp3': []}, []))

    def test_a_track_that_was_taken_out_of_a_playlist(self):
        self.playlist('1', 'A')
        self.track('10', 'C:/a.mp3', '1')
        self.track('11', 'C:/b.mp3', '1')
        self.db.execute("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = '10'")
        tracks, playlists = self.read()
        self.assertEqual((tracks, playlists[0]['tracks']), ({r'C:\a.mp3': [], r'C:\b.mp3': ['1']}, [r'C:\b.mp3']))

    def test_tracks_in_the_order_of_the_playlist(self):
        self.playlist('1', 'A')
        for i, n in (('10', 3), ('11', 1), ('12', 2)):
            self.track(i, f'C:/{i}.mp3')
            library.add(self.db, 'djmdSongPlaylist', ID=i, PlaylistID='1', ContentID=i, TrackNo=n)
        library.add(self.db, 'djmdSongPlaylist', ID='again', PlaylistID='1', ContentID='11', TrackNo=4)
        self.assertEqual(self.read()[1][0]['tracks'], [rf'C:\{i}.mp3' for i in (11, 12, 10, 11)])

    def test_smart_playlists_and_what_is_in_a_deleted_folder_are_left_out(self):
        self.playlist('1', 'Smart', kind=4)
        self.playlist('2', 'Old gigs', kind=1, deleted=1)
        self.playlist('3', 'Friday', parent='2')
        self.track('10', 'C:/a.mp3', '1', '3')
        self.assertEqual(self.read(), ({r'C:\a.mp3': []}, []))

    def test_streaming_tracks_and_samples_are_left_out(self):
        self.playlist('1', 'A')
        self.track('10', 'soundcloud:tracks:123', '1')
        self.track('11', '/v4/catalog/tracks/456/', '1')
        self.track('12', 'C:/Users/x/Music/rekordbox/Sampler/OSC/horn.wav')
        self.track('13', 'C:/Users/x/Music/PioneerDJ/Sampler/kick.wav', '1')
        self.assertEqual(self.read()[0], {r'C:\Users\x\Music\PioneerDJ\Sampler\kick.wav': ['1']})

    def test_reads_changes_while_rekordbox_is_open(self):
        self.playlist('1', 'Before')
        self.read()
        self.playlist('2', 'Just added', seq=2)     # the connection stays open, so this is only in the -wal file
        self.assertEqual([p['name'] for p in self.read()[1]], ['Before', 'Just added'])
        self.assertTrue(os.path.getsize(self.path + '-wal'))

    def copying(self, *then):
        """-> what is read when rekordbox does the next of these each time that a file was copied, and how often it waited"""
        real, todo = shutil.copyfile, iter(then)

        def copied(source, target):
            real(source, target)
            next(todo, lambda: None)()
        with mock.patch('shutil.copyfile', copied), mock.patch('time.sleep') as slept:
            return self.read(), [c.args for c in slept.call_args_list]

    def moves(self, i):
        """rekordbox adds a track and moves its changes into the library."""
        def do():
            other = library.connect(self.path)
            library.track(other, i, f'C:/{i}.mp3', '1')
            other.commit()
            self.assertEqual(other.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0], 0)
            other.close()
        return do

    def test_rekordbox_moves_its_changes_while_they_are_copied(self):
        self.playlist('1', 'A')
        self.track('10', 'C:/10.mp3', '1')
        for i, before in (('11', ['10']), ('12', ['10', '11'])):        # everything is in the -wal file, then nothing
            (tracks, playlists), waited = self.copying(self.moves(i))
            want = [rf'C:\{n}.mp3' for n in (*before, i)]
            self.assertEqual((tracks, playlists[0]['tracks'], waited), (dict.fromkeys(want, ['1']), want, [(.2,)]))

    def test_rekordbox_is_closed_while_the_library_is_copied(self):
        self.playlist('1', 'A')

        def close():
            self.moves('10')()
            self.db.close()
            self.assertFalse(os.path.exists(self.path + '-wal'))
        for then in ((lambda: None, close), (close,)):              # after the -wal file was copied, and before
            (tracks, _), waited = self.copying(*then)
            self.assertEqual((tracks, len(waited)), ({r'C:\10.mp3': ['1']}, 1))
            self.db = library.connect(self.path)
            self.addCleanup(self.db.close)
            self.db.execute('DELETE FROM djmdContent')
            self.db.execute('DELETE FROM djmdSongPlaylist')

    def test_a_library_that_never_stops_changing(self):
        self.playlist('1', 'A')
        self.db.commit()
        self.moves('10')()
        (tracks, playlists), waited = self.copying(*(do for i in range(20, 30) for do in (self.moves(str(i)), lambda: None)))
        self.assertEqual(waited, [(.2,)] * 4)
        self.assertEqual(playlists[0]['tracks'], [rf'C:\{i}.mp3' for i in (10, 20, 21, 22, 23)], 'as it was at the last try')

    def test_library_stays_untouched(self):
        self.track('10', 'C:/a.mp3')
        self.db.commit()
        self.db.close()
        with open(self.path, 'rb') as f:
            before = f.read()
        rekordbox.read(self.path)
        with open(self.path, 'rb') as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(os.listdir(os.path.dirname(self.path)), ['master.db'])

    def test_other_key_gives_a_clear_message(self):
        self.db.close()
        os.remove(self.path)
        library.make(self.path, 'something else').close()
        with self.assertRaisesRegex(RuntimeError, "can't read this rekordbox library"):
            rekordbox.read(self.path)

    def test_finds_a_moved_library(self):
        self.assertEqual(rekordbox.find(self.tmp.name), self.path)
        moved = os.path.join(self.tmp.name, 'moved.db')
        open(moved, 'w').close()
        os.makedirs(os.path.join(self.tmp.name, 'rekordboxAgent', 'storage'))
        with open(os.path.join(self.tmp.name, 'rekordboxAgent', 'storage', 'options.json'), 'w') as f:
            json.dump({'options': [['db-path', moved], ['port', '1']]}, f)
        self.assertEqual(rekordbox.find(self.tmp.name), moved)
        os.remove(moved)
        self.assertIsNone(rekordbox.find(self.tmp.name))
