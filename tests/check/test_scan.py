"""python -m unittest - checking many tracks at the same time, in real processes. Also when a file crashes one of them."""
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

from check import realquality as q


def crashes(path):
    """In place of analyze. The processes import it from here."""
    if 'crash' in path:
        os._exit(1)
    time.sleep(.05)         # otherwise the others are all done before anybody notices the crash
    return q.result(path, q.OK)


def leaves_a_mark(path):
    """In place of analyze, to see which files were read."""
    time.sleep(.03)
    with open(path, 'w'):
        return q.result(path, q.OK)


class Scan(unittest.TestCase):
    kind = 'slow'

    def setUp(self):
        self.patch('WORKERS', 2)
        self.pools = self.patch('ProcessPoolExecutor', wraps=q.ProcessPoolExecutor)

    def patch(self, *what, **how):
        patch = mock.patch.object(q, *what, **how)
        self.addCleanup(patch.stop)
        return patch.start()

    def check(self, *crashing):
        """-> how many pools it took"""
        self.patch('analyze', crashes)
        paths = [f'crash {n}.mp3' if n in crashing else f'{n}.mp3' for n in range(40)]
        found = list(q.scan(paths))
        self.assertEqual(sorted(r['path'] for r in found), sorted(paths))
        self.assertEqual({r['path']: r['reason'] for r in found if r['verdict'] == q.ERROR},
                         {f'crash {n}.mp3': 'Corrupt file: crashed the decoder' for n in crashing})
        return self.pools.call_count

    def test_only_the_tracks_around_a_crash_are_read_alone(self):
        self.assertLessEqual(self.check(5), 7)         # all, the first five of the rest alone, and all that is left

    def test_two_crashes(self):
        self.assertLessEqual(self.check(5, 33), 13)

    def marked(self, tmp, end):
        """-> how many files were read when end(scan, stop) came after the first result"""
        self.patch('analyze', leaves_a_mark)
        stop = threading.Event()
        scan = q.scan([os.path.join(tmp, str(n)) for n in range(60)], stop)
        next(scan)
        end(scan, stop)
        return len(os.listdir(tmp))

    def test_stop(self):
        def end(scan, stop):
            stop.set()
            self.assertEqual(list(scan), [])
        with tempfile.TemporaryDirectory() as tmp:
            self.assertLess(self.marked(tmp, end), 30)

    def test_nobody_wants_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertLess(self.marked(tmp, lambda scan, stop: scan.close()), 30)
