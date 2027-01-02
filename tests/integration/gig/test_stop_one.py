"""python -m unittest - one track of an upgrade, of Same file everywhere or of Convert is stopped in Activity, and the others go on."""
import os
import unittest
from unittest import mock

import settings
from check import realquality as q
from gig import convert, run
from tests.integration.gig.test_run_stop import NextToNewTracks
from tests.integration.gig.test_run_yours import Yours
from tests.pretend.gig import DULL, NEW, Gig

REKORDBOX = 'rekordbox.exe'


class OneOfThem(Gig):
    def waiting(self, *acts):
        """rekordbox is open, and one of these happens each time that the run looks again. It is closed after the last one."""
        left, closed = list(acts), run.replace.is_closed
        self.running.add(REKORDBOX)

        def is_closed():
            if self.api._gig and self.api._gig.state == 'rekordbox':
                left.pop(0)() if left else self.running.discard(REKORDBOX)
            return closed()
        patch = mock.patch.object(run.replace, 'is_closed', is_closed)
        patch.start()
        self.addCleanup(patch.stop)


class AnUpgrade(OneOfThem):
    def setUp(self):
        super().setUp()
        settings.save(player=NEW)
        self.more = self.add('More.flac', 'flac', '3', sound=DULL)
        self.somebody('More.flac', 'Found.flac', 'flac')
        self.api.library()
        self.before = self.orders()

    def up(self, *paths):
        self.assertEqual(self.api.upgrade(list(paths), '1'), '')
        return self.api.getting_ready()['state']

    def only_more(self):
        """More is upgraded, and Fake is where it was, as if nobody had pressed Upgrade."""
        self.assertEqual(self.orders()[:2], self.before[:2])
        self.assertNotIn('More.flac', self.order('3'))
        self.assertEqual([t['path'] for t in self.api.getting_ready()['tracks']], [self.more])
        self.assertEqual([(e['name'], e['state']) for e in self.api.activity()], [('More', 'done')])
        self.assertEqual(self.api.tried(), {})
        self.right()

    def test_while_it_is_looked_for(self):
        self.finder.meanwhile = lambda: self.api.stop_track(self.fake)
        self.assertEqual(self.up(self.fake, self.more), 'done')
        self.assertEqual((self.finder.dropped, self.finder.stops), (['Fake.flac'], 0))
        self.only_more()

    def test_while_it_waits_for_rekordbox(self):
        self.waiting(lambda: self.api.stop_track(self.fake))
        self.assertEqual(self.up(self.fake, self.more), 'done')
        self.only_more()
        self.finder.asked.clear()
        self.up(self.fake)
        self.assertEqual((self.finder.asked, 'Fake.flac' in self.order('1')), ([], False), 'the better version is still there')

    def test_the_last_one_takes_the_bar_away_right_then(self):
        seen = []

        def stop():
            self.api.stop_track(self.more)
            seen.append((self.api.getting_ready()['state'], self.api.getting_ready()['text']))
            self.api.stop_track(self.fake)
            seen.append((self.api.getting_ready()['state'], self.api.getting_ready()['text']))
        self.waiting(stop)
        self.assertEqual(self.up(self.fake, self.more), 'done')
        self.assertEqual(seen, [('rekordbox', run.replace.OPEN), ('working', '')])
        self.assertEqual((self.orders(), self.api.activity(), REKORDBOX in self.running), (self.before, [], True))

    def test_upgrade_again_right_after_that(self):
        """It gets its turn after the ones that are there already."""
        def again():
            self.finder.meanwhile = lambda: None
            self.api.stop_track(self.fake)
            self.assertEqual(self.api.upgrade([self.fake], '2'), '')
        self.finder.meanwhile = again
        self.assertEqual(self.up(self.fake, self.more), 'done')
        self.assertEqual(self.finder.asked, ['Fake.flac', 'More.flac', 'Fake.flac'])
        self.assertEqual([(e['name'], e['place']) for e in self.api.activity()], [('Fake', '2'), ('More', '1')])

    def test_a_question_stays_and_its_files_too(self):
        """The one with cues asks. What it needs can't be deleted, and the one that was stopped isn't needed anymore."""
        self.cues('Fake.flac')
        self.finder.meanwhile = lambda: self.waits() and (self.api.stop_track(self.fake), self.api.stop_track(self.more))
        self.assertEqual(self.up(self.fake, self.more), 'almost')
        self.assertEqual(self.waits(), {'Fake.flac': 'new'})
        needs = self.api._gig.needs()
        self.assertEqual((self.fake in needs, self.more in needs), (True, False))

    def test_one_that_is_in_already_keeps_undo(self):
        self.up(self.fake)
        before = self.orders()
        self.finder.meanwhile = lambda: self.api.stop_track(self.fake)
        self.up(self.more)
        self.assertEqual(self.orders()[:2], before[:2])
        self.assertNotIn('Fake.flac', self.order('1'))
        self.assertIsInstance(self.api.undo(os.path.join(self.music, 'Better.flac'), None), list)

    def test_a_gig_only_stops_as_a_whole(self):
        self.finder.meanwhile = lambda: self.api.stop_track(self.fake)
        self.assertEqual((self.ready()['state'], self.names()[-1]), ('done', 'Better.aiff'))

    def test_the_reminder_to_set_the_cues_stays_until_the_new_file_is_in(self):
        """Use new, and then it waits for rekordbox and is stopped."""
        self.api._rest(self.fake, run.SET)
        self.cues('Fake.flac')
        self.up(self.fake)
        self.waiting(lambda: self.api.stop_track(self.fake))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.tried(), self.orders()), ({self.fake: run.SET}, self.before))
        self.running.discard(REKORDBOX)
        self.up(self.fake)
        self.api.answer(self.fake, 'use')
        self.assertNotIn('Fake.flac', self.order('1'))
        self.assertEqual(self.api._memory().tried(self.fake), '')

    def test_use_new_counts_more_than_what_was_kept_before(self):
        """Also when it's stopped after the answer. Then the track can be upgraded again."""
        self.api._rest(self.fake, run.KEPT)
        self.cues('Fake.flac')
        self.up(self.fake)
        self.waiting(lambda: self.api.stop_track(self.fake))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.tried(), self.orders()), ({}, self.before))


class TheSameFile(Yours, OneOfThem):
    """Two fakes of a track get the AIFF of the same FLAC."""

    def setUp(self):
        super().setUp()
        self.second = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', '2', sound=DULL, kbps=320)
        self.look()

    def one_is_left(self):
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.has(os.path.basename(self.second)), self.has('Wren - Dusk.mp3')), ({'1': 1, '3': 1}, {'2': 1}, {}))
        self.right()

    def test_the_other_one_still_gets_it(self):
        """It's converted for both, so that goes on. The stopped one stays in its playlist, and one Undo takes the rest back."""
        real = convert.one

        def one(*job):
            self.api.stop_track(self.second)
            return real(*job)
        with mock.patch.object(convert, 'one', one):
            self.assertEqual(self.up(self.bad, self.second)['state'], 'done')
        self.assertEqual(len(self.converted), 1)
        self.one_is_left()
        self.api.undo(self.aiff, None)
        self.assertEqual((self.orders(), self.api.activity()), (self.before, []))
        self.right()

    def test_it_can_still_follow(self):
        self.waiting(lambda: self.api.stop_track(self.second))
        self.up(self.bad, self.second)
        self.one_is_left()
        self.up(self.second)
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.has(os.path.basename(self.second))), ({'1': 1, '2': 1, '3': 1}, {}))
        self.right()

    def test_pressed_again_while_the_other_one_waits(self):
        self.waiting(lambda: (self.api.stop_track(self.second), self.api.upgrade([self.second], '2')))
        self.up(self.bad, self.second)
        self.assertEqual((self.has('Wren - Dusk.aiff'), len(self.api.activity())), ({'1': 1, '2': 1, '3': 1}, 1))


class Everywhere(OneOfThem):
    """Same file everywhere, and Convert."""

    def setUp(self):
        super().setUp()
        self.wav, self.flac = self.add('Tin.wav', 'pcm_s16le', '1', '2'), self.add('Kolm.flac', 'flac', '1')
        self.mp3 = self.add('Kolm.mp3', 'libmp3lame', '3', kbps=320)
        self.api.library()
        self.before = self.orders()

    def test_while_it_waits_for_rekordbox(self):
        self.waiting(lambda: self.api.stop_track(self.flac))
        self.api.same_everywhere([[self.wav, []], [self.flac, [self.mp3]]], '1')
        self.assertEqual((self.order('1')[-2:], self.orders()[2]), (['Tin.aiff', 'Kolm.flac'], self.before[2]))
        self.assertEqual([e['what'] for e in self.api.activity()], ['convert'])
        self.right()

    def test_the_last_one_ends_the_wait(self):
        self.waiting(lambda: self.api.stop_track(self.wav))
        self.api.same_everywhere([[self.wav, []]], '1')
        self.assertEqual((self.api.getting_ready()['state'], REKORDBOX in self.running, self.orders()), ('done', True, self.before))

    def test_while_it_is_converted(self):
        """Only that conversion ends, and nothing of it stays behind."""
        real, left = convert.one, []

        def one(source, target, small):
            if source != self.wav:
                return real(source, target, small)
            self.api.stop_track(self.wav)
            i = convert._place[target + '.part']
            while not convert._off[i]:              # until it's told
                pass
            left.append(real(source, target, small))
            return left[0]
        for paths in ([self.wav, self.flac], [self.wav]):
            with self.subTest(paths), mock.patch.object(convert, 'one', one), mock.patch.object(q, 'WORKERS', 2):
                self.api.same_everywhere([[p, []] for p in paths], '1')
                self.assertEqual((self.api.getting_ready()['state'], left.pop(), self.halves()), ('done', 'stopped', []))
                self.assertEqual(self.order('1')[-2:], ['Tin.wav', 'Kolm.aiff'])
                self.assertFalse(os.path.exists(os.path.join(self.home, 'Tin.aiff')))
        self.right()

    def test_keep_both_that_waits(self):
        """Nothing was kept yet, so the next press asks again."""
        self.cues('Kolm.mp3', 3)
        self.api.same_everywhere([[self.flac, [self.mp3]]])
        self.waiting(lambda: self.api.stop_track(self.flac))
        self.api.answer(self.flac, 'keep', False, '3')
        self.assertEqual((self.orders(), self.api.tried(), self.api.activity()), (self.before, {}, []))
        self.running.discard(REKORDBOX)
        self.api.same_everywhere([[self.flac, [self.mp3]]])
        self.assertEqual(self.waits(), {'Kolm.flac': 'same'})

    def test_the_reminder_to_set_the_cues_stays_until_the_new_file_is_in(self):
        """The MP3 waits for its cues already, and another file of the track has some too."""
        other = self.add('Kolm (Extended Mix).mp3', 'libmp3lame', '2', kbps=320)
        self.cues('Kolm.mp3', 3)
        self.cues('Kolm (Extended Mix).mp3', 2)
        self.api.library()
        before = self.orders()
        self.api._rest(self.mp3, run.SET)
        self.api.same_everywhere([[self.flac, [self.mp3, other]]])
        self.assertEqual(self.waits(), {'Kolm.flac': 'same'})
        self.waiting(lambda: self.api.stop_track(self.flac))
        self.api.answer(self.flac, 'use')
        self.assertEqual((self.orders(), self.api.tried()), (before, {self.mp3: run.SET}))


class WithTheRealFinder(NextToNewTracks):
    def test_only_the_upgrade_ends(self):
        """Its unfinished download is thrown away, and the new track arrives."""
        state = self.both(lambda: self.api.upgrade([self.fake], '1'), lambda: self.api.stop_track(self.fake))
        self.assertEqual((state, self.new()['state'], self.order('1')[-1], self.api.activity()), ('done', 'found', 'Fake.flac', []))
        self.assertEqual(os.listdir(self.home), [os.path.basename(self.new()['new'])])


del NextToNewTracks, Yours                          # their own tests run where they are

if __name__ == '__main__':
    unittest.main()
