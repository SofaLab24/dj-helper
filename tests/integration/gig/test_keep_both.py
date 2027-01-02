"""python -m unittest - Keep both: the new file goes right below the one with the cues, and waits there until it has them too."""
import os
import time
from unittest import mock

import files
import settings
from gig import run
from library import replace
from tests.pretend import library
from tests.pretend.gig import Gig


class KeepBoth(Gig):
    """Ferry.mp3 has 3 cues and is in Saturday and Sunday, in the middle of both. Ferry.flac is only in Friday."""

    def setUp(self):
        super().setUp()
        self.flac = self.add('Ferry.flac', 'flac', '1')
        self.mp3 = self.add('Ferry.mp3', 'libmp3lame', '2', '3', kbps=320)
        self.cues('Ferry.mp3', 3)
        self.add('Last.mp3', 'libmp3lame', '2', '3', kbps=320)
        self.new = os.path.join(self.music, 'Ferry.aiff')
        self.api.library()
        self.before = self.orders()

    def ask_about(self, winner, *olds):
        self.assertEqual(self.api.same_everywhere([[winner, list(olds)]], None), '')
        self.assertEqual(self.waits(), {os.path.basename(winner): 'same'})

    def keep(self, place=None):
        self.ask_about(self.flac, self.mp3)
        self.api.answer(self.flac, 'keep', False, place)

    def tried(self, *paths):
        return [self.api._memory().tried(p) for p in paths]

    def test_it_goes_below_the_mp3_in_the_playlist_where_it_was_pressed(self):
        self.keep('3')
        self.assertEqual(self.orders(), [*self.before[:2], ['Good.wav', 'Song.wav', 'Ferry.mp3', 'Ferry.aiff', 'Last.mp3']])
        self.assertEqual(self.tried(self.flac, self.mp3, self.new), [run.SET, run.SET, ''])
        self.assertEqual([(e['what'], e['place'], e['now'], e['path'], e['state']) for e in self.api.activity()], [('both', '3', '3', self.new, 'done')])
        self.assertEqual((self.row(self.flac)['text'], self.row(self.flac)['target']), (run.SET, self.new))
        self.assertEqual(self.api.changed(0)[-1]['twin'], self.mp3)
        self.right()

    def test_the_first_playlist_of_the_mp3_without_one_that_has_it(self):
        """None is for Activity and All tracks. The MP3 isn't in Friday, where the FLAC is."""
        for place in (None, '1'):
            with self.subTest(place):
                self.keep(place)
                self.assertEqual(self.orders(), [self.before[0], ['Song.wav', 'Fake.flac', 'Ferry.mp3', 'Ferry.aiff', 'Last.mp3'], self.before[2]])
                self.api.undo(self.new, None)

    def test_a_wav_that_is_converted(self):
        self.change("INSERT INTO djmdCue (ID, ContentID, created_at, updated_at) VALUES ('c', '11', 'x', 'x')")
        self.ask_about(self.song)
        self.api.answer(self.song, 'keep', False, '3')
        self.assertEqual(self.order('3'), ['Good.wav', 'Song.wav', 'Song.aiff', 'Ferry.mp3', 'Last.mp3'])
        self.assertEqual(self.tried(self.song, self.aiff), [run.SET, ''])
        self.change("INSERT INTO djmdCue (ID, ContentID, created_at, updated_at) SELECT 'd', ID, 'x', 'x' FROM djmdContent WHERE FileNameL = 'Song.aiff'")
        self.assertEqual(self.api.same_everywhere([[self.aiff, [self.song]]]), '')
        self.assertEqual([o.count('Song.aiff') for o in self.orders()], [1, 1, 1])
        self.assertNotIn('Song.wav', sum(self.orders(), []))
        self.right()

    def test_it_sounds_like_the_one_it_was_made_from(self):
        self.api.answer(self.flac, 'good')
        self.keep()
        self.assertEqual(self.api._list.rows[self.new]['said'], 'good')

    def test_undo(self):
        """Also after the app was closed."""
        self.keep('3')
        self.reopened()
        self.assertEqual(self.tried(self.mp3), [run.SET])
        rows = {r['path']: (r.get('away', False), r['tried'] if 'tried' in r else '') for r in self.api.undo(self.new, None)}
        self.assertEqual(rows, {self.new: (True, ''), self.flac: (False, run.KEPT_BOTH), self.mp3: (False, run.KEPT_BOTH)})
        self.assertEqual((self.orders(), self.api.activity(), os.path.isfile(self.new)), (self.before, [], False))
        self.right()

    def test_everywhere_and_back_in_two_steps(self):
        """Fewer cues are fine when the owner presses it, so it doesn't ask again."""
        self.keep('3')
        below = self.orders()
        self.assertEqual(self.api.same_everywhere([[self.new, [self.flac, self.mp3]]]), '')
        self.assertEqual(self.waits(), {})
        self.assertEqual(self.orders(), [[*self.before[0][:-1], 'Ferry.aiff'], ['Song.wav', 'Fake.flac', 'Ferry.aiff', 'Last.mp3'], ['Good.wav', 'Song.wav', 'Ferry.aiff', 'Last.mp3']])
        self.assertEqual(self.tried(self.mp3), [''], 'nothing waits for its cues anymore')
        self.right()
        self.reopened()
        self.api.undo(self.new, None)
        self.assertEqual((self.orders(), self.tried(self.mp3)), (below, [run.KEPT_BOTH]))
        self.right()
        self.api.undo(self.new, None)
        self.assertEqual((self.orders(), self.api.activity()), (self.before, []))
        self.right()

    def test_a_gig_converts_the_same_flac(self):
        """The AIFF is the one that gets the cues, so the reason of the FLAC isn't for it."""
        self.keep('3')
        self.ready('1', into='here')
        self.assertIn('Ferry.aiff', self.order('1'))
        self.assertEqual(self.tried(self.mp3, self.new), [run.SET, ''])

    def test_undo_with_only_one_file(self):
        """Nothing else is left then, so it's the old one that was kept. Also when it went everywhere in between, or the reminder was ended."""
        self.change("INSERT INTO djmdCue (ID, ContentID, created_at, updated_at) VALUES ('c', '11', 'x', 'x')")
        for name, between in (('right away', lambda: None), ('ended', lambda: self.api.keep_both([self.song])),
                              ('everywhere', lambda: (self.api.same_everywhere([[self.aiff, [self.song]]]), self.api.undo(self.aiff, None)))):
            with self.subTest(name):
                self.ask_about(self.song)
                self.api.answer(self.song, 'keep', False, '3')
                between()
                rows = self.api.undo(self.aiff, None)
                self.assertEqual((self.tried(self.song), rows[-1]['tried'], self.orders()), ([run.KEPT], run.KEPT, self.before))

    def test_which_undo_is_from_keep_both(self):
        self.keep('3')
        self.assertTrue(self.api._list.rows[self.new]['both'])
        self.reopened()
        self.assertTrue(self.api._list.rows[self.new]['both'])
        self.api.same_everywhere([[self.new, [self.flac, self.mp3]]])
        self.assertFalse(self.api._list.rows[self.new]['both'])

    def test_a_playlist_has_the_aiff_already(self):
        """Nothing is put in, so that works while rekordbox is open."""
        aiff = self.add('Ferry.aiff', 'pcm_s16be', '1')
        self.api.library()
        before = self.orders()
        self.ask_about(aiff, self.mp3)
        self.running.add('rekordbox.exe')
        self.api.answer(aiff, 'keep', False, '3')
        self.assertEqual((self.orders(), self.tried(aiff, self.mp3), self.row(aiff)['target'], self.row(aiff)['text']), (before, ['', run.SET], aiff, run.SET))

    def test_the_second_time_ends_it(self):
        self.keep()
        self.api.keep_both([self.flac, self.mp3, 'C:/not in the list.mp3'])
        self.assertEqual(self.tried(self.flac, self.mp3), [run.KEPT_BOTH] * 2)
        self.assertEqual(self.row(self.flac)['text'], run.KEPT_BOTH)

    def test_its_own_aiff_is_in_a_playlist_already(self):
        """The FLAC wins because of its cues, and what was made from it is one of the others. That one must not replace itself."""
        self.keep('3')
        self.api.keep_both([self.flac, self.mp3])
        self.assertEqual(self.api.same_everywhere([[self.flac, [self.new]]]), '')
        self.assertEqual((self.order('1')[-1], self.order('3')), ('Ferry.aiff', ['Good.wav', 'Song.wav', 'Ferry.mp3', 'Ferry.aiff', 'Last.mp3']))
        self.right()

    def test_the_cues_are_seen_while_rekordbox_is_open(self):
        self.keep('3')
        while self.api.versions()['working']:
            time.sleep(.02)
        self.assertFalse(self.api.library_changed())
        self.running.add('rekordbox.exe')
        db = library.connect(self.library)
        self.addCleanup(db.close)
        new, = db.execute("SELECT ID FROM djmdContent WHERE FileNameL = 'Ferry.aiff'").fetchone()
        for n in range(3):
            library.add(db, 'djmdCue', ID=f'new{n}', ContentID=new)
        db.commit()
        self.assertTrue(os.path.getsize(self.library + '-wal'))
        self.assertTrue(self.api.library_changed())
        before = self.orders()
        self.assertEqual(self.api.versions()['cues'][os.path.normcase(self.new)], 3)
        self.assertEqual((self.api.library_changed(), self.orders()), (False, before), 'it only reads')

    def test_stopped_while_it_waits_for_rekordbox(self):
        """Then it was never there, so nothing waits for its cues."""
        self.ask_about(self.flac, self.mp3)
        self.running.add('rekordbox.exe')
        looks = []

        def wait(seconds=None):
            looks.append(self.api.getting_ready()['state'])
            self.api.stop_getting_ready()
        with mock.patch.object(self.api._gig._wake, 'wait', wait):
            self.api.answer(self.flac, 'keep', False, '3')
        self.assertEqual((looks, self.orders(), self.tried(self.flac, self.mp3)), (['rekordbox'], self.before, ['', '']))

    def test_the_mp3_left_the_playlist_meanwhile(self):
        self.ask_about(self.flac, self.mp3)
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Ferry.mp3'")
        self.api.answer(self.flac, 'keep', False, '3')
        self.assertEqual(self.tried(self.mp3), [''])
        self.assertEqual([(e['state'], e['text']) for e in self.api.activity()], [('failed', 'The old track is not in this playlist anymore')])

    def test_a_damaged_list_of_kept_files(self):
        self.keep('3')
        path = settings.beside('undo.json')
        changes = files.load(path)
        changes[self.new][0]['kept'] = 5
        files.save(path, **changes)
        self.reopened()
        self.assertEqual(self.api.undo(self.new, None), [])
