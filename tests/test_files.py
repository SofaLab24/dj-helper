"""python -m unittest - what the app remembers in its own files is never lost."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import files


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


if __name__ == '__main__':
    unittest.main()
