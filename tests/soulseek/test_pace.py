"""python -m unittest - never too fast for Soulseek, for better versions and for searches by hand, and what happens when the connection is lost."""
import os
import time
from unittest import mock

from soulseek import Finder, finder, memory, network
from tests.soulseek.world import ByHand, Finding, PretendNetwork


class Pace(Finding):
    LINES = [f'Artist - Track {c}' for c in 'abcdef']

    def gaps(self, what):
        times = self.world.when(what)
        return [round(b - a, 3) for a, b in zip(times, times[1:])]

    def test_twenty_seconds_between_searches(self):
        self.run_all(*self.LINES)
        self.assertEqual(len(self.gaps('search')), 5)
        self.assertGreaterEqual(min(self.gaps('search')), 20)
        self.assertEqual(len(self.world.what('login')), 1)

    def test_also_after_stopping_and_after_opening_the_app_again(self):
        for gap in (60, 0):                         # without the one for logins the searches still have theirs
            with mock.patch.object(finder, 'LOGIN_GAP', gap):
                self.world.log.clear()
                self.run_all(f'Artist - First {gap}')
                self.run_all(f'Artist - Second {gap}')
                self.run_all(f'Artist - Third {gap}', finder=self.opened())
                self.assertEqual(len(self.gaps('search')), 2)
                self.assertGreaterEqual(min(self.gaps('search')), 20)
                self.assertGreaterEqual(min(self.gaps('login')), gap)

    def test_time_is_saved_before_the_search_is_sent(self):
        async def crash(net, text):
            self.assertEqual(self.saved()['search'], self.world.time)
            self.assertIn(text, self.saved()['searches'])
            self.world.at('search', text)
            raise RuntimeError('crash')
        with mock.patch.object(PretendNetwork, 'search', crash):
            self.assertEqual(self.run_all(self.LINES[0])['text'], 'Something went wrong (RuntimeError)')
        with mock.patch.object(finder, 'LOGIN_GAP', 0):
            self.run_all(self.LINES[1], finder=self.opened())
        self.assertGreaterEqual(min(self.gaps('search')), 20)

    def test_clock_of_the_pc_was_set_back(self):
        self.run_all(self.LINES[0])
        self.world.time -= 9999
        before = self.world.time
        self.run_all(self.LINES[1])
        self.assertEqual(self.world.when('search')[1] - before, 60 + 20)     # careful, but not hours

    def test_never_the_same_search_within_a_day(self):
        for finder in (self.finder, self.finder, self.opened()):
            self.assertEqual(self.run_all('Artist - Song', 'ARTIST: Song!', finder=finder)['tracks'][0]['state'], 'not found')
        self.assertEqual(self.world.what('search'), ['artist song'])
        self.assertEqual(len(self.world.what('login')), 1, 'nothing to do, so no login')
        self.world.time += memory.DAY
        self.run_all('Artist - Song', finder=self.opened())
        self.assertEqual(len(self.world.what('search')), 2)

    def test_found_is_not_searched_again_while_the_file_is_there(self):
        self.has('a')
        new = self.run_all('Artist - Song')['tracks'][0]['new']
        self.world.time += 9 * memory.DAY
        self.assertEqual(self.run_all('Artist - Song', finder=self.opened())['tracks'][0]['new'], new)
        self.assertEqual(len(self.world.what('search')), 1)
        os.remove(new)
        self.assertEqual(self.run_all('Artist - Song', finder=self.opened())['tracks'][0]['state'], 'found')
        self.assertEqual(len(self.world.what('search')), 2)

    def test_found_before_for_another_player_is_no_use(self):
        self.has('a')
        new = self.run_all('Artist - Song')['tracks'][0]['new']
        t = self.run_all('Artist - Song', refuse=lambda r: r['path'] == new)['tracks'][0]
        self.assertEqual((t['state'], os.path.basename(t['new']), os.path.isfile(new)), ('found', 'Artist - Song (2).mp3', True))

    def test_answers_are_gone_after_opening_the_app_again(self):
        self.has('a')
        self.world.freeze = 'download'
        self.begin('Artist - Song')
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.world.freeze = ''
        self.world.frozen.clear()
        t = self.run_all('Artist - Song', finder=self.opened())['tracks'][0]
        self.assertEqual(t['state'], 'waiting')
        self.assertIn('Already searched for today', t['text'])
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found', 'the first window still has them')
        self.assertEqual(len(self.world.what('search')), 1)


class LosingTheConnection(Finding):
    def test_waits_35_minutes_and_goes_on(self):
        self.has('a')
        self.world.lose = [20]                      # between two searches
        s = self.run_all('Artist - Other', 'Artist - Song')
        self.assertEqual([t['state'] for t in s['tracks']], ['not found', 'found'])
        self.assertGreaterEqual(self.world.when('login')[1] - self.world.when('close')[0], 35 * 60)

    def test_download_is_done_again_from_the_same_answers(self):
        self.has('a')
        self.world.lose = [13]                      # the search takes 12
        s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['tracks'][0]['state']), ('done', 'found'))
        self.assertEqual(self.world.what('search'), ['artist song'])
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_waits_longer_and_then_gives_up(self):
        self.world.lose = [1, 1, 1, 1]
        s = self.run_all('Artist - Song', 'Artist - Other', 'Artist - Third', 'Artist - Fourth')
        self.assertEqual((s['state'], s['text']), ('problem', 'Soulseek keeps closing the connection. Try again in a few hours.'))
        logins, closed = self.world.when('login'), self.world.when('close')
        self.assertEqual(len(logins), 3)
        self.assertGreaterEqual(logins[1] - closed[0], 35 * 60)
        self.assertGreaterEqual(logins[2] - closed[1], 70 * 60)

    def test_opening_the_app_again_does_not_end_the_pause(self):
        self.world.lose = [1]
        self.world.freeze = 'close'
        self.begin('Artist - Song', 'Artist - Third')
        self.assertTrue(self.world.frozen.wait(10))
        for _ in range(1000):
            if self.finder.status()['state'] == 'pausing':
                break
            time.sleep(.005)
        s = self.finder.status()
        self.assertEqual(s['until'], self.world.time + 35 * 60)
        self.assertIn('It goes on at', s['text'])
        self.finder.stop()
        self.world.freeze = ''
        self.world.frozen.clear()
        self.run_all('Artist - Other', finder=self.opened())
        self.assertGreaterEqual(self.world.when('login')[1] - self.world.when('login')[0], 35 * 60)

    def test_logged_in_somewhere_else(self):
        self.world.kick = [5]
        s = self.run_all('Artist - Song')
        self.assertEqual(s['state'], 'problem')
        self.assertIn('somewhere else', s['text'])
        self.assertEqual(len(self.world.what('login')), 1)

    def test_wrong_password_or_no_login(self):
        self.world.refused = network.BadLogin('wrong')
        self.assertEqual(self.run_all('Artist - Song')['state'], 'login')
        self.assertEqual(len(self.world.what('login')), 1)
        none = Finder(self.state, lambda: None, lambda: PretendNetwork(self.world), self.world)
        s = self.run_all('Artist - Song', finder=none)
        self.assertEqual((s['state'], s['text']), ('login', 'Log in to Soulseek first.'))
        self.assertEqual(len(self.world.what('login')), 1)


class PaceByHand(ByHand):
    def typed_as_well(self, first, after):
        """Looks for better versions of two songs. This many seconds after the first search the owner types one of them."""
        self.has('a', 'b')
        self.has('c', line='other song', name='Other - Song.mp3')
        typed = []

        async def sleep(seconds, real=self.world.sleep):
            sent = self.world.when('search')
            if not typed and sent and self.world.time - sent[0] >= after:
                typed.append(self.finder.look('Artist - Song', self.folder))
            await real(seconds)
        with mock.patch.object(self.world, 'sleep', sleep):
            self.begin(*sorted(['Artist - Song', 'Other - Song'], key=lambda line: line != first))
            new = self.end()
        self.assertEqual(sorted(self.world.what('search')), ['artist song', 'other song'])
        self.assertEqual([(s['state'], len(s['versions'])) for s in new], [('done', 1)])
        self.assertEqual([t['state'] for t in self.finder.status()['tracks']], ['found', 'found'])

    def test_a_text_that_is_next_for_a_better_version_is_sent_once(self):
        self.typed_as_well('Other - Song', 5)

    def test_a_text_that_was_just_sent_for_a_better_version_is_not_sent_again(self):
        self.typed_as_well('Artist - Song', 5)

    def test_a_text_that_was_answered_for_a_better_version_is_not_sent_again(self):
        self.typed_as_well('Artist - Song', 25)

    def gaps(self, what='search'):
        times = self.world.when(what)
        return [round(b - a, 3) for a, b in zip(times, times[1:])]

    def test_the_second_search_waits_and_says_how_long(self):
        waits = []

        def second():
            self.look('second one', wait=False)
            self.look('third one', wait=False)
            for _ in range(200):                        # the clock stands still, so it stays like this
                waits.append([s['wait'] for s in self.finder.status()['new']])
        self.during('search', lambda: self.look('first one', wait=False), second)
        self.end()
        self.assertEqual(waits[-1], [40, 20, 0])
        self.assertEqual(self.world.what('search'), ['first one', 'second one', 'third one'])
        self.assertEqual((self.gaps(), len(self.world.what('login'))), ([20, 20], 1))

    def test_what_was_typed_goes_before_the_better_versions(self):
        tracks = [f'Artist - Track {c}' for c in 'abcd']
        self.during('search', lambda: self.begin(*tracks), lambda: self.look('typed now', wait=False), count=2)
        self.end()
        self.assertEqual(self.world.what('search'), ['artist track a', 'artist track b', 'typed now', 'artist track c', 'artist track d'])
        self.assertEqual((self.gaps(), len(self.world.what('login'))), ([20] * 4, 1))
        self.assertEqual({t['state'] for t in self.finder.status()['tracks']}, {'not found'})

    def test_also_before_one_that_is_waiting_already(self):
        real = self.finder._turn

        async def turn(by_hand):
            self.world.at('turn')
            if by_hand:
                await self.world.sleep(8.2)             # so the other one is ready first
            await real(by_hand)
        with mock.patch.object(self.finder, '_turn', turn):
            self.during('turn', lambda: self.begin('Artist - Track a', 'Artist - Track b', 'Artist - Track c'),
                        lambda: self.look('typed now', wait=False), count=2)
            self.end()
        self.assertEqual(self.world.what('search')[1:], ['typed now', 'artist track b', 'artist track c'])
        self.assertGreaterEqual(min(self.gaps()), 20)

    def test_better_versions_can_start_while_typed_ones_run(self):
        self.has('a', line='artist track')
        self.during('search', lambda: self.look('typed one', wait=False), lambda: self.begin('Artist - Track'))
        self.end()
        self.assertEqual((self.world.what('search'), self.gaps()), (['typed one', 'artist track'], [20]))

    def test_opening_the_app_again_keeps_the_gaps(self):
        for n, gap in enumerate((60, 0)):
            with mock.patch.object(finder, 'LOGIN_GAP', gap), mock.patch.object(finder, 'LINGER', 0):
                self.world.log.clear()
                self.look(f'first one {n}')
                self.look(f'second one {n}', self.opened())
                self.assertGreaterEqual(min(self.gaps()), 20)
                self.assertGreaterEqual(min(self.gaps('login')), gap)

    def test_lost_connection_pauses_and_goes_on(self):
        self.has('a')
        self.world.lose = [5]                           # while it listens
        s, = self.look('Artist - Song')
        self.assertEqual((s['state'], len(s['versions'])), ('done', 1), 'the answers so far')
        self.world.lose, self.world.slow = [30], {'a': 100}
        self.assertEqual(self.take('Artist - Song')[0]['versions'][0]['state'], 'found')
        self.assertGreaterEqual(min(self.gaps('login')), 35 * 60)
        self.assertEqual(len(self.world.what('search')), 1)

    def test_lost_while_only_connected_still_means_a_pause(self):
        self.world.lose = [100]
        self.look('Artist - Song')
        self.look('Artist - Other')
        self.assertGreaterEqual(self.gaps('login')[0], 35 * 60)
