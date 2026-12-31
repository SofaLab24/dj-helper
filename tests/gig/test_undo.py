"""python -m unittest - Undo after the app was closed: undo.json next to the settings remembers what was replaced."""
import json
import os
import shutil
import unittest
from unittest import mock

import files
import settings
from check import realquality as q
from library import replace
from tests.gig.world import NEW, Gig
from tests.library import world as library


class Undo(Gig):
    """Fake.flac became Better.flac in two playlists, and the app was closed after that."""

    def setUp(self):
        super().setUp()
        settings.save(player=NEW)
        self.before, self.memory = self.orders(), settings.beside('undo.json')
        self.there, self.converted_one = (os.path.join(self.music, n) for n in ('Better.flac', 'Better.aiff'))

    def upgraded(self, path=''):
        self.assertEqual(self.api.upgrade([path or self.fake], None), '')
        self.assertEqual(self.api.getting_ready()['state'], 'done')
        self.reopened()

    def without_the_fake(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Fake.flac'")
        self.api.library()
        self.before = self.orders()

    def back(self, path, playlists=None):
        rows = self.api.undo(path, playlists)
        self.assertIsInstance(rows, list, rows)
        self.right()
        return rows

    def test_an_upgrade(self):
        self.upgraded()
        r = self.api._list.rows[self.there]
        self.assertEqual((r['became'], r['undo'], r['was']), ('Replaced', [['1', '2']], dict(name='Fake.flac', state='fake', path=self.fake)))
        gone, old = self.back(self.there)
        self.assertEqual((gone['away'], old['path'], old['state'], old['lists'], old['back'], old['undo']), (True, self.fake, 'fake', ['1', '2'], True, []))
        self.assertEqual((self.orders(), os.listdir(self.home), files.load(self.memory)), (self.before, ['Better.flac'], {}))
        self.reopened()
        self.assertEqual(self.api._list.rows[self.fake]['lists'], ['1', '2'])

    def test_a_converted_track(self):
        self.without_the_fake()
        self.shrink('2')
        self.reopened()
        r = self.api._list.rows[self.song_mp3]
        self.assertEqual((r['became'], r['undo'], r['was']), ('Converted', [['2']], dict(name='Song.wav', state='good', path=self.song)))
        self.assertEqual(self.api.undo(self.song_mp3, ['1']), [], 'nothing was changed there')
        self.back(self.song_mp3, ['2'])
        self.assertEqual(self.orders(), self.before)

    def test_a_chain(self):
        """Friday keeps the one in the middle."""
        small = os.path.join(self.music, 'Better.mp3')
        self.ready('2', into='here', sound='MP3 320')
        self.assertEqual((self.order('2'), self.order('1')[3]), (['Song.mp3', 'Better.mp3'], 'Better.flac'))
        self.reopened()
        self.assertFalse(self.api._list.can_leave(self.there), 'the other one needs it')
        self.assertEqual([r['path'] for r in self.back(small)], [small, self.there])
        self.assertEqual((self.order('2')[1], self.api._list.rows[self.there]['undo'], self.api._list.rows[self.there]['became']), ('Better.flac', [['1', '2']], 'Replaced'))
        self.reopened()
        self.back(self.there)
        self.assertEqual((self.order('2')[1], self.order('1')), ('Fake.flac', self.before[0]))
        self.assertEqual(sorted(os.listdir(self.home)), ['Better.flac', 'Better.mp3'])

    def test_a_chain_where_the_middle_one_is_in_no_playlist(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID = '1' AND ContentID = 'Fake.flac'")
        self.api.library()
        self.ready('2', into='here', player='CDJ-2000')
        self.reopened()
        self.assertNotIn(self.there, self.shown()[0], 'it was replaced too')
        middle = self.back(self.converted_one)[1]
        self.assertEqual((middle['path'], middle['became'], middle['undo'], middle['was']['name']), (self.there, 'Replaced', [['2']], 'Fake.flac'))
        self.back(self.there)
        self.assertEqual(self.order('2'), ['Song.aiff', 'Fake.flac'])

    def test_the_first_of_two_changes(self):
        """The second one didn't put it into the collection, but it still knows that we did."""
        self.without_the_fake()
        self.shrink('1')
        self.shrink('2')
        self.assertEqual(self.api.undo(self.song_mp3, ['1'])[0]['undo'], [['2']])
        self.reopened()
        self.back(self.song_mp3)
        self.back(os.path.join(self.music, 'Good.mp3'))
        self.assertEqual((self.orders(), os.path.exists(self.song_mp3)), (self.before, False))

    def test_the_new_one_was_moved_in_the_playlist(self):
        self.upgraded()
        self.change("UPDATE djmdSongPlaylist SET TrackNo = 9 WHERE ID = '1-1'")
        self.reopened()
        self.back(self.there)
        self.assertEqual(self.orders(), [['Song.wav', 'gone.mp3', 'Fake.flac', 'Good.wav'], *self.before[1:]])

    def test_the_new_one_left_a_playlist(self):
        self.upgraded()
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID = '1' AND TrackNo = 4")
        self.reopened()
        old = self.back(self.there)[1]
        self.assertEqual((old['lists'], self.orders()), (['2'], [['Good.wav', 'Song.wav', 'gone.mp3'], *self.before[1:]]))

    def test_the_new_one_was_analyzed(self):
        self.upgraded()
        self.change("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL = 'Better.flac'")
        self.reopened()
        self.back(self.there)
        self.assertEqual((self.orders(), os.path.isfile(self.there)), (self.before, True))

    def test_the_old_one_was_deleted_from_the_collection(self):
        self.upgraded()
        after = self.orders()
        self.change("DELETE FROM djmdContent WHERE ID = 'Fake.flac'")
        self.reopened()
        self.assertEqual(self.api.undo(self.there, None), 'The old track is not in your rekordbox library anymore')
        self.assertEqual(self.orders(), after)

    def test_the_old_file_is_gone_and_comes_back(self):
        self.upgraded()
        away = os.path.join(self.tmp, 'away.flac')
        shutil.move(self.fake, away)
        self.assertIn('The old file is gone', self.api.undo(self.there, None))
        self.reopened()
        r = self.api._list.rows[self.there]
        self.assertEqual((r['became'], r['was'], r['undo'], self.api.undo(self.there, None)), ('', None, [], []))
        shutil.move(away, self.fake)
        self.api.library()
        self.assertEqual(self.api._list.rows[self.there]['undo'], [['1', '2']])
        self.back(self.there)
        self.assertEqual(self.orders(), self.before)

    def test_the_old_file_was_gone_before(self):
        self.somebody('gone.mp3', 'Found.flac', 'flac')
        self.api.upgrade([self.gone], None)
        self.api.answer(self.gone, 'use')
        self.reopened()
        found = os.path.join(self.music, 'Found.flac')
        self.assertEqual((self.api._list.rows[found]['undo'], self.api._list.rows[found]['was']), ([['1']], dict(name='gone.mp3', state='broken', path='')))
        self.back(found)
        self.assertEqual(self.orders(), self.before)

    def test_play_the_old_one(self):
        self.upgraded()
        with mock.patch.object(os, 'startfile') as start:
            self.api.play(self.fake)
        start.assert_called_once_with(self.fake)

    def test_what_the_owner_said_about_the_old_one(self):
        path = self.add('Unsure.wav', 'pcm_s16le', '3', sr=22050)
        self.somebody('Unsure.wav', 'Sure.flac', 'flac')
        self.api.library()
        self.api.answer(path, 'fake')
        self.upgraded(path)
        self.assertEqual(self.api._list.rows[os.path.join(self.music, 'Sure.flac')]['was']['state'], 'fake')

    def test_the_app_judges_differently_now(self):
        """Then the old ones are checked again, all of them at once."""
        self.upgraded()
        os.remove(settings.beside('checked.json'))
        with mock.patch.object(q, 'scan', side_effect=lambda paths, stop=None: map(q.analyze, paths)) as scan:
            self.reopened()
        self.assertEqual((scan.call_args_list[0].args[0], self.api._list.rows[self.there]['was']['state']), ([self.fake], 'fake'))

    def test_the_check_was_stopped_before_the_old_one(self):
        self.upgraded()
        os.remove(settings.beside('checked.json'))
        with mock.patch.object(q, 'scan', lambda paths, stop=None: [q.analyze(p) for p in paths if p == self.there]):
            self.reopened()
        self.assertEqual((self.api._list.rows[self.there]['undo'], self.api._list.rows[self.there]['was']), ([['1', '2']], None))
        self.assertEqual(self.api.undo(self.there, None)[1]['state'], 'fake')
        self.assertEqual(self.orders(), self.before)

    def test_another_folder_was_checked_during_the_upgrade(self):
        self.finder.meanwhile = lambda: self.api._list.folder == self.shelf or self.api.scan(self.shelf)
        self.api.upgrade([self.fake], None)
        self.finder.meanwhile = lambda: None
        self.api.library()
        self.assertEqual(self.api._list.rows[self.there]['undo'], [['1', '2']])
        self.back(self.there)
        self.assertEqual(self.orders(), self.before)

    def test_it_can_not_be_written_down(self):
        real = files.save

        def save(path, **changes):
            if path == self.memory:
                raise OSError('disk full')
            real(path, **changes)
        with mock.patch.object(files, 'save', save):
            self.api.upgrade([self.fake], None)
            self.back(self.there)
        self.assertEqual(self.orders(), self.before)

    def test_a_damaged_memory(self):
        self.upgraded()
        with open(self.memory, encoding='utf-8') as f:
            good, = json.load(f)[self.there]
        wrong = [None, 5, 'x', [], {}, *({k: v for k, v in good.items() if k != left} for left in good),
                 *({**good, k: v} for k, v in (('library', 5), ('old', 5), ('old', 'Fake.flac'), ('old', 'C:/a\0.mp3'), ('old', r'C:\Windows\notepad.exe'), ('stamp', 5), ('stamp', [1]), ('stamp', ['1', 2]),
                                               ('how', 'Else'), ('lists', 'x'), ('lists', [1]), ('places', 5), ('places', [['1', 1, '2']]), ('places', [['1', '1', '2', True]]), ('places', [[1, 1, '2', True]]),
                                               ('places', [['1', 1, 2, True]]), ('places', [['1', 1, '2', 1]]), ('lost', 5), ('lost', [[good['old']]]), ('lost', [['C:/x.mp3', []]]), ('lost', [[good['old'], 5]]), ('added', 1)))]
        for text in ('', 'half {', '[]', '5', *(json.dumps({self.there: entry}) for entry in (5, 'x', {}, None, *([w] for w in wrong)))):
            with self.subTest(text):
                files.write(self.memory, text)
                self.reopened()
                r = self.api._list.rows[self.there]
                self.assertEqual((self.api._list.error, r['became'], r['undo'], self.api.undo(self.there, None)), ('', '', [], []))
        files.write(self.memory, json.dumps({self.there: [*wrong, good]}))
        self.reopened()
        self.back(self.there)
        self.assertEqual(self.orders(), self.before)

    def test_two_libraries_with_the_same_files(self):
        second = os.path.join(self.tmp, 'second.db')
        db = library.connect(self.library)
        db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        db.close()
        shutil.copyfile(self.library, second)
        self.upgraded()
        settings.save(library=second)
        self.api.library()
        self.assertEqual((self.api._list.changes, self.api.undo(self.there, None)), ({self.there: []}, []))
        new, _, places = replace.put(second, self.fake, self.there, settings.beside('Library copies'))
        self.api._list.now_is(self.fake, self.api._checked.result(new), True, places[:1], 'Replaced')
        self.assertEqual([c['library'] for c in files.load(self.memory)[self.there]], [self.library, second])
        self.reopened()
        self.assertEqual([c['library'] for c in self.api._list.changes[self.there]], [second])
        settings.save(library=None)
        self.api.library()
        self.assertEqual(self.api._list.rows[self.there]['undo'], [['1', '2']])
        self.back(self.there)
        self.assertEqual((self.orders(), [c['library'] for c in files.load(self.memory)[self.there]]), (self.before, [second]))


if __name__ == '__main__':
    unittest.main()
