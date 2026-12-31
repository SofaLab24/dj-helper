"""python -m unittest - two windows that save at the same time, each one in a real process."""
import json
import multiprocessing
import os
import tempfile
import time
import unittest
from unittest import mock

import files
from gig import run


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


if __name__ == '__main__':
    unittest.main()
