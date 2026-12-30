"""python -m unittest - how long a track is, and whether it stops in the middle. Cuts files off and changes what they say."""
import contextlib
import csv
import io
import os
import struct
import tempfile
import unittest
from unittest import mock

import numpy as np

from check import facts
from check import realquality as q
from tests.sounds import SR, read, write

KINDS = (('flac', 'flac', 0, {}), ('wav', 'pcm_s16le', 0, {}), ('aiff', 'pcm_s16be', 0, {}), ('mp3', 'libmp3lame', 320, {}),
         ('m4a', 'aac', 256, dict(movflags='faststart')))


class StopsInTheMiddle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = tmp.name
        cls.noise = (np.random.default_rng(1).standard_normal((2, SR * 25)) * .08).astype('f4')
        cls.whole = {ext: cls.file('whole.' + ext, codec, kbps, how=how) for ext, codec, kbps, how in KINDS}

    @classmethod
    def file(cls, name, codec, kbps=0, audio=None, **more):
        """-> what is in it"""
        path = os.path.join(cls.tmp, name)
        write(path, codec, cls.noise if audio is None else audio, kbps, **more)
        with open(path, 'rb') as f:
            return f.read()

    def check(self, ext, data):
        path = os.path.join(self.tmp, 'test.' + ext)
        with open(path, 'wb') as f:
            f.write(data)
        return q.analyze(path)

    def assertStops(self, r, stops, seconds):
        self.assertAlmostEqual(r['stops'], stops, delta=.6)
        self.assertAlmostEqual(r['seconds'], seconds, delta=.6)

    def test_complete_files(self):
        for ext, data in self.whole.items():
            r = self.check(ext, data)
            self.assertEqual((r['verdict'], r['stops']), (q.OK, 0), ext)
            self.assertAlmostEqual(r['seconds'], 25, delta=.1, msg=ext)

    def test_cut_off_files(self):
        for ext, data in self.whole.items():
            for share in (.3, .6):
                with self.subTest(ext, share=share):
                    r = self.check(ext, data[:int(len(data) * share)])
                    self.assertEqual(r['verdict'], q.OK, r['reason'])
                    self.assertStops(r, 25 * share, 25)

    def test_only_what_is_there_is_judged(self):
        """In a long file it only listens to some parts. They have to be in the part that exists."""
        audio = np.tile(self.noise, 4)
        for ext, codec, kbps, how in KINDS:
            with self.subTest(ext):
                data = self.file('long.' + ext, codec, kbps, audio, how=how)
                for share in (.05, .85):
                    r = self.check(ext, data[:int(len(data) * share)])
                    self.assertEqual(r['verdict'], q.OK, r['reason'])
                    self.assertStops(r, 100 * share, 100)

    def test_cut_off_and_fake(self):
        write(os.path.join(self.tmp, 'low.mp3'), 'libmp3lame', self.noise, 128)
        data = self.file('fake.mp3', 'libmp3lame', 320, read(os.path.join(self.tmp, 'low.mp3')))
        r = self.check('mp3', data[:len(data) // 2])
        self.assertEqual(r['verdict'], q.FAKE)
        self.assertLess(r['level'], 192)
        self.assertStops(r, 12.5, 25)

    def test_a_length_that_is_a_little_off(self):
        def longer(ext, seconds):
            data = self.whole[ext]
            at, form, step = {'wav': (data.find(b'data') + 4, '<I', SR * 4), 'flac': (22, '>I', SR), 'mp3': (data.find(b'Info') + 8, '>I', SR / 1152)}[ext]
            return data[:at] + struct.pack(form, struct.unpack_from(form, data, at)[0] + int(seconds * step)) + data[at + 4:]
        for ext in ('wav', 'flac', 'mp3'):
            self.assertEqual(self.check(ext, longer(ext, 3))['stops'], 0, ext)
            for missing in (3.5, 5):
                with self.subTest(ext, missing=missing):
                    self.assertStops(self.check(ext, longer(ext, missing)), 25, 25 + missing)

    def test_an_mp3_that_does_not_say_how_long_it_is(self):
        plain = dict(how=dict(write_xing='0', id3v2_version='0'))
        low, high = (self.file('plain.mp3', 'libmp3lame', kbps, **plain) for kbps in (128, 320))
        self.assertEqual(self.check('mp3', high)['stops'], 0)
        self.assertEqual(self.check('mp3', high[:len(high) // 2])['stops'], 0, 'nobody can tell')
        r = self.check('mp3', low + high)           # 50 seconds, but FFmpeg guesses more because of the low beginning
        self.assertGreater(r['seconds'], 60)
        self.assertEqual(r['stops'], 0)

    def test_a_wav_that_does_not_say_how_long_it_is(self):
        data = self.whole['wav']
        at = data.index(b'data') + 4
        for size in (0, 0x7ffff000, 0xffffffff):
            size = struct.pack('<I', size)
            r = self.check('wav', data[:4] + size + data[8:at] + size + data[at + 4:])
            self.assertEqual((r['verdict'], r['stops']), (q.OK, 0), size)
            self.assertAlmostEqual(r['seconds'], 25, delta=.1)

    def test_an_aiff_that_does_not_say_how_long_it_is(self):
        data = self.whole['aiff']
        at = data.index(b'COMM') + 10
        r = self.check('aiff', data[:at] + struct.pack('>I', 0x7f000000 // 4) + data[at + 4:])
        self.assertEqual((r['verdict'], r['stops']), (q.OK, 0))
        self.assertAlmostEqual(r['seconds'], 25, delta=.1)

    def test_a_wav_that_only_lost_its_tags(self):
        data = self.whole['wav']
        cover = struct.pack('<4sI', b'id3 ', 2000000)
        self.assertEqual(self.check('wav', data[:4] + struct.pack('<I', len(data) + 2000000) + data[8:] + cover)['stops'], 0)

    def test_short_files(self):
        """Up to 10 seconds it never says that one stops too early."""
        for ext, codec in (('flac', 'flac'), ('wav', 'pcm_s16le')):
            for seconds, stops in ((9, 0), (10, 0), (10.5, 5.25)):
                with self.subTest(ext, seconds=seconds):
                    data = self.file('short.' + ext, codec, audio=self.noise[:, :int(SR * seconds)])
                    self.assertAlmostEqual(self.check(ext, data[:len(data) // 2])['stops'], stops, delta=.3 if stops else 0)

    def test_a_complete_file_is_only_looked_at_near_its_end(self):
        """Reading all of each file would make the check of a whole library take far longer."""
        for ext, data in self.whole.items():
            with self.subTest(ext), mock.patch.object(facts, '_end', wraps=facts._end) as end:
                self.check(ext, data)
                self.assertEqual(end.call_count, 0 if ext == 'wav' else 1)
                if end.called:
                    path, start = end.call_args.args
                    self.assertAlmostEqual(start, 20, delta=.1, msg='5 seconds before the end')
                    self.assertLess(facts._end(path, start, a_second=1), len(data) * .3, 'bytes it had to read')

    def command(self, *args):
        """-> what it prints, in a window that can't show every letter by itself"""
        out = io.TextIOWrapper(io.BytesIO(), 'cp1252')
        with mock.patch('sys.argv', ['', *args]), contextlib.redirect_stdout(out), mock.patch.object(q, 'scan', lambda paths: map(q.analyze, paths)):
            q.main()
            out.flush()
        return out.buffer.getvalue().decode('utf-8')

    def test_on_the_command_line(self):
        self.check('flac', self.whole['flac'][:len(self.whole['flac']) // 2])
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
