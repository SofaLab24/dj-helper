"""python -m unittest - which players take a real file, from what the file says about itself."""
import os
import struct
import tempfile
import unittest

import av
import numpy as np

from check import facts
from check import realquality as q
from tests.sounds import write


class RealFiles(unittest.TestCase):
    """The facts are read from the file itself."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.noise = (np.random.default_rng(1).standard_normal((2, 44100 * 4)) * .08).astype('f4')

    def texts(self, name):
        r = q.analyze(os.path.join(self.tmp, name))
        self.assertNotEqual(r['verdict'], q.ERROR, r['reason'])
        return [p['text'] for p in r['problems']]

    def encoded(self, name, codec, **more):
        write(os.path.join(self.tmp, name), codec, self.noise, **more)
        return self.texts(name)

    def wav(self, name, tag=1, bits=16, rate=44100, before=b'', seconds=4):
        """Made by hand, because FFmpeg chooses the kind of header by itself."""
        size = bits // 8
        fmt = struct.pack('<HHIIHH', tag, 2, rate, rate * 2 * size, 2 * size, bits)
        if tag == 0xFFFE:
            fmt += struct.pack('<HHI', 22, bits, 3) + bytes.fromhex('0100000000001000800000aa00389b71')
        sound = np.ascontiguousarray(self.noise[:, :rate * seconds].T)
        if tag == 3:
            data = sound.astype(f'<f{size}').tobytes()
        else:
            data = (sound * 2 ** 31).clip(-2 ** 31, 2 ** 31 - 1).astype('<i4').view('u1').reshape(-1, 4)[:, 4 - size:].tobytes()
        parts = before + b'fmt ' + struct.pack('<I', len(fmt)) + fmt + b'data' + struct.pack('<I', len(data)) + data
        with open(os.path.join(self.tmp, name), 'wb') as f:
            f.write(b'RIFF' + struct.pack('<I', len(parts) + 4) + b'WAVE' + parts)

    def test_wav(self):
        for tag, bits, expected in ((1, 16, []), (1, 24, []), (1, 32, ["32-bit WAV doesn't play on {}"]), (3, 32, ["32-bit WAV doesn't play on {}"]),
                                    (0xFFFE, 24, ['Some players refuse the way this WAV was saved'])):
            self.wav('a.wav', tag, bits)
            self.assertEqual(self.texts('a.wav'), expected, (tag, bits))

    def test_header_after_other_parts(self):
        self.wav('a.wav', 0xFFFE, 24, before=b'JUNK' + struct.pack('<I', 3) + b'abc\0')
        self.assertEqual(self.texts('a.wav'), ['Some players refuse the way this WAV was saved'])

    def test_odd_wav_header_is_no_problem(self):
        for name, data in (('empty', b''), ('short', b'RIFF\0\0\0\0WAVEfmt '), ('no fmt', b'RIFF\0\0\0\0WAVE' + b'\0' * 9000),
                           ('huge', b'RIFF\0\0\0\0WAVEJUNK\xff\xff\xff\xff1234')):
            path = os.path.join(self.tmp, name)
            with open(path, 'wb') as f:
                f.write(data)
            self.assertFalse(facts._extensible(path), name)
        self.assertFalse(facts._extensible(os.path.join(self.tmp, 'gone.wav')))

    def test_lossless_types(self):
        self.assertEqual(self.encoded('a.flac', 'flac'), ["FLAC doesn't play on {}"])
        self.assertEqual(self.encoded('b.flac', 'flac', flac='s32'), ["FLAC doesn't play on {}"])     # 24 bit
        self.assertEqual(self.encoded('c.flac', 'flac', flac='s32', sr=96000), ['96 kHz is too high for {}', "FLAC doesn't play on {}"])
        self.assertEqual(self.encoded('a.m4a', 'alac'), ["Apple Lossless doesn't play on {}"])
        self.assertEqual(self.encoded('a.aiff', 'pcm_s24be'), [])

    def test_lossy_types(self):
        self.assertEqual(self.encoded('a.mp3', 'libmp3lame', kbps=320), [])
        self.assertEqual(self.encoded('b.m4a', 'aac', kbps=256), [])
        self.assertEqual(self.encoded('a.ogg', 'vorbis'), ["OGG doesn't play on {}"])
        self.assertEqual(self.encoded('a.opus', 'libopus', sr=48000), ["Opus doesn't play on {}"])
        self.assertEqual(self.encoded('a.wma', 'wmav2', kbps=192), ["WMA doesn't play on {}"])

    def test_a_wav_with_a_law_sound(self):
        self.assertEqual(self.encoded('a.wav', 'pcm_alaw'), ["8-bit WAV doesn't play on {}"])

    def test_flac_in_an_ogg_file(self):
        self.encoded('a.flac', 'flac')
        with av.open(os.path.join(self.tmp, 'a.flac')) as c, av.open(os.path.join(self.tmp, 'a.ogg'), 'w') as out:
            stream = out.add_stream_from_template(c.streams.audio[0])
            for p in c.demux():
                if p.size:
                    p.stream = stream
                    out.mux(p)
        self.assertEqual(self.texts('a.ogg'), ["OGG doesn't play on {}"])

    def test_bits_are_only_known_for_lossless_files(self):
        for name, codec, more, bits in (('a.mp3', 'libmp3lame', dict(kbps=320), 0), ('a.ogg', 'vorbis', {}, 0), ('a.wma', 'wmav2', dict(kbps=192), 0),
                                        ('a.m4a', 'aac', dict(kbps=256), 0), ('a.wav', 'pcm_s16le', {}, 16), ('b.wav', 'pcm_f32le', {}, 32),
                                        ('a.flac', 'flac', dict(flac='s32'), 24)):
            self.encoded(name, codec, **more)
            self.assertEqual(q.analyze(os.path.join(self.tmp, name))['bits'], bits, codec)

    def test_wrong_ending(self):
        self.encoded('a.mp3', 'libmp3lame', kbps=320)
        os.rename(os.path.join(self.tmp, 'a.mp3'), os.path.join(self.tmp, 'a.wav'))
        self.assertEqual(self.texts('a.wav'), ['MP3 called .wav might not play on {}'])

    def test_tracks_that_are_judged_early_still_have_them(self):
        self.wav('short.wav', bits=32, seconds=1)
        self.wav('low.wav', rate=22050)
        self.assertEqual(self.texts('short.wav'), ["32-bit WAV doesn't play on {}"])
        self.assertEqual(self.texts('low.wav'), ['22.05 kHz is too low for {}'])

    def test_none_for_missing_and_unreadable_tracks(self):
        self.assertEqual(q.result('C:/gone.flac', q.MISSING)['problems'], [])
        self.encoded('a.flac', 'flac')
        write(os.path.join(self.tmp, 'tiny.flac'), 'flac', self.noise[:, :1000])
        r = q.analyze(os.path.join(self.tmp, 'tiny.flac'))
        self.assertEqual((r['verdict'], r['problems']), (q.ERROR, []))
