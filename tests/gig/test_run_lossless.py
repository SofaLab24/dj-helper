"""python -m unittest - a playlist becomes lossless: as a copy, and in the rekordbox library itself."""
import os
import unittest
from unittest import mock

import av
import mutagen
import numpy as np
from mutagen.flac import Picture

from gig import convert
from tests.gig.test_convert import PNG
from tests.gig.test_one_playlist import CDJ
from tests.gig.world import DULL, NEW, Gig

NOBODY = 'Nobody has it lossless'


def samples(path):
    with av.open(path) as c:
        return np.concatenate([f.to_ndarray().reshape(-1) for f in c.decode(audio=0)])


class Lossless(Gig):
    """Small.mp3 is a good MP3 320 in Friday and Saturday, and somebody has it as a FLAC."""

    def setUp(self):
        super().setUp()
        self.small = self.add('Small.mp3', 'libmp3lame', '1', '2', kbps=320)
        self.flac = self.somebody('Small.mp3', 'Large.flac', 'flac', title='Žąsis', artist='Kolm')
        t, p = mutagen.File(self.flac), Picture()
        p.data, p.mime, p.type = PNG, 'image/png', 3
        t.add_picture(p)
        t.save()
        self.api.library()

    def ready(self, playlist='1', **more):
        return super().ready(playlist, **{'sound': 'Lossless', **more})

    def names(self, of=f'Friday ({CDJ} lossless)'):
        return super().names(of=of)


class Copy(Lossless):
    def test_everything_becomes_lossless(self):
        s = self.ready()
        self.assertEqual((s['state'], s['folder'], self.finder.first), ('done', f'Friday ({CDJ} lossless)', 'aiff'))
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Better.aiff', 'Large.aiff'], 'what the owner has stays a WAV')
        self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac', 'Small.mp3'])

    def test_a_flac_becomes_an_aiff_with_the_same_sound_and_words(self):
        for player in (CDJ, NEW):
            self.ready(player=player)
            made = os.path.join(self.home, f'Friday ({player} lossless)', 'Large.aiff')
            self.assertTrue(np.array_equal(samples(made), samples(self.flac)), player)
            t = mutagen.File(made).tags
            self.assertEqual((str(t['TIT2']), str(t['TPE1']), [p.data for p in t.getall('APIC')]), ('Žąsis', 'Kolm', [PNG]), player)

    def test_a_found_aiff_goes_along_as_it_is(self):
        self.finder.files['Small.mp3'] = []
        self.somebody('Small.mp3', 'Whole.aiff', 'pcm_s16be')
        self.ready()
        self.assertEqual(self.names()[-1], 'Whole.aiff')
        self.assertNotIn('Whole.aiff', os.listdir(os.path.join(self.home, f'Friday ({CDJ} lossless)')))

    def test_a_flac_made_from_an_mp3_is_not_taken(self):
        self.finder.files['Small.mp3'] = []
        self.somebody('Small.mp3', 'From an mp3.flac', 'flac', sound=DULL)
        self.somebody('Small.mp3', 'A good mp3.mp3', 'libmp3lame', kbps=320)
        self.somebody('Small.mp3', 'Real.flac', 'flac')
        self.ready()
        self.assertEqual(self.names()[-1], 'Real.aiff')

    def test_nobody_has_it_lossless(self):
        self.finder.files = {'Small.mp3': [self.somebody('x', 'From an mp3.flac', 'flac', sound=DULL)]}
        self.assertEqual(self.ready()['state'], 'done')
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Fake.aiff', 'Small.mp3'], 'an MP3 never becomes an AIFF')
        self.assertEqual((self.row(self.small)['text'], self.row(self.fake)['text']), (NOBODY + '. 1 not good enough', NOBODY))

    def test_the_other_copy_stays(self):
        self.ready(sound='320+')
        self.ready()
        self.assertEqual(self.names(of=f'Friday ({CDJ})'), ['Good.wav', 'Song.aiff', 'Better.aiff', 'Small.mp3'])
        self.assertEqual(self.names()[-1], 'Large.aiff')
        self.assertEqual(len(self.api.copies()), 2)

    def test_an_mp3_that_was_found_before_is_no_use(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID = '2' AND ContentID != 'Fake.flac'")
        self.api.library()
        self.finder.files['Fake.flac'] = [self.somebody('x', 'Good enough.mp3', 'libmp3lame', kbps=320)]
        self.ready('2', sound='320+')
        self.assertEqual(self.names(of=f'Saturday ({CDJ})'), ['Good enough.mp3'])
        self.login = None
        self.assertEqual(self.api.get_ready('2', dict(sound='Lossless', player=CDJ, into='copy')), 'login')
        self.login = ('me', 'x')
        self.finder.files['Fake.flac'].append(self.better)
        self.ready('2')
        self.assertEqual((self.names(of=f'Saturday ({CDJ} lossless)'), self.finder.asked), (['Better.aiff'], ['Fake.flac'] * 2))

    def test_again_searches_nothing(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = '12'")
        self.api.library()
        self.ready()
        self.finder.asked.clear()
        self.login = None
        with mock.patch.object(convert, 'one', side_effect=AssertionError):
            self.assertEqual(self.ready()['state'], 'done', 'and it needs no login')
        self.assertEqual((self.finder.asked, self.names()), ([], ['Good.wav', 'Song.aiff', 'Better.aiff', 'Large.aiff']))


class Here(Lossless):
    def test_a_good_mp3_only_changes_here_and_a_fake_everywhere(self):
        self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff', 'Large.aiff'], ['Song.wav', 'Better.aiff', 'Small.mp3']])
        self.assertEqual(self.ask("SELECT FolderPath FROM djmdContent WHERE FolderPath LIKE '%Better.flac' OR FolderPath LIKE '%Large.flac'"), [])
        self.assertEqual(sorted(os.listdir(self.home)), ['Better.flac', 'Large.flac'], 'the downloads stay there')
        rows = self.api._list.rows
        self.assertEqual([rows[os.path.join(self.music, n)]['became'] for n in ('Better.aiff', 'Large.aiff', 'Song.aiff')], ['Replaced', 'Replaced', 'Converted'])
        self.right()

    def test_one_undo_brings_the_old_one_back(self):
        before = self.orders()
        self.ready(into='here')
        for name in ('Better.aiff', 'Large.aiff', 'Song.aiff'):
            self.assertIsInstance(self.api.undo(os.path.join(self.music, name), None), list, name)
        self.assertEqual(self.orders(), before)
        self.right()
        self.finder.asked.clear()
        with mock.patch.object(convert, 'one', side_effect=AssertionError):
            self.ready(into='here')
        self.assertEqual((self.order('1')[3:], self.finder.asked), (['Better.aiff', 'Large.aiff'], ['gone.mp3']), 'the same files again')

    def test_a_flac_that_can_not_be_converted(self):
        with mock.patch.object(convert, 'one', return_value='broken'):
            self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.wav', 'gone.mp3', 'Better.flac', 'Large.flac'], ['Song.wav', 'Better.flac', 'Small.mp3']])
        self.assertIn("can't be converted", self.row(self.small)['text'])

    def test_a_converted_file_that_disappears(self):
        real = self.api._converted_before
        with mock.patch.object(self.api, '_converted_before', lambda old, *more: None if old.endswith('Large.flac') else real(old, *more)):
            self.ready(into='here')
        self.assertIn('The converted file is gone', self.row(self.small)['text'])
        self.assertEqual(self.order('1')[3:], ['Better.aiff', 'Small.mp3'], 'the FLAC does not take its place')
        self.ready(into='here')
        self.assertEqual(self.order('1')[3:], ['Better.aiff', 'Large.aiff'])

    def test_nobody_has_it_lossless(self):
        self.finder.files.clear()
        self.ready(into='here')
        self.assertEqual((self.order('1')[-1], self.row(self.small)['text']), ('Small.mp3', NOBODY))

    def test_cues_wait(self):
        self.cues('Small.mp3', 2)
        self.assertEqual((self.ready(into='here')['state'], self.waits()), ('almost', {'Small.mp3': 'new'}))
        self.api.answer(self.small, 'use')
        self.assertEqual((self.order('1')[-1], self.order('2')[-1]), ('Large.aiff', 'Small.mp3'))


if __name__ == '__main__':
    unittest.main()
