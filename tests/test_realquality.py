"""python -m unittest - encodes noise in known ways and checks the verdicts."""
import os
import tempfile
import unittest

import av
import numpy as np

import realquality as q
from tests.sounds import SR, read, write


class Verdicts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.noise = (np.random.default_rng(1).standard_normal((2, SR * 25)) * .08).astype('f4')

    def verdict(self, *kind, **more):
        return self.check(*kind, **more)['verdict']

    def check(self, ext, codec, kbps=0, source=None):
        audio = self.noise
        if source:
            mid = os.path.join(self.tmp.name, 'mid.mp3')
            write(mid, 'libmp3lame', audio, source)
            audio = read(mid)
        p = os.path.join(self.tmp.name, 'out.' + ext)
        write(p, codec, audio, kbps)
        return q.analyze(p)

    def test_the_bit_rate_of_the_file(self):
        self.assertEqual(self.check('mp3', 'libmp3lame', 192)['kbps'], 192)
        self.assertEqual(self.check('wav', 'pcm_s16le')['kbps'], 1411)

    def test_genuine(self):
        self.assertEqual(self.verdict('flac', 'flac'), q.OK)
        for kbps in (128, 192, 320):
            self.assertEqual(self.verdict('mp3', 'libmp3lame', kbps), q.OK, kbps)

    def test_fakes(self):
        for source in (128, 192):
            self.assertEqual(self.verdict('mp3', 'libmp3lame', 320, source), q.FAKE, source)
            self.assertEqual(self.verdict('flac', 'flac', source=source), q.FAKE, source)

    def test_level_of_real_files(self):
        self.assertEqual(self.check('mp3', 'libmp3lame', 128)['level'], 128)
        self.assertLess(self.check('mp3', 'libmp3lame', 320, 128)['level'], 192)
        self.assertEqual(self.check('wav', 'pcm_s16le', source=320)['level'], 320)

    def test_bad_files(self):
        p = os.path.join(self.tmp.name, 'bad.mp3')
        with open(p, 'wb') as f:
            f.write(b'not audio' * 100)
        self.assertEqual(q.analyze(p)['verdict'], q.ERROR)
        self.assertEqual(q.analyze(p)['level'], 0)
        p = os.path.join(self.tmp.name, 'silent.flac')
        write(p, 'flac', self.noise * 0)
        self.assertEqual(q.analyze(p)['verdict'], q.CHECK)
        self.assertEqual(q.analyze(p)['level'], 0)

    def test_length(self):
        self.assertAlmostEqual(self.check('wav', 'pcm_s16le')['seconds'], 25, delta=.1)
        self.assertAlmostEqual(self.check('mp3', 'libmp3lame', 320)['seconds'], 25, delta=.1)
        self.assertEqual(q.result('C:/gone.mp3', q.MISSING)['seconds'], 0)

    def test_name_to_search_for(self):
        for ext, codec, sr in (('mp3', 'libmp3lame', SR), ('flac', 'flac', SR), ('opus', 'libopus', 48000)):
            p = os.path.join(self.tmp.name, 'file name.' + ext)
            write(p, codec, self.noise, sr=sr, artist='Žąsis', title='Vienas')
            self.assertEqual(q.analyze(p)['search'], 'Žąsis - Vienas', ext)
        write(p, codec, self.noise, sr=sr)
        self.assertEqual(q.analyze(p)['search'], 'file name')
        self.assertEqual(q.result('C:/01 - gone.mp3', q.MISSING)['search'], 'gone')

    def test_unreadable_tags_are_ignored(self):
        p = os.path.join(self.tmp.name, 'Beyoncé - Halo.wav')
        write(p, 'pcm_s16le', self.noise, artist='Beyonc_', title='Halo')
        with open(p, 'rb') as f:
            data = f.read()
        self.assertIn(b'Beyonc_', data)
        with open(p, 'wb') as f:
            f.write(data.replace(b'Beyonc_', b'Beyonc\xe9'))     # not UTF-8, as old programs wrote it
        r = q.analyze(p)
        self.assertEqual((r['verdict'], r['search']), (q.OK, 'Beyoncé - Halo'))

    def test_damaged_bits_are_skipped(self):
        p = os.path.join(self.tmp.name, 'damaged.mp3')
        write(p, 'libmp3lame', self.noise, 320)
        with open(p, 'r+b') as f:
            f.seek(500_000)                         # halfway
            f.write(b'\x55' * 3000)
            f.seek(0, 2)
            f.write(b'LYRICSBEGININD0000200' + b'ETT00020Some old lyrics tag. ' * 7)
        with av.open(p) as c, self.assertRaises(av.error.InvalidDataError):
            list(c.decode(c.streams.audio[0]))      # the file really is damaged
        self.assertEqual(q.analyze(p)['verdict'], q.OK)
        self.assertEqual(q.spectrogram(p, 300, 100).shape, (100, 300))

    def test_a_few_mono_frames_in_a_stereo_mp3(self):
        def data(name, *how, **more):
            write(os.path.join(self.tmp.name, name), 'libmp3lame', self.noise, *how, **more)
            with open(os.path.join(self.tmp.name, name), 'rb') as f:
                return f.read()
        whole, mono, p = data('whole.mp3', 320), data('mono.mp3', 160, layout='mono'), os.path.join(self.tmp.name, 'mixed.mp3')
        with open(p, 'wb') as f:
            f.write(whole[:len(whole) // 2] + mono[2000:2000 + 521 * 6] + whole[len(whole) // 2:])
        with av.open(p) as c:
            self.assertEqual({len(f.layout.channels) for f in q._frames(c, c.streams.audio[0])}, {1, 2})
        r, want = q.analyze(p), q.analyze(os.path.join(self.tmp.name, 'whole.mp3'))
        self.assertEqual((r['verdict'], r['level'], r['reason']), (want['verdict'], want['level'], want['reason']))
        self.assertEqual(want['verdict'], q.OK)

    def test_the_picture_is_empty_where_the_file_has_no_sound(self):
        p = os.path.join(self.tmp.name, 'low.wav')
        write(p, 'pcm_s16le', self.noise, sr=32000)         # so nothing above 16 of the 22 kHz
        dark = (q.spectrogram(p, 300, 221) < 255).any(1)    # a row for each 100 Hz, from the top
        self.assertFalse(dark[:60].any())
        self.assertTrue(dark[62:].all())


class Marks(unittest.TestCase):
    """What the list shows for a result."""

    def test_marks_and_bars(self):
        for what, verdict, claims, level, stops, state, bars, enough in (
                ('real WAV', q.OK, 'WAV lossless', 320, 0, 'good', '3', True),
                ('real 320', q.OK, 'MP3 320', 320, 0, 'good', '2', True),
                ('honest 192', q.OK, 'MP3 192', 192, 0, 'low', '1', False),
                ('fake WAV worth 320', q.FAKE, 'WAV lossless', 320, 0, 'fake', '2', True),
                ('fake FLAC worth 192', q.FAKE, 'FLAC lossless', 192, 0, 'fake', '1', False),
                ('fake that nobody knows', q.FAKE, 'MP3 320', 0, 0, 'fake', '1', False),
                ('not sure, worth 320', q.CHECK, 'WAV lossless', 320, 0, 'unsure', 'q2', True),
                ('not sure, worth 192', q.CHECK, 'MP3 320', 192, 0, 'unsure', 'q1', False),
                ('nobody knows', q.CHECK, 'MP3 320', 0, 0, 'unsure', 'q1', False),
                ('cut off WAV', q.OK, 'WAV lossless', 320, 99, 'fake', '1', False),
                ('gone', q.MISSING, '', 0, 0, 'broken', '', False),
                ('unreadable', q.ERROR, '', 0, 0, 'broken', '', False)):
            r = dict(q.result('x', verdict), claims=claims, level=level, stops=stops)
            self.assertEqual((q.state(r), q.bars(r), q.good_enough(r)), (state, bars, enough), what)


class Level(unittest.TestCase):
    """What a track is really worth, as an MP3 bitrate."""

    def test_level(self):
        for what, lossless, kbps, codec, verdict, khz, worth in (
                ('genuine WAV', True, 1411, 'pcm_s16le', q.OK, 22.05, 320),
                ('fake WAV that is as good as a 320', True, 1411, 'pcm_s16le', q.FAKE, 20.0, 320),
                ('fake FLAC from a 128', True, 900, 'flac', q.FAKE, 16.0, 128),
                ('not sure FLAC from a 192', True, 900, 'flac', q.CHECK, 19.0, 192),
                ('honest 128 MP3', False, 128, 'mp3', q.OK, 16.0, 128),
                ('honest 128 MP3 that reaches high', False, 128, 'mp3', q.OK, 20.0, 128),
                ('honest 160 MP3', False, 160, 'mp3', q.OK, 17.0, 160),
                ('honest 192 MP3', False, 192, 'mp3', q.OK, 18.5, 192),
                ('honest 256 MP3 that stops at 19.1', False, 256, 'mp3', q.OK, 19.1, 256),
                ('honest 320 MP3 that stops at 19.6', False, 320, 'mp3', q.OK, 19.6, 320),
                ('fake 320 MP3 from a 128', False, 320, 'mp3', q.FAKE, 16.0, 128),
                ('fake 320 MP3 from a 160', False, 320, 'mp3', q.FAKE, 17.5, 160),
                ('not sure 192 MP3 is never more than 192', False, 192, 'mp3', q.CHECK, 20.0, 192),
                ('honest 256 AAC', False, 256, 'aac', q.OK, 19.1, 256),
                ('honest 128 AAC that reaches high', False, 128, 'aac', q.OK, 20.0, 320),
                ('fake 256 AAC', False, 256, 'aac', q.FAKE, 16.0, 128),
                ('YouTube Opus', False, 130, 'opus', q.OK, 20.0, 320)):
            self.assertEqual(q.level(lossless, kbps, codec, verdict, khz), worth, what)
