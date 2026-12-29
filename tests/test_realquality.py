"""python -m unittest - encodes noise in known ways and checks the verdicts."""
import os
import tempfile
import unittest

import av
import numpy as np

import realquality as q

SR = 44100


def write(path, codec, audio, kbps=0, sr=SR, flac='s16', **tags):
    with av.open(path, 'w') as out:
        out.metadata.update(tags)
        s = out.add_stream(codec, rate=sr, layout='stereo', options={'strict': 'experimental'} if codec == 'vorbis' else {})
        if kbps:
            s.codec_context.bit_rate = kbps * 1000
        if codec == 'flac':
            s.codec_context.format = flac
        rs = av.AudioResampler(s.codec_context.format, 'stereo', sr, frame_size=s.codec_context.frame_size or 1152)
        f = av.AudioFrame.from_ndarray(audio, format='fltp', layout='stereo')
        f.sample_rate = sr
        for g in rs.resample(f) + rs.resample(None):
            out.mux(s.encode(g))
        out.mux(s.encode(None))


def read(path):
    with av.open(path) as c:
        return np.ascontiguousarray(q._read(c, c.streams.audio[0], 999))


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
        self.assertEqual(q.spectrogram(p, 300, 100).shape, (100, 300, 3))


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
