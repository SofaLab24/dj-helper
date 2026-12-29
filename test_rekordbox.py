"""python -m unittest - makes small rekordbox libraries and reads them."""
import json
import os
import tempfile
import unittest

from sqlcipher3 import dbapi2 as sqlite

import rekordbox


class Library(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, 'rekordbox', 'master.db')
        os.mkdir(os.path.dirname(self.path))
        self.db = self.make(rekordbox.KEY)
        self.addCleanup(self.db.close)

    def make(self, key):
        db = sqlite.connect(self.path)
        db.execute(f"PRAGMA key='{key}'")
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript('''
            CREATE TABLE djmdPlaylist (ID, Name, ParentID, Attribute INTEGER, Seq INTEGER, rb_local_deleted DEFAULT 0);
            CREATE TABLE djmdContent (ID, FolderPath, rb_local_deleted DEFAULT 0);
            CREATE TABLE djmdSongPlaylist (PlaylistID, ContentID, rb_local_deleted DEFAULT 0);''')
        return db

    def playlist(self, i, name, parent='root', kind=0, seq=1, deleted=0):
        self.db.execute('INSERT INTO djmdPlaylist VALUES (?,?,?,?,?,?)', (i, name, parent, kind, seq, deleted))

    def track(self, i, path, *playlists, deleted=0):
        self.db.execute('INSERT INTO djmdContent VALUES (?,?,?)', (i, path, deleted))
        self.db.executemany('INSERT INTO djmdSongPlaylist (PlaylistID, ContentID) VALUES (?,?)', [(p, i) for p in playlists])

    def read(self):
        self.db.commit()
        return rekordbox.read(self.path)

    def test_playlists_keep_order_and_folders(self):
        self.playlist('2', 'Last', seq=2)
        self.playlist('1', 'Gigs', kind=1, seq=1)
        self.playlist('4', 'Saturday', parent='1', seq=2)
        self.playlist('3', 'Friday', parent='1', seq=1)
        playlists = self.read()[1]
        self.assertEqual([(p['full'], p['depth'], p['folder']) for p in playlists],
                         [('Gigs', 0, True), ('Gigs / Friday', 1, False), ('Gigs / Saturday', 1, False), ('Last', 0, False)])
        self.assertEqual(playlists[0]['holds'], ['1', '3', '4'])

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
        self.make('something else').close()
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


if __name__ == '__main__':
    unittest.main()
