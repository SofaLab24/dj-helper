"""python -m unittest - Convert WAV, FLAC, ALAC and refused AIFF to AIFF: cues, space, broken file, Undo, and reusing converted files."""
import os
import unittest
from unittest import mock

from gig import convert, run
from tests.pretend.gig import Gig


class ConvertLossless(Gig):
    def setUp(self):
        super().setUp()
        self.wav = self.add('Tin Parade - Overpass.wav', 'pcm_s16le', '1', '2')
        self.flac = self.add('Kolm - Ninth Floor.flac', 'flac', '1')
        self.aiff = self.add('Heron Club - Saltwater.aiff', 'pcm_s16be', '1')
        self.api.library()

    def run_convert(self, tracks, place='1'):
        self.assertEqual(self.api.same_everywhere(tracks, place), '')

    def test_single_wav_and_flac_become_aiff_and_originals_stay_undeletable(self):
        """WAV and FLAC become AIFF in every playlist; normal AIFF is ignored; originals stay on disk and never in old_versions."""
        self.run_convert([[self.wav, []], [self.flac, []], [self.aiff, []]])
        wav_aiff = os.path.join(self.music, 'Tin Parade - Overpass.aiff')
        flac_aiff = os.path.join(self.music, 'Kolm - Ninth Floor.aiff')
        self.assertTrue(os.path.isfile(wav_aiff))
        self.assertTrue(os.path.isfile(flac_aiff))
        self.assertTrue(os.path.isfile(self.wav), 'original WAV stays on disk')
        self.assertTrue(os.path.isfile(self.flac), 'original FLAC stays on disk')
        self.assertIn('Tin Parade - Overpass.aiff', self.order('1'))
        self.assertIn('Tin Parade - Overpass.aiff', self.order('2'))
        self.assertIn('Kolm - Ninth Floor.aiff', self.order('1'))
        self.assertIn('Heron Club - Saltwater.aiff', self.order('1'))
        self.assertEqual(self.api.old_versions(), [], 'converted originals can never be deleted')
        acts = [(e['what'], e['was'], e['now'], e['path']) for e in self.api.activity()]
        self.assertCountEqual(acts, [('convert', '', '3', wav_aiff), ('convert', '', '3', flac_aiff)])
        self.right()

    def test_refused_aiff_is_converted_to_compatible_aiff(self):
        """An AIFF that some players refuse (e.g. 96 kHz) is converted to 48 kHz AIFF."""
        hi = self.add('High - Rate.aiff', 'pcm_s16be', '1', sr=96000)
        self.api.library()
        self.assertTrue(self.api._list.rows[hi]['problems'])
        self.run_convert([[hi, []]])
        converted = next(p for p in self.order('1') if p.startswith('High - Rate') and p != 'High - Rate.aiff')
        r = self.api._list.rows[os.path.join(self.music, converted)]
        self.assertEqual((r['rate'], r['problems']), (48000, []))
        self.right()

    def test_undo_puts_old_back_marks_kept_and_reconvert_reuses_file(self):
        """Undo brings the WAV back and marks it kept so Convert N leaves it out; converting it again reuses the AIFF and clears kept."""
        self.run_convert([[self.wav, []]])
        aiff = os.path.join(self.music, 'Tin Parade - Overpass.aiff')
        self.reopened()
        rows = self.api.undo(aiff, None)
        self.assertIsInstance(rows, list)
        self.assertIn('Tin Parade - Overpass.wav', self.order('1'))
        self.assertIn('Tin Parade - Overpass.wav', self.order('2'))
        self.assertEqual(self.api._memory().tried(self.wav), run.KEPT)
        self.assertEqual(self.api.activity(), [])
        self.assertFalse(os.path.isfile(aiff), 'AIFF moved back to Music\\DJ Helper')
        self.right()
        # Converting it again from its row reuses the AIFF from Music\DJ Helper without calling convert.many
        with mock.patch.object(convert, 'many', side_effect=AssertionError('should reuse converted file')):
            self.run_convert([[self.wav, []]])
        self.assertIn('Tin Parade - Overpass.aiff', self.order('1'))
        self.assertEqual(self.api._memory().tried(aiff), '', 'new AIFF does not inherit You kept the old one')
        self.assertEqual(self.api._memory().tried(self.wav), '', 'WAV kept state cleared when converted again')
        self.right()

    def test_multi_file_unify_after_solo_convert_undo_clears_kept(self):
        """Finding 4: multi-file _unify after an earlier solo Convert + Undo does not leak 'You kept the old one' onto the new AIFF."""
        self.run_convert([[self.flac, []]])
        aiff = os.path.join(self.music, 'Kolm - Ninth Floor.aiff')
        self.api.undo(aiff, None)
        self.assertEqual(self.api._memory().tried(self.flac), run.KEPT)
        mp3 = self.add('Kolm - Ninth Floor.mp3', 'libmp3lame', '2', kbps=320)
        self.api.library()
        self.run_convert([[self.flac, [mp3]]])
        self.assertEqual(self.api._memory().tried(aiff), '', 'multi-file AIFF does not inherit You kept the old one')
        self.assertEqual(self.api._memory().tried(self.flac), '')
        self.right()

    def test_cues_asks_before_converting_and_other_tracks_go_on(self):
        """A WAV with cues asks AIFF everywhere / Keep both while the FLAC converts; Keep both remembers it, Use proceeds."""
        self.cues('Tin Parade - Overpass.wav', 3)
        self.api.library()
        self.run_convert([[self.wav, []], [self.flac, []]])
        self.assertIn('Kolm - Ninth Floor.aiff', self.order('1'))
        self.assertIn('Tin Parade - Overpass.wav', self.order('1'))
        self.assertEqual(self.waits(), {'Tin Parade - Overpass.wav': 'same'})
        self.assertEqual(self.row(self.wav)['text'], 'The WAV has 3 cues')
        self.api.answer(self.wav, 'keep')
        self.assertIn('Tin Parade - Overpass.wav', self.order('1'))
        self.assertIn('Tin Parade - Overpass.aiff', self.order('1'))
        self.assertEqual(self.api._memory().tried(self.wav), run.SET)
        # After Undo, pressing Convert in its row asks again; choosing Use converts it
        self.api.undo(os.path.join(self.music, 'Tin Parade - Overpass.aiff'), None)
        self.run_convert([[self.wav, []]])
        self.assertEqual(self.waits(), {'Tin Parade - Overpass.wav': 'same'})
        self.api.answer(self.wav, 'use')
        self.assertIn('Tin Parade - Overpass.aiff', self.order('1'))
        self.assertIn('Tin Parade - Overpass.aiff', self.order('2'))
        self.right()

    def test_not_enough_space_changes_nothing_and_reports_error(self):
        before = self.orders()
        with mock.patch.object(convert, 'check_space', side_effect=convert.NoSpace(5_000_000_000, 1_000_000_000)):
            self.run_convert([[self.wav, []], [self.flac, []]])
        s = self.api.getting_ready()
        self.assertEqual(s['state'], 'failed')
        self.assertIn('not enough space', s['text'])
        self.assertEqual(self.orders(), before)

    def test_unconvertible_file_stays_and_row_says_why(self):
        real_many = convert.many

        def partial(sources, home, stop, heard):
            good = {p: s for p, s in sources.items() if p != self.wav}
            if self.wav in sources:
                heard(self.wav, '', 'broken')
            if good:
                real_many(good, home, stop, heard)

        with mock.patch.object(convert, 'many', side_effect=partial):
            self.run_convert([[self.wav, []], [self.flac, []]])
        self.assertIn('Tin Parade - Overpass.wav', self.order('1'))
        self.assertIn('Kolm - Ninth Floor.aiff', self.order('1'))
        self.assertEqual(self.row(self.wav)['text'], "It can't be converted")
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertEqual([(e['what'], e['text']) for e in failed], [('convert', "It can't be converted")])


if __name__ == '__main__':
    unittest.main()
