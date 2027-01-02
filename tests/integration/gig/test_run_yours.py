"""python -m unittest - an upgrade and a gig take the better file that the owner has already, without a search."""
import os
import shutil
import threading
import unittest
from unittest import mock

import files
import settings
from check import realquality as q
from gig import convert, run
from library import bin, versions
from tests.pretend.gig import DULL, NEW, NOISE, Gig, goal
from tests.sounds import content


class Yours(Gig):
    """Dusk.mp3 is a fake in Friday, and Dusk.flac is good and in Sunday. Nobody is logged in, so a search would ask for that."""

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(versions, 'threading', mock.Mock(wraps=threading, Thread=lambda target, args, daemon: mock.Mock(start=lambda: target(*args))))
        patch.start()
        self.addCleanup(patch.stop)
        self.login = None
        self.bad = self.add('Wren - Dusk.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.flac = self.add('Wren - Dusk.flac', 'flac', '3')
        self.aiff = os.path.join(self.music, 'Wren - Dusk.aiff')
        self.look()

    def look(self):
        """Another check, and then the sound of all files is compared."""
        self.api.library()
        self.api.versions()
        self.before = self.orders()
        self.compared.clear()

    def up(self, *paths, why=''):
        self.assertEqual(self.api.upgrade(list(paths) or [self.bad], '1'), why)
        return self.api.getting_ready()

    def has(self, name):
        """The playlists that have it, and how often."""
        return {i: n for i, order in zip('123', self.orders()) if (n := order.count(name))}

    def tried(self, *paths):
        return [self.api._memory().tried(p) for p in paths]

    def good_mp3(self, *playlists, name='Wren - Dusk (Original Mix).mp3', **more):
        path = self.add(name, 'libmp3lame', *playlists, kbps=320, **more)
        self.look()
        return path


    def add_to(self, playlist, track):
        self.change("INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, updated_at) "
                    f"SELECT 'more', '{playlist}', '{track}', 1 + (SELECT max(TrackNo) FROM djmdSongPlaylist WHERE PlaylistID = '{playlist}'), 0, 'x', 'x'")


class Upgrade(Yours):
    def test_it_goes_into_every_playlist_without_a_search(self):
        music = content(self.flac), files.stamp(self.flac), content(self.bad)
        self.assertEqual(self.up()['state'], 'done')
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.has('Wren - Dusk.flac'), self.has('Wren - Dusk.mp3')), ({'1': 1, '3': 1}, {}, {}))
        self.assertEqual((self.finder.asked, self.compared), ([], []), 'it is known to be the same')
        self.assertEqual((content(self.flac), files.stamp(self.flac), content(self.bad)), music)
        self.right()

    def test_one_undo_takes_all_of_it_back(self):
        self.up()
        self.assertEqual([(e['what'], e['name'], e['place'], e['was'], e['now'], e['path']) for e in self.api.activity()], [('upgrade', 'Wren - Dusk', '1', '1', '3', self.aiff)])
        self.reopened()
        self.assertIsInstance(self.api.undo(self.aiff, None), list)
        self.assertEqual((self.orders(), self.api.activity(), self.tried(self.bad, self.flac)), (self.before, [], [run.KEPT, '']))
        self.right()

    def test_the_old_fake_and_the_flac_can_go(self):
        self.up()
        with mock.patch.object(bin, 'holds', lambda path: True):
            self.assertEqual([(o['old'], o['stay'], o['why']) for o in self.api.old_versions()], [(self.flac, self.aiff, ''), (self.bad, self.aiff, '')])

    def test_a_fake_that_rekordbox_does_not_know_anymore_changes_nothing(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Wren - Dusk.mp3'", "DELETE FROM djmdContent WHERE ID = 'Wren - Dusk.mp3'")
        self.up()
        self.assertEqual((self.has('Wren - Dusk.flac'), self.has('Wren - Dusk.aiff'), self.row(self.bad)['text']), ({'3': 1}, {}, "It isn't in your rekordbox library"))

    def test_a_file_in_rekordbox_stays_where_it_is(self):
        """It's in another folder than the fake, and neither the upgrade nor Undo may move it."""
        other = os.path.join(self.tmp, 'Other folder')
        os.makedirs(other)
        good = self.add(os.path.join(other, 'Wren - Dusk.aiff'), 'pcm_s16be', '2')
        self.look()
        was = files.stamp(good)
        self.up()
        self.assertEqual(self.has('Wren - Dusk.aiff'), {'1': 1, '2': 1, '3': 1})
        self.assertEqual((files.stamp(good), os.path.exists(self.aiff)), (was, False))
        self.api.undo(good, None)
        self.assertEqual((files.stamp(good), self.orders()), (was, self.before))
        self.right()

    def test_a_file_that_rekordbox_does_not_know_anymore_is_not_moved(self):
        """The owner took it out of the collection since the check. So the next one gets its turn."""
        other = os.path.join(self.tmp, 'Other folder')
        os.makedirs(other)
        good = self.add(os.path.join(other, 'Wren - Dusk.aiff'), 'pcm_s16be', '2')
        self.look()
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID LIKE '%Other folder%'", "DELETE FROM djmdContent WHERE ID LIKE '%Other folder%'")
        self.up()
        self.assertTrue(os.path.isfile(good))
        self.assertEqual((self.has('Wren - Dusk.aiff'), os.path.isfile(self.aiff)), ({'1': 1, '3': 1}, True), 'it is the AIFF of the FLAC')

    def test_the_other_files_of_the_track_leave_too(self):
        small = self.good_mp3('2')
        self.up()
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.has(os.path.basename(small))), ({'1': 1, '2': 1, '3': 1}, {}))
        self.api.undo(self.aiff, None)
        self.assertEqual(self.orders(), self.before)

    def test_what_the_owner_kept_stays(self):
        small = self.good_mp3('2')
        for why in (run.KEPT, run.KEPT_BOTH, run.SET):
            with self.subTest(why):
                self.api._rest(small, why)
                self.up()
                self.assertEqual((self.has('Wren - Dusk.aiff'), self.has(os.path.basename(small)), self.tried(small)), ({'1': 1, '3': 1}, {'2': 1}, [why]))
                self.api.undo(self.aiff, None)

    def test_a_good_mp3_is_enough_for_a_fake_but_not_for_a_good_mp3(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Wren - Dusk.flac'", "DELETE FROM djmdContent WHERE ID = 'Wren - Dusk.flac'")
        os.remove(self.flac)
        small = self.good_mp3('2')
        another = self.good_mp3('3', name='Wren - Dusk (Extended Mix).mp3')
        self.up(another, why='login')
        self.assertEqual(self.up()['state'], 'done')
        self.assertEqual(self.has(os.path.basename(small)) or self.has(os.path.basename(another)), {'1': 1, '2': 1, '3': 1})
        self.assertEqual((self.finder.asked, self.converted), ([], []))

    def test_a_good_mp3_gets_the_lossless_one(self):
        small = self.good_mp3('2')
        self.up(small)
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.finder.asked), ({'1': 1, '2': 1, '3': 1}, []))

    def test_only_the_others_are_searched(self):
        self.assertEqual(self.api.upgrade([self.bad, self.fake], None), 'login')
        self.login = 'me', 'x'
        settings.save(player=NEW)
        self.assertEqual(self.up(self.bad, self.fake)['state'], 'done')
        self.assertEqual((self.finder.asked, self.has('Better.flac'), self.has('Wren - Dusk.aiff')), (['Fake.flac'], {'1': 1, '2': 1}, {'1': 1, '3': 1}))

    def test_it_is_in_before_the_search_is_over_also_when_it_joins(self):
        self.login, seen = ('me', 'x'), []
        small = self.good_mp3('2', name='Later.mp3', sound=DULL)
        self.add('Later.flac', 'flac', '3')
        self.look()

        def meanwhile():
            if not seen:
                self.api.upgrade([small], '2')
            seen.append((self.has('Wren - Dusk.aiff'), self.has('Later.aiff'), self.finder.state))
        self.finder.meanwhile = meanwhile
        self.up(self.bad, self.fake)
        self.assertIn(({'1': 1, '3': 1}, {'2': 1, '3': 1}, 'working'), seen)
        self.assertEqual(self.finder.asked, ['Fake.flac'])

    def test_one_that_cannot_be_converted_is_searched(self):
        self.login = 'me', 'x'
        settings.save(player=NEW)
        self.somebody('Wren - Dusk.mp3', 'Found.flac', 'flac')
        with mock.patch.object(convert, 'one', lambda *_: 'broken'):
            self.assertEqual(self.up()['state'], 'done')
        self.assertEqual((self.finder.asked, self.has('Found.flac'), self.has('Wren - Dusk.flac')), (['Wren - Dusk.mp3'], {'1': 1}, {'3': 1}))

    def test_a_version_that_was_chosen_counts_more(self):
        os.makedirs(self.home, exist_ok=True)
        chosen = shutil.copy(self.somebody('x', 'Chosen.aiff', 'pcm_s16be'), self.home)
        for how in ('chosen', 'found'):
            self.api._memory().keep(self.bad, how, chosen)
        self.api._checked.result(chosen)
        self.up()
        self.assertEqual((self.has('Chosen.aiff'), self.has('Wren - Dusk.flac')), ({'1': 1}, {'3': 1}))

    def test_what_was_found_before_comes_after_it(self):
        os.makedirs(self.home, exist_ok=True)
        found = shutil.copy(self.somebody('x', 'Found.aiff', 'pcm_s16be'), self.home)
        self.api._memory().keep(self.bad, 'found', found)
        self.up()
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.has('Found.aiff')), ({'1': 1, '3': 1}, {}))

    def test_cues_ask_first(self):
        self.cues('Wren - Dusk.mp3', 2)
        self.assertEqual((self.up()['state'], self.waits(), self.orders(), self.converted), ('almost', {'Wren - Dusk.mp3': 'new'}, self.before, []))
        self.assertEqual(self.row(self.bad)['text'], 'Has 2 cues, and they stay with the old track')
        self.api.answer(self.bad, 'use')
        self.assertEqual(self.has('Wren - Dusk.aiff'), {'1': 1, '3': 1})

    def test_cues_of_another_file_ask_too(self):
        self.cues('Wren - Dusk.flac', 2)
        self.up()
        self.assertEqual((self.row(self.bad)['text'], self.orders()), ('Another file of this track has 2 cues, and they stay with that file', self.before))
        self.api.answer(self.bad, 'keep')
        self.assertEqual((self.orders(), self.tried(self.bad)), (self.before, [run.KEPT]))

    def test_the_same_track_that_sounds_different_is_a_question(self):
        """The owner pressed Same track, but the sound says something else."""
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Wren - Dusk.flac'")
        self.other = True
        another = self.add('Wren - Night.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.add('Wren - Night.flac', 'flac', '3')
        self.look()
        self.up(another, why='login')
        pair = next(a['pair'] for a in self.api.versions()['asks'] if 'night' in a['pair'])
        self.api.same_track(pair, 'same')
        self.assertEqual((self.up(another)['state'], self.waits(), self.orders()), ('almost', {'Wren - Night.mp3': 'new'}, self.before))
        self.assertIn(run.OTHER, self.row(another)['text'])
        self.api.answer(another, 'use')
        self.assertEqual(self.has('Wren - Night.aiff'), {'1': 1, '3': 1})

    def test_two_bad_files_of_a_track_are_done_together(self):
        second = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', '2', sound=DULL, kbps=320)
        self.look()
        s = self.up(self.bad, second)
        self.assertEqual((s['state'], [(t['state'], t['text']) for t in s['tracks']]), ('done', [('ready', '')] * 2))
        self.assertEqual((self.has('Wren - Dusk.aiff'), len(self.api.activity())), ({'1': 1, '2': 1, '3': 1}, 1))

    def test_a_bad_file_that_is_still_searched_stays(self):
        """The good MP3 is enough for the fake, but not for the one that sounds like a 320 already."""
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Wren - Dusk.flac'", "DELETE FROM djmdContent WHERE ID = 'Wren - Dusk.flac'")
        os.remove(self.flac)
        loud = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', '2', kbps=320)
        small = self.good_mp3('3', name='Wren - Dusk (Extended Mix).mp3')
        self.cues(os.path.basename(small))          # so that it's the better one of the two
        self.look()
        self.login = 'me', 'x'
        self.assertEqual(self.up(self.bad, self.fake, loud)['state'], 'done')
        self.assertEqual((self.finder.asked, self.has(os.path.basename(small)), self.has(os.path.basename(loud))), (['Fake.flac', os.path.basename(loud)], {'1': 1, '3': 1}, {'2': 1}))
        self.assertIn('Nobody', self.row(loud)['text'])

    def test_nothing_waits_for_the_cues_of_a_file_that_left(self):
        self.api._rest(self.bad, run.SET)
        self.up()
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.tried(self.bad)), ({'1': 1, '3': 1}, ['']))


class StopWhileItCompares(Yours):
    """The AIFF from before has other tags now, so it's compared. Stop is pressed meanwhile."""

    def setUp(self):
        super().setUp()
        self.up()
        self.api.undo(self.aiff, None)
        there = os.path.join(self.home, 'Wren - Dusk.aiff')
        files.save(settings.beside('replaced.json'), **{os.path.normcase(self.flac): there})
        os.utime(there, ns=(2 * 10 ** 18, 2 * 10 ** 18))
        self.login = 'me', 'x'
        self.look()
        self.finder.asked.clear()
        self.pressed = []
        self.forget()

    def forget(self):
        """Nobody has compared the AIFF yet."""
        path = settings.beside('versions.json')
        files.save(path, **{pair: None for pair in files.load(path) if '.aiff' in pair})

    def stop(self, *_):
        self.pressed.append(1)
        self.api.stop_getting_ready()
        return True

    def stopped(self):
        """Nothing went into rekordbox, and the good file of the owner still counts."""
        self.assertEqual((len(self.pressed), self.api.getting_ready()['state'], self.orders(), [e for e in self.api.activity() if e['state'] == 'done']), (1, 'stopped', self.before, []))
        self.assertEqual([t.unfit for t in self.api._gig._all()], [set()] * len(self.api._gig._all()))

    def test_before_the_search(self):
        for path in (None, self.bad):           # alone, and with another one that has to be searched
            with self.subTest(search=not path), mock.patch.object(self.api, '_same', self.stop):
                self.pressed.clear()
                self.up(*([self.bad] if path else [self.bad, self.fake]))
                self.stopped()
                self.assertEqual(self.finder.asked, [])
                self.forget()

    def test_while_others_are_searched(self):
        """It joins an upgrade that is looking for another track."""
        self.finder.meanwhile = lambda: self.pressed or self.api.upgrade([self.bad], '1')
        with mock.patch.object(self.api, '_same', self.stop):
            self.up(self.fake)
        self.stopped()

    def test_right_before_it_goes_in(self):
        """The file changed after everything was ready."""
        put = self.api._gig.__class__._put

        def changed(gig, t):
            self.forget()
            with mock.patch.object(self.api, '_same', self.stop):
                put(gig, t)
        with mock.patch.object(run.Run, '_put', changed):
            self.up()
        self.stopped()


class Better(Yours):
    def found(self):
        return [os.path.basename(p) for p in self.api.versions()['better']]

    def test_the_page_knows_which_ones_need_no_search(self):
        self.assertEqual(self.found(), ['Wren - Dusk.mp3'])

    def test_not_for_a_file_that_no_player_takes(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Wren - Dusk.flac'", "DELETE FROM djmdContent WHERE ID = 'Wren - Dusk.flac'")
        os.remove(self.flac)
        odd = self.add('Wren - Dusk.ogg', 'libopus', '3', sr=48000, kbps=320)
        self.look()
        r = self.api._list.rows[odd]
        self.assertEqual((q.state(r), bool(r['problems']), self.found()), ('good', True, []))
        self.assertEqual(self.api.upgrade([self.bad], '1'), 'login')


class Cues(Yours):
    """A gig with Change it, for a player that needs an AIFF. Friday has the fake, and the FLAC with 8 cues too."""

    def setUp(self):
        super().setUp()
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12')")
        self.cues('Wren - Dusk.flac', 8)

    def both(self, flac_first=False):
        """Friday has both of them, in this order."""
        self.add_to('1', 'Wren - Dusk.flac')
        if flac_first:
            self.change("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 50 WHERE ContentID = 'Wren - Dusk.mp3'")
        self.look()

    def left(self):
        """Where the FLAC and its cues are."""
        return self.has('Wren - Dusk.flac'), self.api._cue_count(self.flac)

    def test_the_same_cues_ask_once(self):
        for flac_first in (False, True):
            with self.subTest(flac_first=flac_first):
                if flac_first:
                    self.doCleanups()
                    self.setUp()
                self.both(flac_first)
                self.assertEqual((self.ready(into='here')['state'], list(self.waits()), self.left()), ('almost', ['Wren - Dusk.flac'], ({'1': 1, '3': 1}, 8)))
                self.api.answer(self.flac, 'use')
                self.assertEqual((self.api.getting_ready()['state'], self.waits()), ('done', {}))
                self.assertEqual((self.has('Wren - Dusk.aiff'), self.has('Wren - Dusk.mp3'), self.left()), ({'1': 1, '3': 1}, {}, ({}, 8)))

    def test_keep_old_keeps_it_whatever_was_answered_first(self):
        for order in ((self.flac, self.bad), (self.bad, self.flac)):
            with self.subTest(os.path.basename(order[0])):
                if order[0] == self.bad:
                    self.doCleanups()
                    self.setUp()
                    order = self.bad, self.flac
                self.cues('Wren - Dusk.mp3')
                self.both()
                self.ready(into='here')
                self.assertEqual(sorted(self.waits()), ['Wren - Dusk.flac', 'Wren - Dusk.mp3'])
                self.assertEqual(self.row(self.bad)['text'], 'Has 1 cue, and it stays with the old track')
                for path in order:
                    self.api.answer(path, 'keep' if path == self.flac else 'use')
                self.assertEqual((self.api.getting_ready()['state'], self.left()), ('done', ({'1': 1, '3': 1}, 8)))
                self.assertEqual((self.has('Wren - Dusk.mp3'), self.has('Wren - Dusk.aiff')), ({}, {'1': 1}))

    def test_a_new_copy_asks_nothing_and_changes_no_playlist(self):
        self.both()
        self.assertEqual((self.ready()['state'], self.waits(), self.orders(), self.left()[1]), ('done', {}, self.before, 8))

    def test_the_owner_sees_the_cues_of_both_files(self):
        self.cues('Wren - Dusk.mp3')
        self.look()
        for start in (self.up, lambda: self.ready(into='here')):
            start()
            self.assertEqual(self.row(self.bad)['text'], 'Has 1 cue, and it stays with the old track. Another file of this track has 8 cues, and they stay with that file')
            self.assertEqual((self.has('Wren - Dusk.mp3'), self.has('Wren - Dusk.aiff'), self.left()), ({'1': 1}, {}, ({'3': 1}, 8)))
            self.api.stop_getting_ready()
        self.ready(into='here')
        self.api.answer(self.bad, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.has('Wren - Dusk.aiff'), self.left()), ('done', {'1': 1, '3': 1}, ({}, 8)))

    def test_two_fakes_ask_once_about_the_same_file(self):
        """The FLAC is only in Sunday. What the owner says at one of the fakes counts for the other one too."""
        second = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', '2', sound=DULL, kbps=320)
        self.look()
        self.up(self.bad, second)
        asked, = self.waits()
        self.assertEqual(self.left(), ({'3': 1}, 8))
        self.api.answer(next(p for p in (self.bad, second) if os.path.basename(p) == asked), 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.left(), self.has(asked)), ('done', ({'3': 1}, 8), {'1': 1} if asked == 'Wren - Dusk.mp3' else {'2': 1}))

    def test_every_file_that_loses_cues_is_mentioned(self):
        self.good_mp3('2')
        self.cues('Wren - Dusk (Original Mix).mp3', 3)
        self.up()
        self.assertEqual(self.row(self.bad)['text'], 'Other files of this track have 8 and 3 cues, and they stay with those files')

    def test_one_that_sounds_different_says_it_too_and_asks_once(self):
        self.other = True
        bad = self.add('Wren - Night.mp3', 'libmp3lame', '1', sound=DULL, kbps=320, cues=1)
        self.add('Wren - Night.flac', 'flac', '3', cues=5)
        self.look()
        self.api.same_track(next(a['pair'] for a in self.api.versions()['asks'] if 'night' in a['pair']), 'same')
        self.up(bad)
        self.assertEqual(self.row(bad)['text'], f'Has 1 cue, and it stays with the old track. Another file of this track has 5 cues, and they stay with that file. {run.OTHER}. Listen before you use it')
        self.assertEqual(self.orders(), self.before)
        self.api.answer(bad, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.has('Wren - Night.aiff'), self.has('Wren - Night.flac')), ('done', {'1': 1, '3': 1}, {}))


class Back(Yours):
    """Undo after a gig with Change it. Friday has two tracks: Dusk with the FLAC in the same playlist, and Night."""

    def setUp(self):
        super().setUp()
        self.night = self.add('Wren - Night.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.add('Wren - Night.flac', 'flac', '2')
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12', 'Wren - Dusk.flac')")
        self.add_to('1', 'Wren - Dusk.flac')
        self.look()
        self.before = self.sorted()

    def sorted(self):
        return [sorted(order) for order in self.orders()]

    def all_back(self):
        for e in self.api.activity():
            for path in e['paths']:
                self.assertIsInstance(self.api.undo(path, None, True), list)

    def test_undo_on_the_right_brings_back_the_whole_track(self):
        was = self.orders()
        self.assertEqual(self.ready(into='here')['state'], 'done')
        self.reopened()
        self.api.undo(self.aiff, None)
        self.assertEqual([self.has(f'Wren - {n}') for n in ('Dusk.mp3', 'Dusk.flac', 'Dusk.aiff', 'Night.aiff')], [{'1': 1}, {'1': 1}, {}, {'1': 1, '2': 1}])
        self.assertEqual(self.tried(self.bad, self.flac), [run.KEPT, ''], 'like after an upgrade')
        self.assertEqual(self.orders(), [[n.replace('Song.wav', 'Song.aiff').replace('Night.mp3', 'Night.aiff').replace('Night.flac', 'Night.aiff') for n in order] for order in was], 'and in the same place')

    def test_undo_all_brings_back_the_rest(self):
        for singles in ((), ('Dusk',), ('Dusk', 'Night')):
            with self.subTest(singles):
                self.ready(into='here')
                for name in singles:
                    self.api.undo(os.path.join(self.music, f'Wren - {name}.aiff'), None)
                self.reopened()
                self.all_back()
                self.assertEqual((self.sorted(), [e for e in self.api.activity() if e['what'] == 'gig']), (self.before, []))
                for path in (self.bad, self.night):
                    self.api._rest(path, '')
                self.look()
                self.before = self.sorted()

    def test_undo_while_the_gig_waits_for_an_answer(self):
        """Dusk is done and goes back, while Night still asks about its cues."""
        self.cues('Wren - Night.mp3', 2)
        for said in ('use', 'keep'):
            with self.subTest(said):
                self.assertEqual((self.ready(into='here')['state'], self.waits()), ('almost', {'Wren - Night.mp3': 'new'}))
                self.assertEqual(self.has('Wren - Dusk.aiff'), {'1': 1})
                self.assertIsInstance(self.api.undo(self.aiff, None), list)
                self.assertEqual((self.has('Wren - Dusk.mp3'), self.has('Wren - Dusk.flac'), self.waits()), ({'1': 1}, {'1': 1}, {'Wren - Night.mp3': 'new'}))
                self.api.answer(self.night, said)
                self.assertEqual((self.api.getting_ready()['state'], self.has('Wren - Dusk.aiff')), ('done', {}), 'it stays undone')
                self.assertEqual(self.has('Wren - Night.aiff'), {'1': 1, '2': 1} if said == 'use' else {})
                self.all_back()
                self.assertEqual((self.sorted(), [e for e in self.api.activity() if e['what'] == 'gig']), (self.before, []))
                for path in (self.bad, self.night):
                    self.api._rest(path, '')
                self.look()
                self.before = self.sorted()

    def test_a_gig_from_an_older_version(self):
        """It wrote down each change by itself. One Undo takes one of them back, and Undo all the rest."""
        with mock.patch.object(run.Run, '_group', lambda *_: ''):
            self.ready(into='here')
        self.reopened()
        self.api.undo(self.aiff, None)
        self.all_back()
        self.assertEqual((self.sorted(), self.api.activity()), (self.before, []))


class Ready(Yours):
    def test_change_it(self):
        """Also in a playlist that has both of them. Undo all brings everything back."""
        small = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', '2', kbps=320)
        self.look()
        self.add_to('1', 'Wren - Dusk.flac')
        self.look()
        self.assertEqual(self.api.get_ready('1', goal(into='here')), 'login', 'Fake.flac has nothing better')
        self.assertEqual(self.api.get_ready('1', goal(into='here'), alone=True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.has('Wren - Dusk.aiff'), self.finder.asked), ('done', {'1': 1, '2': 1, '3': 1}, []))
        self.assertEqual(self.has(os.path.basename(small)), {})
        entry, = [e for e in self.api.activity() if e['what'] == 'gig']
        for path in entry['paths']:
            self.assertIsInstance(self.api.undo(path, None, True), list)
        self.assertEqual((sorted(map(sorted, self.orders())), self.tried(self.bad, self.flac, small)), (sorted(map(sorted, self.before)), ['', '', '']))

    def test_two_fakes_ask_once_when_nothing_has_to_be_converted(self):
        """The better file is an AIFF or an MP3 320, and the second fake has 3 cues."""
        for name, codec, more in (('Wren - Noon.aiff', 'pcm_s16be', {}), ('Wren - Noon (Extended Mix).mp3', 'libmp3lame', dict(kbps=320))):
            with self.subTest(name):
                if more:
                    self.doCleanups()
                    self.setUp()
                first, second = (self.add(f'Wren - Noon{n}.mp3', 'libmp3lame', '1', sound=DULL, kbps=320, cues=c) for n, c in (('', 0), (' (Original Mix)', 3)))
                self.add(name, codec, '3', **more)
                self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12')")
                self.look()
                self.assertEqual((self.ready(into='here')['state'], self.waits()), ('almost', {os.path.basename(second): 'new'}))
                self.assertEqual((self.row(second)['text'], self.has(os.path.basename(second))), ('Has 3 cues, and they stay with the old track', {'1': 1}))
                self.assertEqual((self.has(os.path.basename(first)), self.has(name)), ({}, {'1': 1, '3': 1}))
                self.api.answer(second, 'use')
                self.assertEqual((self.api.getting_ready()['state'], self.has(os.path.basename(second)), self.has(name), self.api._cue_count(second)), ('done', {}, {'1': 1, '3': 1}, 3))

    def test_no_login_when_every_track_has_one(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12')")
        self.look()
        for more in (dict(into='here'), dict(), dict(sound='Lossless'), dict(sound='MP3 320')):
            with self.subTest(more):
                self.assertLess(self.api.plan('1', goal(**more))['seconds'], 60)
                self.assertEqual(self.ready(**more)['state'], 'done')
                self.assertEqual(self.finder.asked, [])
                if more.get('into') == 'here':
                    for path in self.api.activity()[0]['paths']:
                        self.api.undo(path, None, True)

    def test_a_new_copy(self):
        """It has the track once, although the playlist has the fake and the FLAC. The playlists stay as they are."""
        self.add_to('1', 'Wren - Dusk.flac')
        self.look()
        self.assertEqual(self.api.get_ready('1', goal(player=NEW), alone=True), '')
        self.assertEqual([n for n in self.names(of=f'Friday ({NEW})') if 'Dusk' in n], ['Wren - Dusk.aiff'])
        self.assertEqual(self.orders(), self.before)

    def test_use_new_is_remembered_for_the_next_copy(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12', 'Wren - Dusk.mp3')")
        self.other = True
        bad = self.add('Wren - Night.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.add('Wren - Night.flac', 'flac', '3')
        self.look()
        self.api.same_track(next(a['pair'] for a in self.api.versions()['asks'] if 'night' in a['pair']), 'same')
        self.assertEqual(self.ready()['state'], 'almost')
        self.assertIn('Wren - Night.mp3', self.names())
        self.api.answer(bad, 'use')
        self.reopened()
        self.assertEqual((self.ready()['state'], self.names()[-1]), ('done', 'Wren - Night.aiff'))

    def test_lossless_wants_a_lossless_one(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12', 'Wren - Dusk.flac')", "DELETE FROM djmdContent WHERE ID = 'Wren - Dusk.flac'")
        os.remove(self.flac)
        self.good_mp3('2')
        self.assertEqual(self.api.get_ready('1', goal('Lossless')), 'login')
        self.assertEqual(self.ready()['state'], 'done')
        self.assertIn('Wren - Dusk (Original Mix).mp3', self.names())

    def test_what_the_owner_kept_stays(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12')")
        self.look()
        before = self.orders()
        for why in (run.KEPT, run.KEPT_BOTH, run.SET):
            with self.subTest(why):
                self.api._rest(self.bad, why)
                self.ready(into='here', player=NEW)
                self.assertEqual((self.has('Wren - Dusk.mp3'), self.tried(self.bad), self.has('Wren - Dusk.aiff')), ({'1': 1}, [why], {}))

    def test_keep_both_goes_on_after_it(self):
        """The fake waits until the AIFF has its cues, and that stays so."""
        self.cues('Wren - Dusk.mp3', 2)
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12')")
        self.look()
        self.api.same_everywhere([[self.flac, [self.bad]]], '1')
        self.api.answer(self.flac, 'keep', False, '1')
        below = self.orders()
        self.assertEqual(self.tried(self.bad, self.flac), [run.SET, run.SET])
        self.ready(into='here')
        self.assertEqual((self.orders()[0], self.tried(self.bad, self.flac)), ([n.replace('Song.wav', 'Song.aiff') for n in below[0]], [run.SET, run.SET]))
        low = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', '2', kbps=128)
        self.look()
        self.up(low)
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.has('Wren - Dusk.mp3'), self.tried(self.bad, self.flac)), ({'1': 1, '2': 1}, {'1': 1}, [run.SET, run.SET]))

    def test_a_fake_for_the_ears_needs_no_login(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID IN ('Fake.flac', '12', 'Wren - Dusk.mp3')")
        path = self.add('Wren - Dusk (Original Mix).wav', 'pcm_s16le', '1', sr=22050, sound=NOISE[:, :NOISE.shape[1] // 2])
        self.look()
        self.ready(into='here')
        self.assertEqual(self.waits(), {os.path.basename(path): 'sound'})
        self.assertFalse(self.api.answer(path, 'fake')['login'])
        self.assertEqual((self.has('Wren - Dusk.aiff'), self.finder.asked), ({'1': 1, '3': 1}, []))

    def test_the_plan_knows_what_else_changes(self):
        row = next(t for t in self.api.plan('1', goal(into='here'))['tracks'] if t['path'] == self.bad)
        self.assertEqual((row['do'], sorted(map(os.path.normcase, set(row['too'])))), ('find', [os.path.normcase(self.flac)]))
        self.assertNotIn('too', next(t for t in self.api.plan('1', goal())['tracks'] if t['path'] == self.fake))


if __name__ == '__main__':
    unittest.main()
