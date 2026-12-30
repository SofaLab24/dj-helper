"""python -m unittest - what the app remembers in its own files is never lost."""
import json
import multiprocessing
import os
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import files
import gig


def _settings(path, window, both):
    both.wait()
    for n in range(30):
        files.save(path, **{f'{window} {n}': n})
        time.sleep(.01)         # a window is never at it all the time


def _new_files(path, window, both):
    memory = gig.Memory(path)
    both.wait()
    for n in range(30):
        memory.keep(f'{window} {n}', 'found', 'new.mp3')
        time.sleep(.01)


class TwoWindows(unittest.TestCase):
    """Real processes, because a lock inside one of them is not enough."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'some.json')

    def both(self, work):
        """-> what is in the file after two windows worked at the same time"""
        both = multiprocessing.Barrier(2)
        windows = [multiprocessing.Process(target=work, args=(self.path, w, both)) for w in 'ab']
        for w in windows:
            w.start()
        for w in windows:
            w.join()
        with open(self.path, encoding='utf-8') as f:
            return json.load(f)

    def test_settings(self):
        self.assertEqual(self.both(_settings), {f'{w} {n}': n for w in 'ab' for n in range(30)})

    def test_new_files_of_a_playlist(self):
        self.assertEqual(set(self.both(_new_files)['found']), {f'{w} {n}' for w in 'ab' for n in range(30)})

    def test_a_window_that_hangs_does_not_stop_the_owner(self):
        memory, slept = gig.Memory(self.path), []
        with files.alone(self.path), mock.patch.object(files, 'time') as clock:
            clock.sleep, clock.monotonic = slept.append, lambda: sum(slept)
            files.save(self.path, share='a')
            self.assertEqual(files.load(self.path), dict(share='a'))
            self.assertAlmostEqual(sum(slept), 2, delta=.1)
            files.write(self.path, '{}')
            memory.keep('old.mp3', 'found', 'new.mp3')
            memory.follow('new.mp3', 'moved.mp3')
        self.assertAlmostEqual(sum(slept), 6, delta=.1)
        self.assertEqual(files.load(self.path)['found']['old.mp3'][1], 'moved.mp3')


class Saving(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'new folder', 'settings.json')
        files.save(self.path, library='a', share='b')

    def refused(self, times):
        """A virus scanner holds on to the file that often."""
        left = [PermissionError('in use')] * times

        def opened(path, mode='r', **how):
            if mode == 'r' and left:
                raise left.pop()
            return open(path, mode, **how)
        return mock.patch.object(files, 'open', opened, create=True)

    def test_changes_one_thing_and_keeps_the_rest(self):
        files.save(self.path, share=None, goal='c')
        self.assertEqual(files.load(self.path), dict(library='a', goal='c'))

    def test_a_crash_while_saving_keeps_everything(self):
        with mock.patch.object(files.os, 'replace', side_effect=OSError('no power')), self.assertRaises(OSError):
            files.save(self.path, share='new')
        self.assertEqual(files.load(self.path), dict(library='a', share='b'))

    def test_many_at_the_same_time(self):
        with ThreadPoolExecutor(16) as pool:
            list(pool.map(lambda n: files.save(self.path, **{f'key {n}': n}), range(60)))
        self.assertEqual(files.load(self.path), dict(library='a', share='b', **{f'key {n}': n for n in range(60)}))

    def test_a_file_that_is_in_use_for_a_moment(self):
        with self.refused(1):
            self.assertEqual(files.load(self.path), dict(library='a', share='b'))
        with self.refused(1):
            files.save(self.path, share='new')
        self.assertEqual(files.load(self.path), dict(library='a', share='new'))

    def test_a_file_that_stays_in_use_is_not_changed(self):
        with mock.patch.object(files.time, 'sleep'), self.refused(1000):
            self.assertEqual(files.load(self.path), {})
            with self.assertRaises(OSError):
                files.save(self.path, share='new')
        self.assertEqual(files.load(self.path), dict(library='a', share='b'))

    def test_a_damaged_file_counts_as_empty(self):
        for bad in ('', '{"library": "a', '[]', '5', 'null', '\0\0'):
            with open(self.path, 'w', encoding='utf-8') as f:
                f.write(bad)
            self.assertEqual(files.load(self.path), {}, bad)
            files.save(self.path, share='b')
            self.assertEqual(files.load(self.path), dict(share='b'), bad)


class Alone(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'settings.json')

    def test_the_second_one_is_not_alone(self):
        with files.alone(self.path) as first, files.alone(self.path.upper()) as second, files.alone(self.path + '2') as other:
            self.assertEqual((first, second, other), (True, False, True))
        with files.alone(self.path) as again:
            self.assertTrue(again)

    def test_one_that_is_not_alone_is_in_nobodys_way(self):
        first, second = files.alone(self.path), files.alone(self.path)
        first.__enter__()
        with second:
            first.__exit__(None, None, None)
            with files.alone(self.path) as third:
                self.assertTrue(third)

    def test_entered_in_one_thread_and_left_in_another(self):
        first = files.alone(self.path)
        with ThreadPoolExecutor(1) as pool:
            pool.submit(first.__enter__).result()
        first.__exit__(None, None, None)
        with files.alone(self.path) as again:
            self.assertTrue(again)

    def test_waits_only_as_long_as_it_may(self):
        first = files.alone(self.path)
        first.__enter__()
        begun = time.monotonic()
        with files.alone(self.path, .2) as second:
            self.assertFalse(second)
        self.assertGreaterEqual(time.monotonic() - begun, .2)
        with ThreadPoolExecutor(1) as pool:
            pool.submit(lambda: (time.sleep(.1), first.__exit__(None, None, None)))
            with files.alone(self.path, 20) as second:
                self.assertTrue(second)
        self.assertLess(time.monotonic() - begun, 10)

    def test_does_not_wait_when_nobody_asked_for_it(self):
        with files.alone(self.path), mock.patch.object(files.time, 'sleep') as sleep, files.alone(self.path) as second:
            self.assertFalse(second)
        sleep.assert_not_called()

    def test_a_virus_scanner_gets_half_a_second(self):
        with mock.patch.object(files.time, 'sleep') as sleep, self.assertRaises(PermissionError):
            files.patiently(mock.Mock(side_effect=PermissionError))
        self.assertAlmostEqual(sum(c.args[0] for c in sleep.call_args_list), .5)

    def test_a_window_that_runs_as_administrator(self):
        with mock.patch.object(files, '_kernel') as kernel:
            kernel.CreateMutexW.return_value = None
            with files.alone(self.path) as alone:
                self.assertFalse(alone)
        kernel.CloseHandle.assert_not_called()


if __name__ == '__main__':
    unittest.main()
