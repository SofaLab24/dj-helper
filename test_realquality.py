"""python test_realquality.py - encodes noise in known ways and checks the verdicts."""
import os
import tempfile
import unittest

import av
import numpy as np

import realquality as q

SR = 44100


def write(path, codec, audio, kbps=0):
    with av.open(path, 'w') as out:
        s = out.add_stream(codec, rate=SR, layout='stereo')
        if kbps:
            s.codec_context.bit_rate = kbps * 1000
        if codec == 'flac':
            s.codec_context.format = 's16'
        rs = av.AudioResampler(s.codec_context.format, 'stereo', SR, frame_size=s.codec_context.frame_size or 1152)
        f = av.AudioFrame.from_ndarray(audio, format='fltp', layout='stereo')
        f.sample_rate = SR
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

    def verdict(self, ext, codec, kbps=0, source=None):
        audio = self.noise
        if source:
            mid = os.path.join(self.tmp.name, 'mid.mp3')
            write(mid, 'libmp3lame', audio, source)
            audio = read(mid)
        p = os.path.join(self.tmp.name, 'out.' + ext)
        write(p, codec, audio, kbps)
        return q.analyze(p)['verdict']

    def test_genuine(self):
        self.assertEqual(self.verdict('flac', 'flac'), q.OK)
        for kbps in (128, 192, 320):
            self.assertEqual(self.verdict('mp3', 'libmp3lame', kbps), q.OK, kbps)

    def test_fakes(self):
        for source in (128, 192):
            self.assertEqual(self.verdict('mp3', 'libmp3lame', 320, source), q.FAKE, source)
            self.assertEqual(self.verdict('flac', 'flac', source=source), q.FAKE, source)

    def test_bad_files(self):
        p = os.path.join(self.tmp.name, 'bad.mp3')
        with open(p, 'wb') as f:
            f.write(b'not audio' * 100)
        self.assertEqual(q.analyze(p)['verdict'], q.ERROR)
        p = os.path.join(self.tmp.name, 'silent.flac')
        write(p, 'flac', self.noise * 0)
        self.assertEqual(q.analyze(p)['verdict'], q.CHECK)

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


if __name__ == '__main__':
    unittest.main()
