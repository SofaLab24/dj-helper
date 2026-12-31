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
from gig import run
from tests.sounds import busy


def _settings(path, window, both):
    both.wait()
    for n in range(30):
        files.save(path, **{f'{window} {n}': n})
        time.sleep(.01)         # a window is never at it all the time


def _new_files(path, window, both):
    memory = run.Memory(path)
    both.wait()
    for n in range(30):
        memory.keep(f'{window} {n}', 'found', 'new.mp3')
        time.sleep(.01)


class TwoWindows(unittest.TestCase):
    """Real processes, because a lock inside one of them is not enough."""
    kind = 'slow'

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
        memory, slept = run.Memory(self.path), []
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
        with busy(self.path, 1):
            self.assertEqual(files.load(self.path), dict(library='a', share='b'))
        with busy(self.path, 1):
            files.save(self.path, share='new')
        self.assertEqual(files.load(self.path), dict(library='a', share='new'))

    def test_a_file_that_stays_in_use_is_not_changed(self):
        with busy(self.path):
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


class NewFiles(unittest.TestCase):
    """gig.Memory, while a virus scanner has its file open."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.old, self.new = (os.path.join(tmp.name, n) for n in ('gig.json', 'old.mp3', 'new.mp3'))
        for path in (self.old, self.new):
            files.write(path, 'music')
        run.Memory(self.path).keep('before.mp3', 'found', self.new)

    def found(self):
        return {old: e[1] for old, e in files.load(self.path)['found'].items()}

    def test_in_use_for_a_moment(self):
        old = os.path.normcase(self.old)
        with busy(self.path, 1):
            memory = run.Memory(self.path)
        with busy(self.path, 1):
            memory.keep(self.old, 'found', self.new)
        self.assertEqual(self.found(), {'before.mp3': self.new, old: self.new})
        with busy(self.path, 1):
            memory.follow(self.new, 'moved.mp3')
        self.assertEqual(self.found(), {'before.mp3': 'moved.mp3', old: 'moved.mp3'})

    def test_stays_in_use(self):
        with busy(self.path):
            memory = run.Memory(self.path)
            with self.assertRaises(OSError):
                memory.keep(self.old, 'found', self.new)
            self.assertEqual(memory.get(self.old, 'found'), self.new, 'it still counts until the app closes')
            moved = self.new + '.moved'
            os.rename(self.new, moved)
            with self.assertRaises(OSError):
                memory.follow(self.new, moved)
            self.assertEqual(memory.get(self.old, 'found'), moved)
        self.assertEqual(self.found(), {'before.mp3': self.new}, 'nothing was written')
        memory.keep(self.old, 'found', moved)
        self.assertEqual(self.found(), {'before.mp3': self.new, os.path.normcase(self.old): moved})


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


class Used(unittest.TestCase):
    def test_a_file_that_is_open_or_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'Žąsis \N{OWL}.mp3')
            with open(path, 'w'):
                self.assertTrue(files.used(path))
            self.assertFalse(files.used(path))
            os.rename(path, path + 'x')             # it isn't held open after that
            self.assertTrue(files.used(path), 'nobody can tell')
            self.assertEqual(len(os.listdir(tmp)), 1, 'nothing was made')


class Names(unittest.TestCase):
    def test_a_file_that_is_gone_has_no_size(self):
        self.assertEqual((files.size(None), files.size([7, 1])), (0, 7))

    def test_a_name_has_255_letters_at_most(self):
        self.assertEqual(files.clean('x' * 300), 'x' * 255)

    def test_an_emoji_is_never_cut_in_half(self):
        self.assertEqual(files.clean('x' * 254 + '\U0001f600'), 'x' * 254)
        self.assertEqual(files.clean('\U0001f600' * 200), '\U0001f600' * 127)


if __name__ == '__main__':
    unittest.main()
