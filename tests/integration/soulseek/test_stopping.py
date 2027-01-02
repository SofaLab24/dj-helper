"""python -m unittest - stopping in the middle, which files it deletes, and keeping the PC awake."""
import asyncio
import os
import threading
import time
from unittest import mock

from soulseek import downloads, finder
from tests.pretend.soulseek import ByHand, Finding, PretendNetwork, file


class Stopping(Finding):
    def stop_at(self, phase):
        self.world.freeze = phase
        self.begin('Artist - Song', 'Artist - Other')
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.assertTrue(self.finder._ended.is_set())
        s = self.finder.status()
        self.assertEqual((s['state'], [t['state'] for t in s['tracks']]), ('stopped', ['waiting', 'waiting']))
        self.assertEqual(self.files(), [])
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))
        self.assertEqual(self.world.what('close'), [''])

    def test_while_logging_in(self):
        self.stop_at('login')

    def test_while_searching(self):
        self.stop_at('search')

    def test_while_downloading_and_going_on_later(self):
        self.has('a')
        self.stop_at('download')
        self.world.freeze = ''
        self.world.frozen.clear()
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('search').count('artist song'), 1)

    def test_while_checking(self):
        self.has('a')
        self.world.bad = dict(a=('FAKE', 128))
        self.world.check_takes = .1                 # or it may be finished before it's stopped
        self.stop_at('check')

    def test_while_converting(self):
        self.has('a', name='Artist - Song.flac')
        self.stop_at('convert')
        self.assertEqual((self.world.what('convert'), self.world.what('gave up')), ([('a', '.aiff')], ['a']), 'stop() waits for it')

    def slowly(self, name):
        """The connection takes a moment for this. -> the patch, and an event when it begins"""
        begun, real = threading.Event(), getattr(PretendNetwork, name)

        async def slow(*args):
            begun.set()
            await asyncio.sleep(.3)
            await real(*args)
        return mock.patch.object(PretendNetwork, name, slow), begun

    def one_after_the_other(self, first):
        self.assertFalse(first.is_alive())
        self.assertEqual([p for p, _, _ in self.world.log if p in ('login', 'close')], ['login', 'close'] * 2)
        self.assertEqual(self.gaps('login'), [60])

    def test_starting_again_while_it_still_stops(self):
        self.has('a')
        patch, begun = self.slowly('drop')
        with patch:
            self.world.freeze = 'download'
            self.begin('Artist - Song')
            self.assertTrue(self.world.frozen.wait(10))
            first = self.finder._thread
            stopping = threading.Thread(target=self.finder.stop)
            stopping.start()
            self.assertTrue(begun.wait(10))
            self.world.freeze = ''
            self.world.frozen.clear()
            s = self.run_all('Artist - Song')
            stopping.join()
        self.assertEqual((s['state'], s['tracks'][0]['state']), ('done', 'found'))
        self.one_after_the_other(first)

    def test_starting_again_while_it_closes_the_connection(self):
        patch, begun = self.slowly('close')
        with patch:
            self.begin('Artist - Song')
            self.assertTrue(begun.wait(10))
            first = self.finder._thread
            self.begin('Artist - Other')
            self.assertFalse(first.is_alive())
            self.finder._thread.join(20)
        self.assertEqual((self.finder.status()['state'], self.world.what('search')), ('done', ['artist song', 'artist other']))
        self.one_after_the_other(first)

    def test_starting_twice_changes_nothing(self):
        self.world.freeze = 'search'
        self.begin('Artist - Song')
        self.assertTrue(self.world.frozen.wait(10))
        self.begin('Artist - Other')
        self.assertEqual(self.finder.status()['tracks'][0]['search'], 'Artist - Song')
        self.assertIn('another window', self.run_all('Artist - Other', finder=self.opened())['text'])
        self.finder.stop()


class OnlyOneKind(ByHand):
    """The better version is Artist - Song from anna, and what was typed is Artist - Other from bob."""

    def setUp(self):
        super().setUp()
        self.has('anna')
        self.has('bob', line='artist other', name='Artist - Other.mp3')

    def better(self):
        return self.finder.status()['tracks'][0]['state']

    def typed(self, i=0):
        """The state of a search by hand, and of its versions"""
        s = self.finder.status()['new'][i]
        return s['state'], [v['state'] for v in s['versions']]

    def in_use(self):
        """Who sends something right now."""
        return sorted(set(self.world.what('download')) - set(self.world.what('drop')))

    @mock.patch.object(finder, 'LISTEN', 12)          # shorter than the gap, so that the next one is still waiting
    def test_the_better_versions_while_a_download_goes_on(self):
        for phase, count in (('search', 2), ('download', 2), ('check', 1)):
            with self.subTest(phase):
                self.setUp()
                self.world.slow, self.world.check_takes = dict(bob=300), .1
                self.look('Artist - Other')

                def stop():
                    self.finder.stop_better()
                    self.assertEqual((self.finder.status()['better'], self.better(), self.in_use()), (False, 'waiting', ['bob']))
                self.during(phase, lambda: (self.take('Artist - Other', wait=False), self.begin('Artist - Song', 'Artist - Track')), stop, count)
                self.end()
                self.assertEqual((self.typed(), self.better(), self.files()), (('done', ['found']), 'waiting', ['Artist - Other.mp3']))
                self.assertEqual((self.world.what('search'), len(self.world.what('login'))), (['artist other', 'artist song'], 2), 'nothing more is sent')

    def test_one_better_version_while_the_others_go_on(self):
        for phase in ('search', 'download', 'check', 'convert'):
            with self.subTest(phase):
                self.setUp()
                self.has('anna', name='Artist - Song.flac')
                self.world.slow, self.world.check_takes = dict(anna=100, bob=300), .1

                def stop():
                    self.finder.stop_better('C:/Artist - Song.mp3')
                    self.assertEqual((self.finder.status()['better'], self.better(), 'anna' in self.in_use()), (True, 'waiting', False))
                self.during(phase, lambda: self.begin('Artist - Song', 'Artist - Other'), stop)
                self.end()
                s = self.finder.status()
                self.assertEqual((s['state'], s['done'], [t['state'] for t in s['tracks']], self.files()), ('done', 2, ['waiting', 'found'], ['Artist - Other.mp3']))
                self.assertEqual((self.world.what('search'), len(self.world.what('login'))), (['artist song', 'artist other'], 1))
                self.assertNotIn('C:/Artist - Song.mp3', self.saved()['tracks'], 'nothing is remembered about it')
                self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found', 'and it can be looked for again')

    def test_one_of_two_better_versions_that_download(self):
        self.world.slow = dict(anna=300, bob=300)
        states = lambda: [t['state'] for t in self.finder.status()['tracks']]

        def stop():
            self.finder.stop_better('C:/Artist - Other.mp3')
            self.assertEqual((states(), self.in_use()), (['downloading', 'waiting'], ['anna']))
        self.during('download', lambda: self.begin('Artist - Song', 'Artist - Other'), stop, 2)
        self.end()
        self.assertEqual(states(), ['found', 'waiting'])

    @mock.patch.object(finder, 'LISTEN', 12)          # shorter than the gap, so that the next one is still waiting
    def test_one_that_waits_for_its_turn_is_never_searched(self):
        self.has('carl', line='artist track', name='Artist - Track.mp3')
        self.after(15, lambda: self.begin('Artist - Song', 'Artist - Other', 'Artist - Track'), lambda: self.finder.stop_better('C:/Artist - Other.mp3'))
        self.end()
        self.assertEqual(([t['state'] for t in self.finder.status()['tracks']], self.world.what('search')), (['found', 'waiting', 'found'], ['artist song', 'artist track']))
        self.assertGreaterEqual(min(self.gaps()), 20)

    def test_new_tracks_while_the_better_versions_go_on(self):
        for phase, count in (('search', 2), ('download', 2), ('check', 1)):
            with self.subTest(phase):
                self.setUp()
                self.world.slow, self.world.check_takes = dict(anna=300), .1
                stopped = 'stopped', []
                if phase != 'search':
                    self.look('Artist - Other')
                    stopped = 'done', ['']
                self.world.freeze = 'download'
                self.begin('Artist - Song')
                self.assertTrue(self.world.frozen.wait(10))

                def add():
                    if phase == 'search':
                        self.look('Artist - Other', wait=False)
                        self.look('Artist - Track', wait=False)
                    else:
                        self.take('Artist - Other', wait=False)
                    while phase == 'download' and self.in_use() != ['anna', 'bob'] or phase == 'search' and len(self.world.what('search')) < 2:     # that needs no time
                        time.sleep(.001)
                    if phase == 'check':
                        self.world.frozen.clear()

                def stop():
                    self.finder.stop_new()
                    self.assertEqual((self.typed(), self.in_use()), (stopped, ['anna']))
                self.during(phase, add, stop, count)
                self.end()
                self.assertEqual((self.better(), self.typed(), self.files()), ('found', stopped, ['Artist - Song.mp3']))
                self.assertEqual(sorted(self.world.what('search')), ['artist other', 'artist song'])

    def test_one_of_two_downloads(self):
        self.world.answers['artist other'].append(file('Artist - Other (Live).mp3', 'carl', seconds=90))
        self.world.slow = dict(bob=100, carl=100)
        path = next(v['path'] for v in self.look('Artist - Other')[0]['versions'] if v['name'] == 'Artist - Other')

        def stop():
            self.finder.stop_new([path])
            self.assertEqual(self.in_use(), ['carl'])
        self.during('download', lambda: self.take('Artist - Other', 'Artist - Other (Live)', wait=False), stop, 2)
        states = {v['name']: v['state'] for v in self.end()[0]['versions']}
        self.assertEqual((states, self.files()), ({'Artist - Other': '', 'Artist - Other (Live)': 'found'}, ['Artist - Other (Live).mp3']))
        self.assertEqual({v['state'] for v in self.take('Artist - Other')[0]['versions']}, {'found'})
        self.assertEqual(self.world.what('download').count('bob'), 2, 'he is asked again')

    def test_pressing_download_again_right_away(self):
        """The old one still cleans up when the new one begins."""
        path, = [v['path'] for v in self.look('Artist - Other')[0]['versions']]
        real = PretendNetwork.drop

        async def slow(*args):
            await asyncio.sleep(.2)
            await real(*args)

        def again():
            stopping = threading.Thread(target=self.finder.stop_new, args=[[path]])
            stopping.start()
            while self.typed() != ('done', ['']):
                time.sleep(.001)
            self.take('Artist - Other', wait=False)
            stopping.join()
        with mock.patch.object(PretendNetwork, 'drop', slow):
            self.during('download', lambda: self.take('Artist - Other', wait=False), again)
            self.end()
        self.assertEqual((self.typed(), self.files(), self.most_at_once()), (('done', ['found']), ['Artist - Other.mp3'], 1))

    def test_a_download_that_only_waits(self):
        """Six at once, and only five have a place."""
        self.world.answers['artist other'] = [file(f'Artist - Other {n}.mp3', f'u{n}', seconds=60 + 10 * n) for n in range(6)]
        self.world.slow = {f'u{n}': 100 for n in range(6)}
        self.look('Artist - Other')

        def stop():
            left, = [v for v in self.finder.status()['new'][0]['versions'] if v['state'] == 'waiting']
            self.finder.stop_new([left['path']])
        self.during('download', lambda: self.take(*[f'Artist - Other {n}' for n in range(6)], wait=False), stop, 5)
        self.assertEqual(sorted(v['state'] for v in self.end()[0]['versions']), [''] + ['found'] * 5)
        self.assertEqual(len(self.world.what('download')), 5)

    def test_everything_while_one_still_cleans_up(self):
        """Its check goes on for a moment, and until then the file can't be deleted."""
        self.world.check_takes = .3
        self.look('Artist - Other')
        path = self.finder.status()['new'][0]['versions'][0]['path']

        def stop():
            first = threading.Thread(target=self.finder.stop_new, args=[[path]])
            first.start()
            while self.typed() != ('done', ['']):
                time.sleep(.001)
            self.finder.stop()
            self.assertEqual(self.world.checks, 0)
            first.join()
        self.during('check', lambda: self.take('Artist - Other', wait=False), stop)
        self.assertEqual((self.files(), self.finder.status()['state']), ([], 'stopped'))
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))

    def test_while_it_logs_in(self):
        """The other kind takes a new connection, but not before the pause is over."""
        real = PretendNetwork.open

        async def slow(net, *args):                 # so that the login isn't finished when it's stopped
            await real(net, *args)
            await self.world.sleep(1)
        for stop_better in (True, False):
            with self.subTest(stop_better=stop_better), mock.patch.object(PretendNetwork, 'open', slow):
                self.setUp()
                first, second = lambda: self.begin('Artist - Song'), lambda: self.look('Artist - Other', wait=False)

                def stop():
                    (second if stop_better else first)()
                    (self.finder.stop_better if stop_better else self.finder.stop_new)()
                    self.assertIsNone(self.finder._line.net)
                self.during('login', first if stop_better else second, stop)
                self.end()
                self.assertEqual((self.typed()[0], self.better()), ('done', 'waiting') if stop_better else ('stopped', 'found'))
                self.assertEqual((self.gaps('login'), [p for p, _, _ in self.world.log if p in ('login', 'close')]), ([60], ['login', 'close'] * 2))

    def test_a_search_that_waits_for_its_turn_is_never_sent(self):
        def stop():
            self.look('Artist - Other', wait=False)
            self.begin('Artist - Track')
            self.finder.stop_better()
            self.finder.stop_new()
        self.during('search', lambda: self.look('Artist - Song', wait=False), stop)
        self.end()
        self.assertEqual((self.world.what('search'), self.typed(), self.better()), (['artist song'], ('stopped', []), 'waiting'))

    def test_stopping_and_starting_ten_times(self):
        def often():
            for n in range(10):
                self.look(f'Artist - New {n}', wait=False)
                if n % 2:
                    self.world.frozen.clear()       # the clock moves on for a moment
                    time.sleep(.01)
                self.finder.stop_new()
                self.finder.stop_better()
                self.begin(f'Artist - Better {n}')
        self.during('search', lambda: self.begin(*[f'Artist - Track {n}' for n in range(5)]), often)
        self.look('Artist - Last')
        self.assertEqual((self.typed()[0], self.better()), ('done', 'not found'))
        self.assertGreaterEqual(min(self.gaps()), 20)
        self.assertGreaterEqual(min(self.gaps('login'), default=60), 60)

    def test_when_nothing_runs(self):
        for finder in (self.finder, self.opened()):
            finder.stop_better()
            finder.stop_new()
            finder.stop_new(['new: gone'])
        self.assertEqual((self.finder.status()['state'], self.world.log), ('idle', []))
        self.run_all('Artist - Song')
        self.finder.stop_better()
        self.assertEqual((self.finder.status()['state'], self.better()), ('done', 'found'))

    def test_when_it_is_only_still_connected(self):
        real = self.finder._linger

        async def linger():
            self.world.at('lingers')
            await real()

        def stop():
            self.finder.stop_new()
            self.finder.stop_better()
            self.take('Artist - Other', wait=False)
        with mock.patch.object(self.finder, '_linger', linger):
            self.during('lingers', lambda: self.look('Artist - Other', wait=False), stop)
            self.end()
        self.assertEqual((self.typed(), len(self.world.what('login'))), (('done', ['found']), 1))

    def test_while_soulseek_pauses(self):
        self.look('Artist - Other')
        self.finder._line.memory.save(pause=(self.world.time, 2100))
        begun = self.world.time
        line = self.finder._line
        real = line._show

        def show(state, *more):
            real(state, *more)
            if state == 'pausing':
                self.world.at('pauses')
        with mock.patch.object(line, '_show', show):
            self.during('pauses', lambda: (self.begin('Artist - Song'), self.take('Artist - Other', wait=False)), self.finder.stop_better)
            self.end()
        self.assertEqual((self.typed(), self.better()), (('done', ['found']), 'waiting'))
        self.assertEqual(self.world.when('login')[1] - begun, 2100)

    def test_right_after_it_was_added(self):
        with mock.patch.object(finder._kernel, 'SetThreadExecutionState', side_effect=lambda _: time.sleep(.1)):      # its thread only just begins
            self.begin('Artist - Song')
            self.finder.stop_better()
        self.end()
        self.assertEqual((self.finder.status()['better'], self.better(), self.files()), (False, 'waiting', []))

    def test_a_search_that_waits_for_the_answers_of_another_one(self):
        def stop():
            self.look('Artist - Song', wait=False)
            time.sleep(.05)
            self.finder.stop_new()
        self.during('search', lambda: self.begin('Artist - Song'), stop)
        self.end()
        self.assertEqual((self.typed(), self.better()), (('stopped', []), 'found'))


class OnlyItsOwnFiles(Finding):
    def test_deletes_nothing_else(self):
        self.has('fake', 'fake 2')
        self.world.bad = {'fake': ('FAKE', 128), 'fake 2': ('FAKE', 128)}
        unfinished = os.path.join(self.folder, downloads.UNFINISHED)
        os.makedirs(unfinished)
        left = os.path.join(unfinished, f'djhelper-{"0" * 32}.mp3')     # from a crash
        half, other = left[:-3] + 'aiff.part', left[:-3] + 'aiff.part.txt'      # it crashed while it converted
        for path in (left, half, other, os.path.join(unfinished, 'mine.aiff.part'), os.path.join(unfinished, 'mine.mp3'), os.path.join(self.folder, 'Artist - Song.mp3')):
            open(path, 'w').close()
        self.run_all('Artist - Song')
        self.assertEqual(self.files(), ['Artist - Song.mp3', *(os.path.join(downloads.UNFINISHED, n) for n in (os.path.basename(other), 'mine.aiff.part', 'mine.mp3'))])

    def test_refuses_a_path_outside_its_folder(self):
        self.run_all()
        for name in ('mine.mp3', f'djhelper-{"0" * 32}.mp3'):
            path = os.path.join(os.path.dirname(self.folder), name)
            open(path, 'w').close()
            self.finder._downloads.delete(path)
            self.assertTrue(os.path.exists(path))


class StayingAwake(Finding):
    def test_the_pc_does_not_sleep_while_it_looks(self):
        with mock.patch.object(finder._kernel, 'SetThreadExecutionState',
                               side_effect=lambda flags: awake.append((flags, threading.current_thread()))):
            awake = []
            self.run_all('Artist - Song')
        self.assertEqual([flags for flags, _ in awake], [0x80000001])
        self.assertIsNot(awake[0][1], threading.current_thread())   # it ends with that thread
