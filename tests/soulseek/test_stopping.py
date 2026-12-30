"""python -m unittest - stopping in the middle, which files it deletes, and keeping the PC awake."""
import asyncio
import os
import threading
from unittest import mock

from soulseek import downloads, finder
from tests.soulseek.world import Finding, PretendNetwork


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
        self.assertEqual(self.world.what('search'), ['artist song'])

    def test_while_checking(self):
        self.has('a')
        self.world.bad = dict(a=('FAKE', 128))
        self.stop_at('check')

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


class OnlyItsOwnFiles(Finding):
    def test_deletes_nothing_else(self):
        self.has('fake', 'fake 2')
        self.world.bad = {'fake': ('FAKE', 128), 'fake 2': ('FAKE', 128)}
        unfinished = os.path.join(self.folder, downloads.UNFINISHED)
        os.makedirs(unfinished)
        left = os.path.join(unfinished, f'djhelper-{"0" * 32}.mp3')     # from a crash
        for path in (left, os.path.join(unfinished, 'mine.mp3'), os.path.join(self.folder, 'Artist - Song.mp3')):
            open(path, 'w').close()
        self.run_all('Artist - Song')
        self.assertEqual(self.files(), ['Artist - Song.mp3', os.path.join(downloads.UNFINISHED, 'mine.mp3')])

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
