"""python -m unittest - encodes noise in known ways and checks the verdicts."""
import os
import tempfile
import unittest

import av
import numpy as np

from check import realquality as q
from tests.sounds import SR, read, with_mono_bits, write


class Verdicts(unittest.TestCase):
    kind = 'slow'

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

    def test_why_a_file_could_not_be_read(self):
        bad, short = (os.path.join(self.tmp.name, name) for name in ('bad.mp3', 'short.wav'))
        with open(bad, 'wb') as f:
            f.write(b'not audio' * 100)
        write(short, 'pcm_s16le', self.noise[:, :4000])
        for p, why in ((bad, 'Invalid data found when processing input'), (short, 'too short or damaged')):
            r = q.analyze(p)
            self.assertEqual((r['verdict'], r['reason']), (q.ERROR, f'This file could not be read ({why})'))
            self.assertEqual((r['problems'], r['seconds'], r['stops']), ([], 0, 0), why)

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
        whole = read(p)
        with open(p, 'r+b') as f:
            f.seek(500_000)                         # halfway
            f.write(b'\x55' * 3000)
            f.seek(0, 2)
            f.write(b'LYRICSBEGININD0000200' + b'ETT00020Some old lyrics tag. ' * 7)
        with av.open(p) as c, self.assertRaises(av.error.InvalidDataError):
            list(c.decode(c.streams.audio[0]))      # the file really is damaged
        damaged = read(p)
        self.assertLess(damaged.shape[1], whole.shape[1], 'the damaged part is left out')
        again = (damaged[:, 1152:] == damaged[:, :-1152]).all(0)        # an MP3 comes in pieces of 1152
        self.assertLess(again.sum(), 100, 'the piece before the damage comes twice')
        self.assertTrue((damaged[:, :SR * 12] == whole[:, :SR * 12]).all(), 'the same before the damage')
        self.assertEqual(q.analyze(p)['verdict'], q.OK)
        self.assertEqual(q.spectrogram(p, 300, 100).shape, (100, 300))

    def test_a_few_mono_frames_in_a_stereo_mp3(self):
        p = os.path.join(self.tmp.name, 'mixed.mp3')
        whole = with_mono_bits(p, self.noise)
        with av.open(p) as c:
            self.assertEqual({len(f.layout.channels) for f in q._frames(c, c.streams.audio[0])}, {1, 2})
        r, want = q.analyze(p), q.analyze(whole)
        self.assertEqual((r['verdict'], r['level'], r['reason']), (want['verdict'], want['level'], want['reason']))
        self.assertEqual(want['verdict'], q.OK)

    def test_nothing_is_lost_when_the_kind_of_sound_changes(self):
        def frames():
            for layout, rate in (('stereo', 48000), ('mono', 48000), ('stereo', 48000), ('stereo', 96000)):
                for _ in range(10):                 # a tenth of a second
                    frame = av.AudioFrame.from_ndarray(np.zeros((len(av.AudioLayout(layout).channels), rate // 100), 'f4'), 'fltp', layout)
                    frame.sample_rate = rate
                    yield frame
        self.assertAlmostEqual(sum(f.samples for f in q.resampled(frames(), 's16', 'stereo', SR)), .4 * SR, delta=4)

    def test_the_picture_is_empty_where_the_file_has_no_sound(self):
        p = os.path.join(self.tmp.name, 'low.wav')
        write(p, 'pcm_s16le', self.noise, sr=32000)         # so nothing above 16 of the 22 kHz
        dark = (q.spectrogram(p, 300, 221) < 255).any(1)    # a row for each 100 Hz, from the top
        self.assertFalse(dark[:60].any())
        self.assertTrue(dark[62:].all())

    def test_what_it_says_about_a_file(self):
        for ext, codec, kbps, claims, expected in (('mp3', 'libmp3lame', 320, 'MP3 320', 20.0), ('flac', 'flac', 0, 'FLAC lossless', 22.0)):
            r = self.check(ext, codec, kbps)
            self.assertEqual((r['claims'], r['expected'], r['channels'], r['rate']), (claims, expected, 2, SR), ext)
        p = os.path.join(self.tmp.name, 'mono.wav')
        write(p, 'pcm_s16le', self.noise, sr=48000, layout='mono')
        r = q.analyze(p)
        self.assertEqual((r['claims'], r['expected'], r['channels'], r['rate']), ('WAV lossless', 22.0, 1, 48000))

    def test_a_low_sample_rate_is_not_judged(self):
        p = os.path.join(self.tmp.name, 'low.wav')
        write(p, 'pcm_s16le', self.noise, sr=32000)
        r = q.analyze(p)
        self.assertEqual((r['verdict'], r['reason'], r['rate'], r['level']), (q.CHECK, 'Low sample rate (32000 Hz)', 32000, 0))

    def test_all_of_a_long_file_counts(self):
        """A quarter that is real is enough for OK, wherever it is, because only the moments with the most treble are judged."""
        mid, p = (os.path.join(self.tmp.name, name) for name in ('mid.mp3', 'long.wav'))
        write(mid, 'libmp3lame', self.noise, 128)
        real, low = self.noise, read(mid)[:, :SR * 25]
        for what, parts, verdict in (('all of it is from a 128', (low, low, low, low), q.FAKE),
                                     ('only the last quarter is from a 128', (real, real, real, low), q.OK),
                                     *((f'only quarter {n + 1} is real', (*[low] * n, real, *[low] * (3 - n)), q.OK) for n in range(4))):
            write(p, 'pcm_s16le', np.concatenate(parts, 1))
            self.assertEqual(q.analyze(p)['verdict'], verdict, what)


class Reading(unittest.TestCase):
    kind = 'slow'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def path(self, *name):
        return os.path.join(self.tmp, *name)

    def test_every_kind_of_samples_gives_the_same_sound(self):
        sound = (np.random.default_rng(1).standard_normal((2, SR // 2)) * [[.08], [.02]]).astype('f4')     # the right side is quieter
        for name, codec, how, bits in (('a.wav', 'pcm_u8', {}, 8), ('b.wav', 'pcm_s16le', {}, 16), ('c.wav', 'pcm_s24le', {}, 24),
                                       ('d.wav', 'pcm_f32le', {}, 24), ('a.flac', 'flac', {}, 16), ('b.flac', 'flac', dict(flac='s32'), 24)):
            write(self.path(name), codec, sound, **how)
            got = read(self.path(name))
            self.assertEqual(got.shape, sound.shape, codec)
            for side, a, b in zip(('left', 'right'), got, sound):
                self.assertLess(np.abs(a - b).max(), 1 / 2 ** (bits - 1), f'{side} side of {name}, {codec}')

    def test_a_mono_file_has_the_same_sound_on_both_sides(self):
        sound = np.repeat((np.random.default_rng(1).standard_normal((1, SR // 2)) * .08).astype('f4'), 2, 0)
        write(self.path('a.wav'), 'pcm_s16le', sound, layout='mono')
        got = read(self.path('a.wav'))
        self.assertEqual(got.shape, sound.shape)
        self.assertLess(np.abs(got - sound).max(), 1 / 2 ** 15)

    def test_only_music_files_are_found(self):
        music = [self.path(*name) for name in (('a.mp3',), ('B.WAV',), ('sub', 'c.Flac'), ('sub', 'deeper', 'd.aif'), ('sub', '.e.opus'))]
        os.makedirs(self.path('sub', 'deeper'))
        for p in (*music, self.path('._a.mp3'), self.path('sub', '._c.flac'), self.path('cover.jpg'), self.path('mp3'), self.path('a.mp3.txt')):
            with open(p, 'wb'):
                pass
        self.assertEqual(sorted(q.find_audio(self.tmp)), sorted(music))
        self.assertEqual(q.find_audio(music[0]), [music[0]], 'a file gives itself')


class Picture(unittest.TestCase):
    """The spectrogram: a row for each 100 Hz, 22 kHz at the top. 0 is black, 255 is white."""
    kind = 'slow'

    def picture(self, sound, width=60):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, 'a.wav')
            write(p, 'pcm_f32le', np.repeat(sound[None], 2, 0).astype('f4'))
            image = q.spectrogram(p, width, 221)
        self.assertEqual((image.shape, image.dtype), ((221, width), np.uint8))
        return image

    def test_a_tone_is_at_its_height_and_as_dark_as_it_is_loud(self):
        tone = np.sin(2 * np.pi * 11000 * np.arange(SR * 3) / SR)
        for loud, grey in ((-20, 0), (-60, 80), (-90, 175)):        # dB. Black from -35, white from -115
            rows = self.picture(tone * 10 ** (loud / 20)).mean(1)
            self.assertAlmostEqual(rows.argmin(), 110, delta=1, msg=f'{loud} dB: 11 kHz is the middle')
            self.assertAlmostEqual(rows.min(), grey, delta=3, msg=f'{loud} dB')
            self.assertGreater(min(rows[:90].min(), rows[130:].min()), 250, f'{loud} dB: nothing far away from the tone')

    def test_silence_is_white(self):
        self.assertTrue((self.picture(np.zeros(SR * 3)) == 255).all())

    def test_noise_is_dark_up_to_the_top_and_only_where_it_is(self):
        noise = np.random.default_rng(1).standard_normal(SR * 6) * .08
        noise[:SR * 3] = 0
        image = self.picture(noise)
        self.assertTrue((image[:, :29] == 255).all(), 'the silent first half is white')
        self.assertLess(image[:, 31:].max(), 200, 'the second half is dark, also at 22 kHz')
