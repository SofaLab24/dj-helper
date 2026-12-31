"""python -m unittest - which files are the right track, which one goes first, and which ones are the same version."""
import time
import unittest

from soulseek import choosing, finder
from soulseek.choosing import looser, matching, safe_name, shorter
from tests.pretend.soulseek import file


def fits(name, line='Artist - Song', whole=None, seconds=60, limit=320, **more):
    return choosing.fits(file(name, **more), line, whole or line, seconds, limit)


def sorted_out(typed, *files):
    """files: name, or name and seconds. Each is from somebody else. -> name, seconds and how many files, for each version"""
    files = [(f, 380) if isinstance(f, str) else f for f in files]
    found = choosing.versions([file(name, f'user {i}', seconds=s) for i, (name, s) in enumerate(files)], typed)
    return [(v.name, v.seconds, len(v.files)) for v in found]


class Choosing(unittest.TestCase):
    def test_only_the_first_artist(self):
        for line in ('Ann Lee & Bob - Song', 'Ann Lee, Bob - Song', 'Ann Lee + Bob - Song', 'Ann Lee / Bob - Song', 'Ann Lee x Bob - Song', 'Ann Lee X Bob - Song',
                     'Ann Lee vs Bob - Song', 'Ann Lee vs. Bob - Song', 'Ann Lee and Bob - Song', 'Ann Lee with Bob - Song', 'Ann Lee, Bob & Carl – Song'):
            self.assertEqual(looser(line), 'Ann Lee - Song', line)
        self.assertEqual(looser('Simon & Garfunkel - Me and You - Live'), 'Simon - Me and You - Live')

    def test_one_artist_stays(self):
        for line in ('Ann - Song', 'AC/DC - Song', 'Malcolm X - Song', 'Sandy Maxx - You & Me', '& Me - Song', 'Simon & Garfunkel', 'Ann-Lee and Bob', ''):
            self.assertEqual(looser(line), line)

    def test_every_word_has_to_be_there(self):
        self.assertTrue(fits(r'Music\Artist - Song.mp3'))
        self.assertFalse(fits(r'Music\Artist - Other.mp3'))
        self.assertFalse(fits(r'Music\Somebody - Song.mp3'))

    def test_artist_may_be_the_folder_but_the_title_may_not(self):
        self.assertTrue(fits(r'Artist\01 Song.mp3'))
        self.assertFalse(fits(r'Song\Artist - Track 1.mp3'))

    def test_accents_capitals_and_apostrophes(self):
        self.assertTrue(fits('BEYONCE - Dont Stop.mp3', 'Beyoncé - Don’t Stop'))
        self.assertTrue(fits('Mø - Łove.mp3', 'MO - Love'))
        self.assertTrue(fits('夜 - 東京.mp3', '夜 - 東京'))

    def test_types(self):
        for ending in ('mp3', 'FLAC', 'wav', 'aiff', 'aif'):
            self.assertTrue(fits(f'Artist - Song.{ending}'), ending)
        self.assertFalse(fits('Artist - Song.m4a'))
        self.assertFalse(fits('Artist - Song.mp3.exe'))
        self.assertFalse(fits('Artist - Song.mp3', size=0))

    def test_claimed_bitrate(self):
        self.assertFalse(fits('Artist - Song.mp3', kbps=256))
        self.assertTrue(fits('Artist - Song.mp3', kbps=256, limit=256))
        self.assertTrue(fits('Artist - Song.mp3', kbps=0), 'unknown')
        self.assertTrue(fits('Artist - Song.wav', kbps=1), 'only counts for MP3')

    def test_length(self):
        self.assertTrue(fits('Artist - Song.mp3', seconds=65))
        self.assertFalse(fits('Artist - Song.mp3', seconds=66))
        self.assertTrue(choosing.fits(file('Artist - Song.mp3', seconds=0), 'Artist - Song', 'Artist - Song', 300, 320))
        self.assertTrue(fits('Artist - Song.mp3', seconds=0))

    def test_another_version(self):
        for name in ('Song (Joe Remix)', 'Song (Radio Edit)', 'Song live', 'Song [Instrumental]', 'Song (A Cappella)',
                     'Song karaoke', 'Song (cover)', 'Song BOOTLEG', 'Song_mashup'):
            self.assertFalse(fits(f'Artist - {name}.mp3'), name)
        self.assertTrue(fits('Artist - Song (Joe Remix).mp3', 'Artist - Song (Joe Remix)'))
        self.assertTrue(fits(r'Live Sets\Artist - Song.mp3'), 'only the name counts')

    def test_best_first(self):
        files = [file('a.mp3', 'busy', free=False, speed=99), file('a.mp3', 'queue', queue=3), file('a.mp3', 'slow'),
                 file('a.mp3', 'far', seconds=63, speed=99), file('a.wav', 'lossless', queue=9),
                 file('a.mp3', 'fast', speed=9), file('a.wav', 'busy lossless', free=False)]
        self.assertEqual([f.user for f in sorted(files, key=lambda f: choosing.order(f, 60))],
                         ['lossless', 'busy lossless', 'fast', 'slow', 'far', 'queue', 'busy'])

    def test_lossless_or_mp3_first(self):
        files = [file('a.mp3', 'mp3', speed=99), file('a.wav', 'wav', speed=9), file('a.flac', 'flac'), file('a.aif', 'busy aif', free=False), file('a.aiff', 'aiff')]
        for small, wanted in ((False, ['wav', 'flac', 'aiff', 'busy aif', 'mp3']), (True, ['mp3', 'wav', 'flac', 'aiff', 'busy aif'])):
            self.assertEqual([f.user for f in sorted(files, key=lambda f: choosing.order(f, 60, small))], wanted, small)


class SearchText(unittest.TestCase):
    def test_punctuation_becomes_spaces(self):
        self.assertEqual(choosing.spaced('AC/DC - T.N.T. (-live) *x _y'), 'AC DC T N T live x y')

    def test_shorter(self):
        for line, less in (('Artist - Song (Original Mix)', 'Artist - Song'),
                           ('Artist - Song [Label 001]', 'Artist - Song'),
                           ('Artist - Song (Joe Remix) [Label]', 'Artist - Song (Joe Remix)'),
                           ('Artist feat. Some Body - Song', 'Artist - Song'),
                           ('Artist - Song ft. Some Body (Joe Remix)', 'Artist - Song (Joe Remix)'),
                           ('Artist - Song - Original Mix', 'Artist - Song'),
                           ('Artist - 6 Ft Under', 'Artist - 6 Ft Under'),
                           ('Artist - Song', 'Artist - Song')):
            self.assertEqual(shorter(line), less)


class NamesFromStrangers(unittest.TestCase):
    def test_only_the_last_part_and_only_what_windows_allows(self):
        for path, name in ((r'..\..\x.mp3', 'x.mp3'), ('C:evil.mp3', 'C-evil.mp3'), (r'C:\Windows\a.mp3', 'a.mp3'),
                           ('../../y.wav', 'y.wav'), (r'\\server\share\z.mp3', 'z.mp3'), ('CON.mp3', '_CON.mp3'),
                           ('nul.x.mp3', '_nul.x.mp3'), ('com1 .mp3', '_com1.mp3'), ('a<b>"c"|d?*.mp3', 'a-b--c--d--.mp3'),
                           ('a\0\n\u202eb.mp3', 'ab.mp3'), ('. . .mp3', 'track.mp3'), (' ..song. .mp3', 'song.mp3'),
                           ('Šokiai 夜.mp3', 'Šokiai 夜.mp3')):
            self.assertEqual(safe_name(path), name)

    def test_not_too_long(self):
        self.assertEqual(len(safe_name('x' * 999 + '.mp3')), 124)


class Versions(unittest.TestCase):
    TYPED = 'kolm ninth floor'

    def test_one_track_with_all_the_names_people_give_it(self):
        self.assertEqual(sorted_out(
            self.TYPED, r'Music\Kolm - Ninth Floor.mp3', r'@@abc\Techno\01 - Kolm - Ninth Floor.mp3', r'x\03. Kolm - Ninth Floor.wav',
            r'WEB\Kolm_-_Ninth_Floor_(Extended_Mix)-WEB.flac', r'x\01-kolm-ninth_floor-web-2024-grp.mp3', r'Kolm\Low Tide EP\A1. Ninth Floor.wav',
            r'Kolm - Low Tide EP (2024)\02 Ninth Floor.flac', r'x\A2 - Kolm - Ninth Floor.aiff', r'KOLM - NINTH FLOOR (Original Mix).mp3',
            r'Kolm - Ninth Floor [Harbour 012].flac', r'x\Kolm – Ninth Floor.mp3', r'Kolm - Ninth Floor (320 kbps).mp3'),
            [('Kolm - Ninth Floor', 380, 12)])

    def test_the_name_is_only_artist_and_title(self):
        """You look for a track, not for the file of somebody."""
        for name, wanted in {
                'Kolm - Ninth Floor (Original) [www.tracks.example]': 'Kolm - Ninth Floor',
                'Kolm - Ninth Floor [Harbour] [tracks.com]': 'Kolm - Ninth Floor',
                'Kolm - Ninth Floor (tracks.com)': 'Kolm - Ninth Floor',
                'Kolm - Ninth Floor Original Mix-www.tracks.example': 'Kolm - Ninth Floor',
                'Kolm -{RMP}- Ninth Floor': 'Kolm - Ninth Floor',
                'Kolm — Ninth Floor': 'Kolm - Ninth Floor',
                'Kolm - Low Tide - 04 - Ninth Floor (Radio Mix)': 'Kolm - Ninth Floor (Radio Mix)',
                'Kolm - Low Tide - 1-04 - Ninth Floor': 'Kolm - Ninth Floor',
                'Kolm - Low Tide - 04 Ninth Floor': 'Kolm - Ninth Floor',
                'Kolm - Low Tide - 1-04 Ninth Floor': 'Kolm - Ninth Floor',
                'Kolm - 04 Ninth Floor': 'Kolm - Ninth Floor',
                'Summer Hits (2024) [CD2] - 04 - Kolm - Ninth Floor': 'Kolm - Ninth Floor',
                '1-04 Kolm - Ninth Floor': 'Kolm - Ninth Floor',
                'Kolm - Ninth Floor [Oru Remix]': 'Kolm - Ninth Floor (Oru Remix)',
                'Kolm - Ninth Floor [Extended]': 'Kolm - Ninth Floor (Extended)',
                'Kolm - Ninth Floor [Radio Version] [Harbour]': 'Kolm - Ninth Floor (Radio Version)',
                'Kolm - Ninth Floor (Oru Remix)[Clean]': 'Kolm - Ninth Floor (Oru Remix) (Clean)',
                'Kolm - Live in Riga - 04 - Ninth Floor': 'Kolm - Live in Riga - 04 - Ninth Floor',        # or it would look like the studio version
                'Kolm - Low Tide - 9 Ninth Floor': 'Kolm - Low Tide - 9 Ninth Floor',                      # the 9 may be in the title
                'Kolm - Ninth Floor 128': 'Kolm - Ninth Floor 128',
                '[Kolm Ninth Floor]': '(Kolm Ninth Floor)'}.items():
            with self.subTest(name):
                self.assertEqual([n for n, *_ in sorted_out(self.TYPED, name + '.mp3')], [wanted])

    def test_a_word_of_the_search_stays_in_the_name(self):
        for typed, name, wanted in (('kolm harbour', 'Kolm - Ninth Floor [Harbour]', 'Kolm - Ninth Floor (Harbour)'), ('kolm 07 dust', 'Kolm - 07 Dust', 'Kolm - 07 Dust'),
                                    ('kolm low tide', 'Kolm - Low Tide - 04 - Ninth Floor', 'Kolm - Low Tide - 04 - Ninth Floor')):
            with self.subTest(typed):
                self.assertEqual([n for n, *_ in sorted_out(typed, name + '.mp3')], [wanted])

    def test_the_name_is_what_most_people_write(self):
        for files, wanted in (
                (['Kolm - Ninth Floor 128', 'Kolm - Ninth Floor'], 'Kolm - Ninth Floor'),
                (['B2 Kolm - Ninth Floor', 'Kolm - Ninth Floor'], 'Kolm - Ninth Floor'),
                (['Kolm - Ninth Floor (Dirty)', 'Kolm - Ninth Floor [Harbour]', 'Kolm - Ninth Floor [tracks.com]'], 'Kolm - Ninth Floor'),
                (['Kolm - Ninth Floor', "Kolm - Ninth Floor (Kolm's Version)"], "Kolm - Ninth Floor (Kolm's Version)"),       # it says more
                (['kolm - ninth floor', 'KOLM - NINTH FLOOR', 'Kolm - Ninth Floor'], 'Kolm - Ninth Floor'),
                (['Kolm Ninth Floor', 'kolm ninth floor', 'Kolm - Ninth Floor'], 'Kolm - Ninth Floor')):
            with self.subTest(files):
                self.assertEqual([n for n, *_ in sorted_out(self.TYPED, *[f + '.mp3' for f in files])], [wanted])

    def test_the_artist_comes_from_a_folder(self):
        for path, wanted in {r'Music\Kolm\Low Tide\04 Ninth Floor.mp3': 'Kolm - Ninth Floor',
                             r'Kolm - Low Tide (2024)\04 Ninth Floor.mp3': 'Kolm - Ninth Floor',
                             r'Kolm_-_Low_Tide\04 Ninth Floor.mp3': 'Kolm - Ninth Floor',
                             r'Kolm & Oru - Low Tide\04 Ninth Floor.mp3': 'Kolm & Oru - Ninth Floor',
                             r'best of kolm\04 Ninth Floor.mp3': 'Ninth Floor'}.items():        # that's not a name
            with self.subTest(path):
                self.assertEqual([n for n, *_ in sorted_out(self.TYPED, path)], [wanted])

    def test_length_tells_the_mixes_apart(self):
        self.assertEqual(sorted_out(self.TYPED, *[('Kolm - Ninth Floor (Extended Mix).mp3', s) for s in (400, 401, 402)],
                                    ('Kolm - Ninth Floor.wav', 402), *[('Kolm - Ninth Floor (Radio Mix).mp3', s) for s in (200, 199)]),
                         [('Kolm - Ninth Floor (Extended Mix)', 402, 4), ('Kolm - Ninth Floor (Radio Mix)', 200, 2)])

    def test_a_long_row_of_lengths_does_not_become_one_version(self):
        found = sorted_out(self.TYPED, *[('Kolm - Ninth Floor.mp3', 300 + s) for s in range(0, 20, 2)])
        self.assertGreater(len(found), 2)

    def test_words_like_remix_are_other_versions(self):
        found = sorted_out(self.TYPED, 'Kolm - Ninth Floor.mp3', 'Kolm - Ninth Floor (Oru Remix).mp3', 'Kolm - Ninth Floor (Oru Rmx).wav', '01 Kolm - Ninth Floor (Oru Remix).wav',
                           'Kolm - Ninth Floor (Live).mp3', 'Kolm - Ninth Floor (Marta Velo Remix).mp3', r'Live Sets\Kolm - Ninth Floor.mp3')
        self.assertEqual({name: n for name, _, n in found}, {
            'Kolm - Ninth Floor': 2, 'Kolm - Ninth Floor (Oru Remix)': 3, 'Kolm - Ninth Floor (Live)': 1, 'Kolm - Ninth Floor (Marta Velo Remix)': 1})

    def test_a_typed_remix_is_nothing_special(self):
        self.assertEqual(sorted_out('kolm ninth floor remix', 'Kolm - Ninth Floor (Oru Remix).mp3', 'Kolm - Ninth Floor Remix.mp3'),
                         [('Kolm - Ninth Floor (Oru Remix)', 380, 2)])

    def test_other_tracks_of_the_same_length_stay_apart(self):
        self.assertEqual([n for *_, n in sorted_out('kolm', 'Kolm - Ninth Floor.mp3', 'Kolm - Signal Hill.mp3', 'Kolm - Ninth Floor.wav')], [2, 1])

    def test_a_folder_may_have_the_artist_but_not_the_title(self):
        files = 'Kolm - Ninth Floor.mp3', r'Kolm - Ninth Floor\Kolm - Copper.mp3', r'Kolm - Ninth Floor\02 Copper.mp3', r'Kolm\01 Ninth Floor.mp3'
        for typed in (self.TYPED, 'ninth floor kolm', 'Kolm - Ninth Floor'):
            self.assertEqual(sorted_out(typed, *files), [('Kolm - Ninth Floor', 380, 2)], typed)
        self.assertEqual(sorted_out(self.TYPED, *files[1:]), [('Kolm - Ninth Floor', 380, 1)], 'when only the folder says who it is')

    def test_files_without_a_length(self):
        plain, long = ('Kolm - Ninth Floor.mp3', 210), ('Kolm - Ninth Floor (Extended Mix).mp3', 400)
        unknown = ('Kolm - Ninth Floor (Extended Mix).wav', 0)
        self.assertEqual(sorted_out(self.TYPED, plain, long, unknown),
                         [('Kolm - Ninth Floor (Extended Mix)', 400, 2), ('Kolm - Ninth Floor', 210, 1)])
        self.assertIn(('Kolm - Ninth Floor', 0, 2), sorted_out(self.TYPED, plain, ('Kolm - Ninth Floor.mp3', 400), *[('Kolm - Ninth Floor.wav', 0)] * 2),
                      'two lengths have this name')

    def test_accents_and_other_letters(self):
        self.assertEqual(sorted_out('mo dont', 'MØ - Don’t.mp3', "Mo - Don't.mp3")[0][2], 2)
        self.assertEqual(sorted_out('夜 東京', '夜 - 東京.mp3'), [('夜 - 東京', 380, 1)])

    def test_only_music(self):
        self.assertEqual(sorted_out('kolm', 'Kolm - Ninth Floor.jpg', 'Kolm - Ninth Floor.mp4', 'Kolm.nfo'), [])

    def test_strange_names(self):
        for name in ('.mp3', '-WEB.mp3', 'A1. .mp3', '____.mp3', '(kolm).mp3', '<img src=x> kolm.mp3', 'kolm' * 200 + '.mp3', r'\\\.mp3', 'A1.kolm'):
            sorted_out('kolm', name, (name, 0))

    def matched(self, before, now, busy=()):
        """Each letter is a file."""
        return matching(*([[file(c) for c in v] for v in x.split()] for x in (before, now)), busy)

    def test_a_version_stays_the_one_with_most_files_in_common(self):
        self.assertEqual(self.matched('abc de', 'x de abcy'), [None, 1, 0])
        self.assertEqual(self.matched('abc', 'a bc'), [None, 0], 'two of one')
        self.assertEqual(self.matched('a bc', 'abc'), [1], 'one of two')
        self.assertEqual(self.matched('a b', 'ab'), [0], 'the first one when it says nothing')
        self.assertEqual(self.matched('abcd ef', 'abce df'), [0, 1], 'nobody gets the same one twice')
        self.assertEqual(self.matched('', 'a'), [None])

    def test_a_version_that_somebody_uses_goes_first(self):
        self.assertEqual(self.matched('abc d', 'abcd', {1}), [1])
        self.assertEqual(self.matched('abc de', 'abcd e', {1}), [0, 1], 'but not when it only has some of its files')

    def test_the_same_path_of_somebody_else_is_another_file(self):
        self.assertEqual(matching([[file('x', 'anna')]], [[file('x', 'ben')]], ()), [None])

    def test_most_people_first(self):
        found = choosing.versions([file('Kolm - A.mp3', u, seconds=100) for u in 'aaaa'] + [file('Kolm - B.mp3', u, seconds=200) for u in 'bc'], 'kolm')
        self.assertEqual([v.name for v in found], ['Kolm - B', 'Kolm - A'])

    def test_many_files_do_not_take_long(self):
        files = [file(f'Kolm - Track {i % 700}.mp3', f'u{i}', seconds=200 + i % 90) for i in range(finder.MOST)]
        begun = time.perf_counter()
        choosing.versions(files, 'kolm')
        self.assertLess(time.perf_counter() - begun, 3)
