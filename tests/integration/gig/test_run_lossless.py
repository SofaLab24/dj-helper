"""python -m unittest - a playlist becomes lossless: as a copy, and in the rekordbox library itself."""
import os
import unittest
from unittest import mock

import av
import mutagen
import numpy as np
from mutagen.flac import Picture

from check import realquality as q
from gig import convert
from tests.integration.gig.test_convert import PNG
from tests.pretend.gig import CDJ, DULL, NEW, NOISE, Gig

NOBODY = 'Nobody has it lossless'
SPARE = "Nobody has it lossless, so it's an MP3 320 now"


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

    def mp3(self, *tracks):
        """Somebody has an MP3 320 for them."""
        path = self.somebody('x', 'A good mp3.mp3', 'libmp3lame', kbps=320)
        for t in tracks:
            self.finder.files.setdefault(t, []).append(path)

    def only_mp3(self, *tracks):
        self.finder.files = {}
        self.mp3(*tracks)

    def maybe(self):
        """The app isn't sure about this MP3 in Friday and Saturday."""
        path = self.add('Maybe.mp3', 'libmp3lame', '1', '2', sound=NOISE * .001, kbps=320)     # too quiet
        self.api.library()
        self.assertEqual(q.state(self.api._list.rows[path]), 'unsure')
        return path


class Copy(Lossless):
    def test_everything_becomes_lossless(self):
        s = self.ready()
        self.assertEqual((s['state'], s['folder'], self.finder.small), ('done', f'Friday ({CDJ} lossless)', False))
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
        self.mp3('Small.mp3')
        self.somebody('Small.mp3', 'Real.flac', 'flac')
        self.ready()
        self.assertEqual(self.names()[-1], 'Real.aiff')

    def test_nobody_has_it_lossless(self):
        self.finder.files = {'Small.mp3': [self.somebody('x', 'From an mp3.flac', 'flac', sound=DULL)]}
        self.assertEqual(self.ready()['state'], 'done')
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Fake.aiff', 'Small.mp3'], 'an MP3 never becomes an AIFF')
        self.assertEqual((self.row(self.small)['text'], self.row(self.fake)['text']), (NOBODY + '. 1 not good enough', 'Nobody has a better one'))

    def test_the_other_copy_stays(self):
        self.ready(sound='320+')
        self.ready()
        self.assertEqual(self.names(of=f'Friday ({CDJ})'), ['Good.wav', 'Song.aiff', 'Better.aiff', 'Small.mp3'])
        self.assertEqual(self.names()[-1], 'Large.aiff')
        self.assertEqual(len(self.api.copies()), 2)

    def test_a_bad_track_gets_an_mp3_and_a_good_one_stays(self):
        self.only_mp3('Fake.flac', 'Small.mp3')
        self.assertEqual(self.ready()['state'], 'done')
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'A good mp3.mp3', 'Small.mp3'])
        self.assertEqual((self.row(self.fake)['text'], self.row(self.small)['text']), (SPARE, NOBODY + '. 1 not good enough'))

    def test_a_flac_beats_an_mp3(self):
        """Also one that the pretend finder only has after the MP3: the real one sorts them."""
        self.mp3('Fake.flac')
        self.ready()
        self.assertEqual((self.names()[2], self.row(self.fake)['text']), ('Better.aiff', ''))

    def test_a_fake_flac_loses_against_an_mp3(self):
        self.finder.files = {'Fake.flac': [self.somebody('x', 'From an mp3.flac', 'flac', sound=DULL)]}
        self.mp3('Fake.flac')
        self.ready()
        self.assertEqual((self.names()[2], self.row(self.fake)['text']), ('A good mp3.mp3', SPARE))

    def test_another_version_that_is_an_mp3(self):
        self.only_mp3('Fake.flac')
        self.other = True
        self.ready()
        self.assertIn('another version', self.row(self.fake)['text'])
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.names()[2], self.row(self.fake)['text']), ('A good mp3.mp3', SPARE))

    def found_before(self):
        """An MP3 for the only track of Saturday."""
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID = '2' AND ContentID != 'Fake.flac'")
        self.api.library()
        self.only_mp3('Fake.flac')
        self.ready('2', sound='320+')
        self.assertEqual(self.names(of=f'Saturday ({CDJ})'), ['A good mp3.mp3'])
        self.finder.files, self.finder.asked = {}, []

    def saturday(self):
        return self.names(of=f'Saturday ({CDJ} lossless)'), self.row(self.fake)['text'], self.finder.asked

    def test_an_mp3_from_before_does_not_stop_the_search(self):
        self.found_before()
        self.login = None
        self.assertEqual(self.api.get_ready('2', dict(sound='Lossless', player=CDJ, into='copy')), 'login')
        self.login = ('me', 'x')
        self.assertGreater(self.api.plan('2', dict(sound='Lossless'))['seconds'], 60)
        self.finder.files['Fake.flac'] = [self.better]
        self.ready('2')
        self.assertEqual(self.saturday(), (['Better.aiff'], '', ['Fake.flac']))

    def test_an_mp3_from_before_when_nobody_has_it_lossless(self):
        self.found_before()
        self.mp3('Fake.flac')
        for n in (1, 2):
            self.ready('2')
            self.assertEqual(self.saturday(), (['A good mp3.mp3'], SPARE, ['Fake.flac'] * n))
        self.assertEqual(len([f for f in os.listdir(self.home) if f.endswith('.mp3')]), 1, 'it is not downloaded again')

    def test_an_mp3_from_before_without_soulseek(self):
        self.found_before()
        self.assertEqual(self.api.get_ready('2', dict(sound='Lossless', player=CDJ, into='copy'), True), '')
        self.assertEqual(self.saturday(), (['A good mp3.mp3'], 'Not searched, because you pressed Skip', []))

    def test_an_mp3_from_before_when_the_login_is_gone(self):
        self.found_before()
        with mock.patch.object(self.api, '_logged_in', side_effect=[True, False]):
            self.ready('2')
        self.assertEqual(self.saturday()[:2], (['A good mp3.mp3'], 'Log in to Soulseek to look for a better one'))

    def test_an_mp3_from_before_when_soulseek_is_down(self):
        self.found_before()
        down = dict(state='offline', text='Soulseek could not be reached', better=False, new=[], done=0, total=1, tracks=[])
        with mock.patch.object(self.finder, 'status', return_value=down):
            self.ready('2')
        self.assertEqual(self.saturday(), (['A good mp3.mp3'], 'Soulseek could not be reached', ['Fake.flac']))

    def test_an_mp3_from_before_is_no_use_for_a_good_track(self):
        self.only_mp3('Small.mp3')
        self.api._memory().keep(self.small, 'found', self.finder.files['Small.mp3'][0])
        self.ready()
        self.assertEqual((self.names()[-1], self.row(self.small)['text']), ('Small.mp3', NOBODY + '. 1 not good enough'))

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
    def test_a_better_one_goes_into_every_playlist(self):
        self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff', 'Large.aiff'], ['Song.aiff', 'Better.aiff', 'Large.aiff']])
        self.assertEqual(self.ask("SELECT FolderPath FROM djmdContent WHERE FolderPath LIKE '%Better.flac' OR FolderPath LIKE '%Large.flac'"), [])
        self.assertEqual(sorted(os.listdir(self.home)), ['Better.flac', 'Large.flac'], 'the downloads stay there')
        rows = self.api._list.rows
        self.assertEqual([rows[os.path.join(self.music, n)]['became'] for n in ('Better.aiff', 'Large.aiff', 'Song.aiff')], ['Replaced', 'Replaced', 'Converted'])
        self.right()

    def test_an_mp3_that_may_be_good_changes_everywhere_too(self):
        maybe = self.maybe()
        self.only_mp3('Maybe.mp3')
        self.ready(into='here')
        self.assertEqual((self.order('1')[-1], self.row(maybe)['text']), ('Maybe.mp3', NOBODY + '. 1 not good enough'), 'another MP3 is no use')
        self.somebody('Maybe.mp3', 'Sure.flac', 'flac')
        self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual((self.order('1')[-1], self.order('2')[-1]), ('Sure.aiff', 'Sure.aiff'))

    def test_one_undo_brings_the_old_one_back(self):
        before = self.orders()
        self.ready(into='here')
        for name in ('Better.aiff', 'Large.aiff', 'Song.aiff'):
            self.assertIsInstance(self.api.undo(os.path.join(self.music, name), None), list, name)
        self.assertEqual(self.orders(), before)
        self.right()
        self.finder.asked.clear()
        self.converted.clear()
        self.ready(into='here')
        self.assertEqual((self.order('1'), self.finder.asked), (['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.aiff', 'Small.mp3'], ['gone.mp3']), 'the old ones stay')
        self.assertEqual([os.path.basename(job[0]) for job in self.converted], ['Fake.flac'], 'Song.aiff is the same file again')

    def test_a_flac_that_can_not_be_converted(self):
        with mock.patch.object(convert, 'one', return_value='broken'):
            self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.wav', 'gone.mp3', 'Better.flac', 'Large.flac'], ['Song.wav', 'Better.flac', 'Large.flac']])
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

    def tried(self, path):
        self.reopened()
        return next(r['tried'] for r in self.api.status(0)['results'] if r['path'] == path)

    def test_an_upgrade_leaves_out_what_nobody_has(self):
        """The fake is an AIFF now, and sounds the same."""
        self.finder.files.clear()
        self.ready(into='here')
        there = os.path.join(self.music, 'Fake.aiff')
        self.assertEqual((self.tried(self.small), self.tried(there)), (NOBODY, 'Nobody has a better one'))
        self.api.undo(there, None)
        self.assertEqual(self.tried(self.fake), 'Nobody has a better one')

    def test_an_upgrade_does_not_leave_out_a_fake_when_an_mp3_is_there(self):
        """Only a lossless one was looked for, and the MP3 from before is good enough for an upgrade."""
        self.only_mp3('Fake.flac')
        self.ready()
        self.finder.files.clear()
        self.finder.asked.clear()
        self.api._memory().rest(self.small, '')
        self.ready()
        self.assertIn('Fake.flac', self.finder.asked)
        self.assertEqual((self.tried(self.fake), self.tried(self.small)), ('', NOBODY))

    def test_a_gig_that_was_stopped_does_not_leave_it_out_either(self):
        self.only_mp3('Fake.flac')
        self.ready()
        self.finder.files.clear()
        self.finder.asked.clear()

        def meanwhile():
            if any(t['path'] == self.fake and t['state'] == 'not found' for t in self.finder.tracks):
                self.api.stop_getting_ready()
        self.finder.meanwhile = meanwhile
        self.assertEqual(self.ready()['state'], 'stopped')
        self.assertIn('Fake.flac', self.finder.asked)
        self.assertEqual(self.tried(self.fake), '')

    def test_a_lossless_track_that_can_not_be_converted_is_not_left_out(self):
        self.finder.files.clear()
        with mock.patch.object(convert, 'one', return_value='broken'):
            self.ready()
        self.assertIn('Song.wav', self.finder.asked)
        self.assertEqual(self.tried(self.song), '')

    def test_a_fake_becomes_an_mp3_everywhere(self):
        self.only_mp3('Fake.flac')
        before = self.orders()
        self.ready(into='here')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'A good mp3.mp3', 'Small.mp3'], ['Song.aiff', 'A good mp3.mp3', 'Small.mp3']])
        self.assertEqual(self.row(self.fake)['text'], SPARE)
        self.api.undo(os.path.join(self.music, 'A good mp3.mp3'), None)
        self.api.undo(os.path.join(self.music, 'Song.aiff'), None)
        self.assertEqual(self.orders(), before)

    def test_keeping_a_fake_with_cues(self):
        self.only_mp3('Fake.flac')
        self.cues('Fake.flac')
        self.ready(into='here')
        self.api.answer(self.fake, 'keep')
        self.assertEqual((self.order('1')[3], self.row(self.fake)['text']), ('Fake.flac', 'You kept the old one'))

    def test_cues_wait(self):
        self.cues('Small.mp3', 2)
        self.assertEqual((self.ready(into='here')['state'], self.waits()), ('almost', {'Small.mp3': 'new'}))
        self.api.answer(self.small, 'use')
        self.assertEqual((self.order('1')[-1], self.order('2')[-1]), ('Large.aiff', 'Large.aiff'))


if __name__ == '__main__':
    unittest.main()
