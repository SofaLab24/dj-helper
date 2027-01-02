"""python -m unittest - Convert WAV, FLAC, ALAC and refused AIFF to AIFF: cues, space, broken file, Undo, and reusing converted files."""
import os
import unittest
from unittest import mock

from mutagen import id3
from mutagen.aiff import AIFF

import files
import settings
from gig import convert, run
from tests.pretend.gig import NOISE, Gig, encode


class ConvertLossless(Gig):
    def setUp(self):
        super().setUp()
        self.wav = self.add('Tin Parade - Overpass.wav', 'pcm_s16le', '1', '2')
        self.flac = self.add('Kolm - Ninth Floor.flac', 'flac', '1')
        self.aiff = self.add('Heron Club - Saltwater.aiff', 'pcm_s16be', '1')
        self.api.library()

    def run_convert(self, tracks, place='1'):
        self.assertEqual(self.api.same_everywhere(tracks, place), '')

    def test_single_wav_and_flac_become_aiff_and_originals_stay(self):
        """WAV and FLAC become AIFF in every playlist; normal AIFF is ignored; originals stay on disk."""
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

    def overwrite(self, path, sound=NOISE[:, ::-1].copy()):
        encode(path, 'pcm_s16be', sound)
        self.compared.clear()
        self.converted.clear()
        return files.stamp(path)

    def test_an_overwritten_aiff_is_left_alone_and_converted_anew(self):
        """Also when it was overwritten before Undo moved it, when Explorer kept the date of the other file, and when only replaced.json knows it."""
        for when in ('after Undo', 'before Undo', 'an older version'):
            with self.subTest(when):
                wav = self.add(f'Wren - {when}.wav', 'pcm_s16le', '1')
                self.api.library()
                self.run_convert([[wav, []]])
                aiff = os.path.join(self.music, f'Wren - {when}.aiff')
                if when == 'before Undo':
                    self.overwrite(aiff)
                self.api.undo(aiff, None)
                there = os.path.join(self.home, os.path.basename(aiff))
                if when == 'an older version':
                    files.save(settings.beside('replaced.json'), **{os.path.normcase(wav): there})
                    self.api._memory()._all.clear()
                wrong = self.overwrite(there) if when != 'before Undo' else files.stamp(there)
                files.save(settings.beside('replaced.json'), **{os.path.normcase(wav): there})
                self.converted.clear()
                self.other = True
                self.run_convert([[wav, []]])
                self.assertEqual([job[0] for job in self.converted], [wav])
                new, = [r['path'] for r in self.api._list.results if os.path.basename(r['path']).startswith(f'Wren - {when}')]
                self.assertNotEqual(files.stamp(new), wrong, 'the wrong recording is in the playlist')
                self.assertEqual(files.stamp(there), wrong, 'the overwritten one was touched')
                self.assertEqual(len(self.compared), 1)
                self.other = False

    def test_an_aiff_with_other_tags_is_used_again(self):
        """Its sound is compared once. It's the same, so nothing is converted twice."""
        self.run_convert([[self.wav, []]])
        aiff = os.path.join(self.music, 'Tin Parade - Overpass.aiff')
        self.api.undo(aiff, None)
        there = os.path.join(self.home, 'Tin Parade - Overpass.aiff')
        files.save(settings.beside('replaced.json'), **{os.path.normcase(self.wav): there})
        tags = AIFF(there)
        tags.tags.add(id3.TKEY(encoding=3, text='8A'))
        tags.save()
        for _ in range(2):
            self.compared.clear() if _ else None
            with mock.patch.object(convert, 'many', side_effect=AssertionError('converted twice')):
                self.run_convert([[self.wav, []]])
            self.assertIn('Tin Parade - Overpass.aiff', self.order('1'))
            self.assertEqual(len(self.compared), 0 if _ else 1)
            self.api.undo(aiff, None)
            files.save(settings.beside('replaced.json'), **{os.path.normcase(self.wav): there})

    def test_stop_while_it_compares(self):
        """Stop ends it after the file that is just compared, and Stop for one track leaves that one out."""
        paths = [self.add(f'Wren - {n}.wav', 'pcm_s16le', '1') for n in ('Dawn', 'Noon', 'Dusk')]
        self.api.library()
        self.run_convert([[p, []] for p in paths])
        aiffs = [os.path.join(self.music, f'Wren - {n}.aiff') for n in ('Dawn', 'Noon', 'Dusk')]
        for aiff in aiffs:
            self.api.undo(aiff, None)
        there = [os.path.join(self.home, os.path.basename(p)) for p in aiffs]
        files.save(settings.beside('replaced.json'), **{os.path.normcase(a): b for a, b in zip(paths, there)})
        for path in there:
            os.utime(path, ns=(2 * 10 ** 18, 2 * 10 ** 18))

        for press, asked in ((self.api.stop_getting_ready, ['Dawn']), (lambda: self.api.stop_track(paths[1]), ['Dawn', 'Dusk'])):
            compared = []

            def same(a, b):
                compared.append(os.path.basename(a)[7:11])
                press()
                return True
            files.save(settings.beside('versions.json'), **dict.fromkeys(files.load(settings.beside('versions.json'))))
            with mock.patch.object(self.api, '_same', same):
                self.run_convert([[p, []] for p in paths])
            self.assertEqual(compared, asked)

    def test_another_track_counts_more_than_the_sound(self):
        self.run_convert([[self.wav, []]])
        self.api.undo(os.path.join(self.music, 'Tin Parade - Overpass.aiff'), None)
        there = os.path.join(self.home, 'Tin Parade - Overpass.aiff')
        os.utime(there, ns=(2 * 10 ** 18, 2 * 10 ** 18))
        self.assertTrue(self.api._files.same(self.wav, there))
        pair = '|'.join(sorted(map(os.path.normcase, (self.wav, there))))
        self.api.same_track(pair, 'other')
        self.assertFalse(self.api._files.same(self.wav, there))
        self.api.same_track(pair, '')
        self.assertTrue(self.api._files.same(self.wav, there), 'the answer was taken back')

    def test_an_unchanged_aiff_is_not_compared(self):
        self.run_convert([[self.wav, []]])
        self.api.undo(os.path.join(self.music, 'Tin Parade - Overpass.aiff'), None)
        self.compared.clear()
        with mock.patch.object(convert, 'many', side_effect=AssertionError('converted twice')):
            self.run_convert([[self.wav, []]])
        self.assertEqual(self.compared, [])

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

        def partial(sources, home, stop, heard, dropped):
            good = {p: s for p, s in sources.items() if p != self.wav}
            if self.wav in sources:
                heard(self.wav, '', 'broken')
            if good:
                real_many(good, home, stop, heard, dropped)

        with mock.patch.object(convert, 'many', side_effect=partial):
            self.run_convert([[self.wav, []], [self.flac, []]])
        self.assertIn('Tin Parade - Overpass.wav', self.order('1'))
        self.assertIn('Kolm - Ninth Floor.aiff', self.order('1'))
        self.assertEqual(self.row(self.wav)['text'], "It can't be converted")
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertEqual([(e['what'], e['text']) for e in failed], [('convert', "It can't be converted")])


if __name__ == '__main__':
    unittest.main()
