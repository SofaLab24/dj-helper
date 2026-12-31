"""python -m unittest - the quality check on the command line: what it prints, in which order, and what is in its table."""
import contextlib
import csv
import io
import os
import tempfile
import unittest
from unittest import mock

import numpy as np

import report
from check import realquality as q
from tests.sounds import SR, read, write


class CommandLine(unittest.TestCase):
    kind = 'slow'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.noise = (np.random.default_rng(1).standard_normal((2, SR * 25)) * .08).astype('f4')
        path = os.path.join(self.tmp, 'whole.flac')
        write(path, 'flac', self.noise)
        with open(path, 'rb') as f:
            self.whole = {'flac': f.read()}

    def command(self, *args):
        """-> what it prints, in a window that can't show every letter by itself"""
        out = io.TextIOWrapper(io.BytesIO(), 'cp1252')
        with mock.patch('sys.argv', ['', *args]), contextlib.redirect_stdout(out), mock.patch.object(q, 'scan', lambda paths: map(q.analyze, paths)):
            report.main()
            out.flush()
        return out.buffer.getvalue().decode('utf-8')

    def test_on_the_command_line(self):
        with open(os.path.join(self.tmp, 'test.flac'), 'wb') as f:
            f.write(self.whole['flac'][:len(self.whole['flac']) // 2])
        self.assertRegex(self.command(os.path.join(self.tmp, 'test.flac')), r'test\.flac  \(stops after 1[23] of 25 seconds\)')

    def test_a_folder_on_the_command_line(self):
        folder = os.path.join(self.tmp, 'folder')
        os.mkdir(folder)
        low, good, broken, fake = (os.path.join(*names) for names in ((self.tmp, 'mid.mp3'), (folder, 'a good.flac'), (folder, 'broken.mp3'), (folder, 'fąke.wav')))
        for path, data in ((good, self.whole['flac']), (broken, b'not audio' * 100)):
            with open(path, 'wb') as f:
                f.write(data)
        write(low, 'libmp3lame', self.noise, 128)
        write(fake, 'pcm_s16le', read(low))

        def listed(*args):
            *rows, empty, last = self.command(folder, *args).splitlines()
            self.assertEqual((empty, last), ('', '1 FAKE, 0 CHECK, 1 ERROR, 1 OK'))
            return [(row.split()[0], name) for row in rows for name in ('a good.flac', 'broken.mp3', 'fąke.wav') if row.endswith(name)]
        worst = [('FAKE', 'fąke.wav'), ('ERROR', 'broken.mp3')]
        table = os.path.join(self.tmp, 'out.csv')
        self.assertEqual(listed(), worst, 'without the good one')
        self.assertFalse(os.path.exists(table))
        self.assertEqual(listed('--all', '--csv', table), [*worst, ('OK', 'a good.flac')])
        with open(table, encoding='utf-8-sig', newline='') as f:
            header, *rows = csv.reader(f)
        self.assertEqual(header, ['verdict', 'path', 'claims', 'looks', 'cutoff', 'reason', 'stops'])
        self.assertEqual([row[:3] for row in rows], [['FAKE', fake, 'WAV lossless'], ['ERROR', broken, ''], ['OK', good, 'FLAC lossless']])

    def test_the_worst_comes_first(self):
        rows = [dict(verdict=verdict, cutoff=khz, path=path) for verdict, khz, path in (
            (q.FAKE, 16.0, 'z'), (q.FAKE, 19.0, 'a'), (q.CHECK, 15.0, 'a'), (q.CHECK, 15.0, 'B'), (q.CHECK, 15.0, 'c'), (q.ERROR, 0.0, 'a'), (q.OK, 0.0, 'a'))]
        self.assertEqual(sorted(rows[::-1], key=report.sort_key), rows)
