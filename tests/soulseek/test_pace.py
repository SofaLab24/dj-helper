"""python -m unittest - never too fast for Soulseek, for better versions and for searches by hand, and what happens when the connection is lost."""
import asyncio
import contextlib
import os
import time
from unittest import mock

from soulseek import Finder, finder, memory, network, pace
from tests.soulseek.world import ByHand, Finding, PretendNetwork


class Pace(Finding):
    LINES = [f'Artist - Track {c}' for c in 'abcdef']

    def test_twenty_seconds_between_searches(self):
        self.run_all(*self.LINES)
        self.assertEqual(self.gaps('search'), [20] * 5)
        self.assertEqual(len(self.world.what('login')), 1)

    def test_only_one_goes_when_several_wait_for_the_same_gap(self):
        self.run_all()
        line, begun, sent = self.finder._line, self.world.time, []

        async def one(by_hand):
            await line.turn(by_hand)
            sent.append(self.world.time - begun)
            line.memory.save(search=self.world.time)

        async def several():
            await asyncio.gather(*map(one, (True, False, True, False)))
        line.memory.save(search=begun)
        asyncio.run(several())
        self.assertEqual(sent, [20, 40, 60, 80])

    def test_also_after_stopping_and_after_opening_the_app_again(self):
        # without the gap for logins the searches still have theirs
        for gap, without in ((60, contextlib.nullcontext()), (20, mock.patch.object(pace, 'LOGIN_GAP', 0))):
            with without:
                self.world.log.clear()
                self.run_all(f'Artist - First {gap}')
                self.run_all(f'Artist - Second {gap}')
                self.run_all(f'Artist - Third {gap}', finder=self.opened())
                self.assertEqual((self.gaps('search'), self.gaps('login')), ([gap] * 2, [gap] * 2))

    def test_time_is_saved_before_the_search_is_sent(self):
        async def crash(net, text):
            self.assertEqual(self.saved()['search'], self.world.time)
            self.world.at('search', text)
            raise RuntimeError('crash')
        with mock.patch.object(PretendNetwork, 'search', crash):
            self.assertEqual(self.run_all(self.LINES[0])['text'], 'Something went wrong (RuntimeError)')
        with mock.patch.object(pace, 'LOGIN_GAP', 0):
            self.run_all(self.LINES[1], finder=self.opened())
        self.assertEqual(self.gaps('search'), [20])

    def test_clock_of_the_pc_was_set_back(self):
        self.run_all(self.LINES[0])
        self.world.time -= 9999
        before = self.world.time
        self.run_all(self.LINES[1])
        self.assertEqual(self.world.when('search')[1] - before, 60 + 20)     # careful, but not hours

    def test_the_same_search_again_only_waits_for_its_turn(self):
        """Two tracks with the same text need one search, and pressing Upgrade again sends it again."""
        for finder in (self.finder, self.finder, self.opened()):
            self.assertEqual(self.run_all('Artist - Song', 'ARTIST: Song!', finder=finder)['tracks'][0]['state'], 'not found')
        self.assertEqual(self.world.what('search'), ['artist song'] * 3)
        self.assertGreaterEqual(min(self.gaps()), 20)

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

    def test_answers_after_it_was_stopped_and_after_opening_the_app_again(self):
        self.has('a')
        self.world.freeze = 'download'
        self.begin('Artist - Song')
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.world.freeze = ''
        self.world.frozen.clear()
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(len(self.world.what('search')), 1, 'it still has them')
        os.remove(self.finder.status()['tracks'][0]['new'])
        self.assertEqual(self.run_all('Artist - Song', finder=self.opened())['tracks'][0]['state'], 'found')
        self.assertEqual(len(self.world.what('search')), 2)


class LosingTheConnection(Finding):
    kind = 'slow'

    @mock.patch.object(finder, 'LISTEN', 12)          # shorter than the gap, so that there is something between two searches
    def test_waits_35_minutes_and_goes_on(self):
        self.has('a')
        self.world.lose = [20]                      # between two searches
        s = self.run_all('Artist - Other', 'Artist - Song')
        self.assertEqual([t['state'] for t in s['tracks']], ['not found', 'found'])
        self.assertEqual(self.pauses(), [35 * 60])

    def test_download_is_done_again_from_the_same_answers(self):
        self.has('a')
        self.world.lose = [21]                      # the search takes 20
        s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['tracks'][0]['state']), ('done', 'found'))
        self.assertEqual(self.world.what('search'), ['artist song'])
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_waits_longer_and_then_gives_up(self):
        self.world.lose = [1, 1, 1, 1]
        s = self.run_all('Artist - Song', 'Artist - Other', 'Artist - Third', 'Artist - Fourth')
        self.assertEqual((s['state'], s['text']), ('problem', 'Soulseek keeps closing the connection. Try again in a few hours.'))
        self.assertEqual((self.pauses(), len(self.world.what('close'))), ([35 * 60, 70 * 60], 3))
        self.world.lose = []
        self.run_all('Artist - Fifth', finder=self.opened())
        self.assertEqual(self.pauses()[2:], [70 * 60], 'also when the owner starts it again right away')

    def test_after_ten_good_minutes_it_counts_as_the_first_loss_again(self):
        self.has('a')
        self.world.slow, self.world.lose = {'a': 2000}, [1, 595, 605, 1]
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.pauses(), [35 * 60, 70 * 60, 35 * 60, 70 * 60])

    def test_a_problem_is_shown_when_the_connection_is_lost_in_the_same_moment(self):
        songs, errors, all_here = ['Artist - Song a', 'Artist - Song b', 'Artist - Song c'], [network.Lost(), RuntimeError(), network.Problem('Do this.')], asyncio.Event()
        for i, song in enumerate(songs):
            self.has(f'user {i}', line=f'artist song {"abc"[i]}', name=f'{song}.mp3')

        async def download(net, file, path):
            i = int(file.user[-1])
            if i == 2:
                all_here.set()
            await all_here.wait()
            raise errors[i]
        with mock.patch.object(PretendNetwork, 'download', download):
            s = self.run_all(*songs)
        self.assertEqual((s['state'], s['text'], len(self.world.what('login'))), ('problem', 'Do this.', 1))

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
        self.assertEqual(self.pauses(), [35 * 60])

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
        none = self.opened(login=None)
        s = self.run_all('Artist - Song', finder=none)
        self.assertEqual((s['state'], s['text']), ('login', 'Log in to Soulseek first.'))
        self.assertEqual(len(self.world.what('login')), 1)


class NoticingTrouble(ByHand):
    """The connection is lost, or somebody else logs in, while it waits for something."""

    def ends_it(self, seconds, begin, searches=1):
        """seconds: after the login. begin: what it does. searches: how many were sent until then"""
        for trouble in ('lose', 'kick'):
            with self.subTest(trouble, seconds=seconds):
                self.world.time += 2 * memory.DAY
                self.world.log.clear()
                self.finder = self.opened()
                setattr(self.world, trouble, [seconds])
                begin()
                self.end()
                at = self.world.when('login')[0] + seconds
                self.assertLessEqual(at, self.world.when('close')[0])
                self.assertLess(self.world.when('close')[0], at + 1)
                self.assertEqual(sum(t < at for t in self.world.when('search')), searches)
                self.assertFalse([e for e in self.world.log if e[0] in ('login', 'search', 'download') and at <= e[1] < at + 35 * 60])

    def test_while_answers_come_in(self):
        self.ends_it(5, lambda: self.begin('Artist - One', 'Artist - Two'))

    def test_between_two_searches(self):
        self.ends_it(14, lambda: self.begin('Artist - One', 'Artist - Two'))

    def test_just_before_the_next_search(self):
        self.ends_it(19.8, lambda: self.begin('Artist - One', 'Artist - Two'))

    def test_while_nobody_starts_to_send(self):
        self.has('a')
        self.world.nobody_sends = {'a'}
        self.ends_it(40, lambda: self.begin('Artist - Song'))

    def test_while_a_download_runs(self):
        self.has('a')
        self.world.slow = {'a': 500}
        self.ends_it(100, lambda: (self.finder.look('Artist - Song', self.folder), self.begin('Artist - Song')))

    def test_while_only_connected(self):
        self.ends_it(100, lambda: self.look('Artist - Song', wait=False))

    def test_nobody_is_asked_when_it_happened_just_before_a_download(self):
        self.has('a')
        real = self.world.sleep

        async def sleep(seconds):
            if self.world.when('login') and not self.world.kick and self.world.time - self.world.when('login')[0] >= 100:
                self.world.kick = [100]
                self.take('Artist - Song', wait=False)
            await real(seconds)
        with mock.patch.object(self.world, 'sleep', sleep):
            self.look('Artist - Song')
        self.assertEqual((self.finder.status()['state'], self.world.what('download')), ('problem', []))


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

    def test_after_it_was_stopped_it_goes_on_with_the_same_answers(self):
        self.during('search', lambda: self.begin('Artist - One', 'Artist - Two'), self.finder.stop_better, count=2)
        self.end()
        sent = self.world.what('search')
        self.run_all('Artist - One', 'Artist - Two')
        self.assertEqual(self.world.what('search').count(sent[0]), 1, 'nobody had the first one a moment ago')
        self.run_all('Artist - One', 'Artist - Two')
        self.assertEqual(self.world.what('search').count(sent[0]), 2, 'it was finished, so now everything is new')

    def test_a_text_that_is_next_for_a_better_version_is_sent_once(self):
        self.typed_as_well('Other - Song', 5)

    def test_a_text_that_was_just_sent_for_a_better_version_is_not_sent_again(self):
        self.typed_as_well('Artist - Song', 5)

    def test_a_text_that_was_answered_for_a_better_version_is_not_sent_again(self):
        self.typed_as_well('Artist - Song', 25)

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

    @mock.patch.object(finder, 'LISTEN', 12)          # shorter than the gap, so that an upgrade waits, too
    def test_one_that_waits_for_its_turn_lets_it_pass(self):
        for after in (1, 13, 19.5):                     # while it listens, and while both wait for the same gap
            self.world.time += 2 * memory.DAY
            self.world.log.clear()
            self.finder, typed, real = self.opened(), [], self.world.sleep

            async def sleep(seconds):
                if not typed and self.world.when('search') and self.world.time - self.world.when('search')[0] >= after:
                    typed.append([t['text'] for t in self.finder.status()['tracks']][1])
                    self.look('typed now', wait=False)
                await real(seconds)
            with mock.patch.object(self.world, 'sleep', sleep):
                self.begin('Artist - Track a', 'Artist - Track b')
                self.end()
            self.assertEqual((typed, self.world.what('search')), (['' if after == 1 else 'Waiting for the next search'], ['artist track a', 'typed now', 'artist track b']))
            self.assertEqual(self.gaps(), [20, 20])

    @mock.patch.object(finder, 'LISTEN', 12)          # shorter than the gap, so that an upgrade waits, too
    def test_also_before_one_that_is_waiting_already(self):
        real = self.finder._line.turn

        async def turn(by_hand):
            self.world.at('turn')
            if by_hand:
                await self.world.sleep(8.2)             # so the other one is ready first
            await real(by_hand)
        with mock.patch.object(self.finder._line, 'turn', turn):
            self.during('turn', lambda: self.begin('Artist - Track a', 'Artist - Track b', 'Artist - Track c'),
                        lambda: self.look('typed now', wait=False), count=2)
            self.end()
        self.assertEqual(self.world.what('search')[1:], ['typed now', 'artist track b', 'artist track c'])
        self.assertIn(self.gaps(), ([20.2, 20, 20], [20.7, 20, 20]), '12 while it listens and the 8.2 from above')

    def test_better_versions_can_start_while_typed_ones_run(self):
        self.has('a', line='artist track')
        self.during('search', lambda: self.look('typed one', wait=False), lambda: self.begin('Artist - Track'))
        self.end()
        self.assertEqual((self.world.what('search'), self.gaps()), (['typed one', 'artist track'], [20]))

    def test_opening_the_app_again_keeps_the_gaps(self):
        self.look('first one')                          # and it stays connected for five minutes, so these gaps are over
        self.look('second one', self.opened())
        self.assertEqual((self.gaps(), self.gaps('login')), ([45 + 5 * 60], [45 + 5 * 60]))
        for gap, without in ((60, contextlib.nullcontext()), (20, mock.patch.object(pace, 'LOGIN_GAP', 0))):
            with without, mock.patch.multiple(finder, LINGER=0, BY_HAND=12):        # shorter than the gaps
                self.world.log.clear()
                self.look(f'first one {gap}')
                self.look(f'second one {gap}', self.opened())
                self.assertEqual((self.gaps(), self.gaps('login')), ([gap], [gap]))

    def test_lost_connection_pauses_and_goes_on(self):
        self.has('a')
        self.world.lose = [5]                           # while it listens
        s, = self.look('Artist - Song')
        self.assertEqual((s['state'], len(s['versions'])), ('done', 1), 'the answers so far')
        self.world.lose, self.world.slow = [30], {'a': 100}
        self.assertEqual(self.take('Artist - Song')[0]['versions'][0]['state'], 'found')
        self.assertEqual(self.pauses(), [35 * 60] * 2)
        self.assertEqual(len(self.world.what('search')), 1)

    def test_lost_while_only_connected_still_means_a_pause(self):
        self.world.lose = [100]
        self.look('Artist - Song')
        self.look('Artist - Other')
        self.assertEqual(self.pauses(), [35 * 60])
