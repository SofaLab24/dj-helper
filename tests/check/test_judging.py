"""python -m unittest - from the levels of a sound to a verdict, and what the app shows for it. Only numbers, no files."""
import unittest

import numpy as np

from check import realquality as q


def moments(*steps, count=100, top=-40):
    """Moments that all sound the same: as loud as top, and from each band on so many dB less. There are 4 bands in a kHz."""
    a = np.full((count, 88), top, 'f4')
    for band, less in steps:
        a[:, band:] -= less
    return a


class Bands(unittest.TestCase):
    """How loud it is, for each moment and each 250 Hz."""
    noise = (np.random.default_rng(1).standard_normal(q.N * 50) * .08).astype('f4')

    def bands(self, left, right, sr=44100):
        return q._bands(np.stack([left, right]).astype('f4'), sr)

    def test_how_loud_noise_is(self):
        other = np.random.default_rng(2).standard_normal(len(self.noise)) * .08
        for what, right, level in (('the same on both sides', self.noise, -52.81), ('the right side turned upside down', -self.noise, -52.81),
                                   ('only on the left', 0 * self.noise, -55.82), ('something else on the right', other, -51.46)):
            for bands, side in ((self.bands(self.noise, right), 'left first'), (self.bands(right, self.noise), 'right first')):
                self.assertEqual(bands.shape, (50, 88), what)
                self.assertAlmostEqual(bands.mean(), level, delta=.05, msg=f'{what}, {side}')

    def test_silence(self):
        self.assertTrue((self.bands(0 * self.noise, 0 * self.noise) == -160).all())

    def test_other_sample_rates(self):
        low = self.bands(self.noise, self.noise, 32000)
        self.assertEqual(low.shape, (50, 88))
        self.assertTrue((low[:, 65:] == -160).all(), 'nothing above 16 kHz')
        self.assertGreater(low[:, :65].mean(0).min(), -60, 'sound up to 16 kHz')
        high = self.bands(self.noise, self.noise, 96000)
        self.assertEqual(high.shape, (50, 88))
        self.assertGreater(high.mean(0).min(), -60, 'sound up to 22 kHz')
        tone = np.sin(2 * np.pi * 21875 * np.arange(q.N) / 96000)
        self.assertEqual(self.bands(tone, tone, 96000).argmax(), 87, '21.875 kHz is in the last band')

    def test_only_whole_moments_count(self):
        for samples, count in ((0, 0), (q.N - 1, 0), (q.N, 1), (2 * q.N - 1, 1)):
            self.assertEqual(self.bands(self.noise[:samples], self.noise[:samples]).shape, (count, 88), samples)


class Measure(unittest.TestCase):
    """At which kHz the sound suddenly stops. A wall is reported one band below the first empty one."""

    def wall(self, bands, khz, what=None):
        m = q.measure(bands)
        self.assertEqual(sorted(set(m['wall'].tolist())), [khz], what)
        self.assertEqual((m['p50'], m['p75']), (khz, khz), what)
        return m

    def test_walls_are_found(self):
        for khz in (12, 16, 19, 20):
            m = self.wall(moments((int(khz * 4), 80)), khz - .25, khz)
            self.assertEqual((m['shelf'], m['residue']), (-40, -120), f'{khz} kHz: how loud it is below and above the wall')
        self.wall(moments((86, 80)), 21.25, 'the highest one it can find')

    def test_sound_up_to_the_top_has_no_wall(self):
        self.wall(moments(), q.NO_WALL)

    def test_which_drop_is_the_wall(self):
        for what, steps, khz in (('the lowest big one, not the biggest', ((64, 30), (80, 60)), 15.75),
                                 ('27 dB is a big one', ((64, 27), (80, 60)), 15.75),
                                 ('26 dB is not, so the biggest one counts', ((64, 26), (80, 60)), 19.75),
                                 ('19 dB is enough when there is no other', ((64, 19),), 15.75),
                                 ('18 dB is not', ((64, 18),), q.NO_WALL),
                                 ('nothing below 10 kHz counts', ((36, 30), (64, 27)), 15.75)):
            self.wall(moments(*steps, top=-20), khz, what)

    def test_a_drop_that_gets_steeper_is_followed_for_three_bands(self):
        """It's over 26 dB from 15.5 kHz on, and steepest at 16.5."""
        self.wall(moments(*((60 + i, 4 * i) for i in range(1, 9))), 16.25)

    def test_the_wall_of_most_moments_and_of_a_quarter(self):
        m = q.measure(np.concatenate([moments((64, 80), count=60), moments((80, 80), count=40)]))
        self.assertEqual((m['p50'], m['p75'], len(m['wall'])), (15.75, 19.75, 100))

    def test_walls_at_many_heights(self):
        """31 moments, so number 15 is the middle, and three quarters are between number 22 and 23."""
        m = q.measure(np.concatenate([moments((61 + max(0, i - 5), 80), count=1) for i in range(31)]))
        self.assertEqual((len(m['wall']), m['p50'], m['p75']), (31, 17.5, 19.375))

    def test_exactly_30_of_100_are_judged(self):
        self.assertEqual(len(q.measure(np.concatenate([moments(count=1, top=-40 - i / 10) for i in range(100)]))['wall']), 30)

    def test_silent_moments_do_not_count(self):
        def only(inside, outside=-160, edges=None):
            """inside: how loud it is from 10 to 14 kHz, which decides. edges: the first and the last band of that"""
            a = moments(top=outside)
            a[:, 40:56] = inside
            if edges:
                a[:, [40, 55]] = edges
            return a
        self.assertIsNone(q.measure(only(-95, -40)), '-95 dB is silence, whatever there is elsewhere')
        self.assertIsNotNone(q.measure(only(-94)), '-94 dB is not')
        self.assertIsNotNone(q.measure(only(-96, edges=-87)), 'all of 10 to 14 kHz counts')

    def test_how_many_moments_are_enough(self):
        silence = moments(top=-95)
        self.assertIsNone(q.measure(np.concatenate([silence, moments(count=29)])), '29 are too few')
        self.assertEqual(len(q.measure(np.concatenate([silence, moments(count=30)]))['wall']), 30)

    def test_only_the_moments_with_the_most_treble_are_judged(self):
        bright = moments((80, 80), count=30)
        self.assertEqual(len(self.wall(np.concatenate([moments((64, 40), count=70, top=-60), bright]), 19.75)['wall']), 30)
        loud = moments((64, 80), count=70, top=-20)
        loud[:, 52:60] = -41                    # louder everywhere, but not from 13 to 15 kHz
        self.wall(np.concatenate([loud, bright]), 19.75, 'only 13 to 15 kHz decides what is bright')
        for band in (52, 59):
            a = np.concatenate([moments((64, 80), count=70), bright])
            a[70:, band] += 1
            self.wall(a, 19.75, f'band {band} is part of that')

    def test_levels_below_and_above_the_wall(self):
        a = moments((64, 80))
        a[:, 61:64] = -50, -60, -70             # the drop is steepest from the first two of these on
        a[:, 82:86] = -100, -110, -104, -118    # 20.5 to 21.5 kHz
        m = q.measure(a)
        self.assertAlmostEqual(m['shelf'], -55, places=3)
        self.assertAlmostEqual(m['residue'], -108, places=3)


class Judge(unittest.TestCase):
    def check(self, what, m, lossless, kbps, codec, verdict, khz, looks, reason):
        """m: what is different from a sound that always stops at 16 kHz"""
        m = dict(dict(wall=np.full(100, 16.), p50=16., p75=16., shelf=-60., residue=-130.), **m)
        got = q.judge(lossless, kbps, m, codec)
        self.assertEqual(got[:3], (verdict, khz, looks), what)
        self.assertRegex(got[3], reason, what)

    def test_lossless(self):
        faint, fake = 'faint sound above that', '^Lossless file made from a lossy source$'
        for what, p50, p75, residue, verdict, looks, reason in (
                ('up to the top', q.NO_WALL, q.NO_WALL, -130, q.OK, 'full range', '^$'),
                ('just above 20.6', 20.61, 20.61, -130, q.OK, 'full range', '^$'),
                ('at 20.6', 20.6, 20.6, -130, q.FAKE, '~320k / Opus', fake),
                ('at 20.6, but a quarter is higher', 20.6, 20.61, -130, q.CHECK, '~320k / Opus', faint),
                ('nothing above the wall', 16., 16., -115, q.FAKE, '~128k', fake),
                ('something above the wall', 16., 16., -114.9, q.CHECK, '~128k', faint)):
            self.check(what, dict(p50=p50, p75=p75, residue=residue), True, 1411, 'pcm_s16le', verdict, p50, looks, reason)

    def test_how_high_each_bit_rate_has_to_reach(self):
        for kbps, need in ((320, 19.6), (300, 19.6), (299, 19.0), (240, 19.0), (239, 17.9), (180, 17.9), (179, 16.9), (150, 16.9)):
            self.check(f'{kbps} at {need} kHz', dict(wall=np.full(100, need)), False, kbps, 'mp3', q.OK, need, 'as claimed', '^$')
            self.check(f'{kbps} below {need} kHz', dict(wall=np.full(100, need - .01)), False, kbps, 'mp3', q.FAKE, 16.0, '~128k',
                       r'^Never really gets above 16\.0 kHz$')

    def test_how_often_it_has_to_reach_that(self):
        for share, shelf, verdict, khz, looks, reason in (
                (13, -60, q.OK, 19.6, 'as claimed', '^$'),
                (12, -60, q.CHECK, 16.0, '~128k', r'^It only rarely reaches 19\.6 kHz$'),
                (8, -60, q.CHECK, 16.0, '~128k', r'^It only rarely reaches 19\.6 kHz$'),
                (7, -60, q.FAKE, 16.0, '~128k', 'Never really'),
                (7, -90, q.FAKE, 16.0, '~128k', 'Never really'),
                (7, -90.1, q.CHECK, 16.0, '~128k', 'very little treble')):
            wall = np.array([19.6] * share + [16.0] * (100 - share))
            self.check(f'{share}%, {shelf} dB below the wall', dict(wall=wall, shelf=shelf), False, 320, 'mp3', verdict, khz, looks, reason)

    def test_a_real_one_that_goes_higher_than_it_has_to(self):
        self.check('192', dict(wall=np.full(100, 20.), p75=20.), False, 192, 'mp3', q.OK, 20.0, 'as claimed', '^$')

    def test_what_is_never_a_fake(self):
        honest = 'Low bitrate, but honest about it'
        for kbps, codec, reason in ((149, 'mp3', honest), (149, 'aac', honest), (149, 'opus', honest), (0, 'aac', honest), (150, 'opus', '^$'),
                                    (320, 'opus', '^$')):
            self.check(f'{codec} {kbps}', {}, False, kbps, codec, q.OK, 16.0, '~128k', reason)

    def test_how_high_a_real_one_goes(self):
        for lossless, kbps, khz in ((True, 1411, 22.0), (True, 0, 22.0), (False, 320, 20.0), (False, 300, 20.0), (False, 299, 19.5), (False, 240, 19.5),
                                    (False, 239, 18.7), (False, 180, 18.7), (False, 179, 17.2), (False, 150, 17.2), (False, 149, 16.0), (False, 0, 16.0)):
            self.assertEqual(q.should_reach(lossless, kbps), khz, (lossless, kbps))

    def test_what_a_wall_looks_like_and_is_worth(self):
        for khz, name, worth in ((10.0, '~128k', 128), (16.4, '~128k', 128), (16.41, '~160k', 160), (17.6, '~160k', 160), (17.61, '~192k', 192),
                                 (19.3, '~192k', 192), (19.31, '~256k', 256), (19.6, '~256k', 256), (19.61, '~320k / Opus', 320),
                                 (20.6, '~320k / Opus', 320), (20.61, 'full range', 320), (q.NO_WALL, 'full range', 320)):
            self.assertEqual((q.looks_like(khz), q.level(True, 1411, 'flac', q.FAKE, khz)), (name, worth), khz)


class Results(unittest.TestCase):
    def test_what_is_known_about_a_missing_file(self):
        self.assertEqual(q.result('C:/Music/01 - gone.mp3', q.MISSING), dict(
            path='C:/Music/01 - gone.mp3', verdict='MISSING', claims='', cutoff=0.0, expected=0.0, looks='', level=0, reason='', search='gone',
            problems=[], kbps=0, seconds=0, stops=0, rate=0, channels=0, bits=0, said=''))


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

    def test_the_owner_knows_better(self):
        for what, verdict, claims, level, kbps, stops, good, fake in (       # good, fake: mark, bars and good enough for a gig after that answer
                ('not sure 320', q.CHECK, 'MP3 320', 192, 320, 0, ('good', '2', True), ('fake', '1', False)),
                ('not sure 320 that may be real', q.CHECK, 'MP3 320', 320, 320, 0, ('good', '2', True), ('fake', '2', False)),
                ('not sure 300', q.CHECK, 'MP3 300', 192, 300, 0, ('good', '2', True), ('fake', '1', False)),
                ('not sure 192', q.CHECK, 'MP3 192', 192, 192, 0, ('good', '1', True), ('fake', '1', False)),
                ('not sure AAC worth 320', q.CHECK, 'AAC 256', 320, 256, 0, ('good', '2', True), ('fake', '2', False)),
                ('not sure FLAC', q.CHECK, 'FLAC lossless', 192, 900, 0, ('good', '3', True), ('fake', '1', False)),
                ('fake WAV worth 320', q.FAKE, 'WAV lossless', 320, 1411, 0, ('good', '3', True), ('fake', '2', False)),
                ('real WAV', q.OK, 'WAV lossless', 320, 1411, 0, ('good', '3', True), ('fake', '2', False)),
                ('fake 320', q.FAKE, 'MP3 320', 128, 320, 0, ('good', '2', True), ('fake', '1', False)),
                ('cut off', q.CHECK, 'WAV lossless', 320, 1411, 99, ('fake', '1', False), ('fake', '1', False)),
                ('gone', q.MISSING, '', 0, 0, 0, ('broken', '', False), ('broken', '', False)),
                ('unreadable', q.ERROR, '', 0, 0, 0, ('broken', '', False), ('broken', '', False))):
            for said, wanted in (('good', good), ('fake', fake)):
                r = dict(q.result('x', verdict), claims=claims, level=level, kbps=kbps, stops=stops, said=said)
                self.assertEqual((q.state(r), q.bars(r), q.good_enough(r)), wanted, f'{what}, said {said}')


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

    def test_steps_of_the_bit_rate(self):
        for kbps, worth in ((300, 320), (299, 256), (240, 256), (239, 192), (180, 192), (179, 160), (150, 160), (149, 128)):
            self.assertEqual(q.level(False, kbps, 'mp3', q.OK, 16.0), worth, kbps)
