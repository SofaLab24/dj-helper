"""python -m unittest - which line you get to search for a track."""
import unittest

from check.names import search_name


class SearchName(unittest.TestCase):
    def lines(self, *cases):
        for *track, line in cases:
            self.assertEqual(search_name(*track), line, track)

    def files(self, *cases):
        self.lines(*((f'C:/Music/{name}.mp3', line) for name, line in cases))

    def test_broken_on_purpose(self):
        self.fail("on purpose, to see that the slow ones do not start")

    def test_tags_come_first(self):
        self.lines(('C:/01-x.mp3', 'Daft Punk', 'One More Time', 'Daft Punk - One More Time'),
                   ('C:/01-x.mp3', ' Daft  Punk ', 'One More Time (Official Video)', 'Daft Punk - One More Time'),
                   ('C:/01-x.mp3', 'Daft Punk', '03. One More Time', 'Daft Punk - One More Time'),
                   ('C:/01-x.mp3', 'Jay-Z', '99 Problems', 'Jay-Z - 99 Problems'),
                   ('C:/01-x.mp3', '!!!', 'Heart of Hearts', '!!! - Heart of Hearts'))

    def test_artist_is_not_repeated(self):
        self.lines(('x.mp3', 'Daft Punk', 'daft punk - Da Funk', 'daft punk - Da Funk'),
                   ('x.mp3', 'Low', 'Lowrider', 'Low - Lowrider'))

    def test_placeholder_is_not_an_artist(self):
        for artist in ('', ' ', 'Various', 'VARIOUS ARTISTS', 'VA', 'V.A.', 'Unknown', 'Unknown Artist', 'Artista'):
            self.lines(('C:/Orbital - Chime.mp3', artist, 'Leftfield - Phat Planet', 'Leftfield - Phat Planet'),
                       ('C:/Orbital - Chime.mp3', artist, '02 - Leftfield - Phat Planet', 'Leftfield - Phat Planet'),
                       ('C:/Orbital - Chime.mp3', artist, 'Chime', 'Orbital - Chime'))

    def test_without_a_title_it_is_the_file_name(self):
        self.lines(('C:/Orbital - Chime.mp3', 'Somebody', '', 'Orbital - Chime'),
                   ('C:/Orbital - Chime.mp3', 'Orbital - Chime'))

    def test_track_numbers(self):
        self.files(('03 - Orbital - Chime', 'Orbital - Chime'), ('051. Orbital - Chime', 'Orbital - Chime'),
                   ('1-01. Orbital - Chime', 'Orbital - Chime'), ('01 Chime', 'Chime'), ('112 - Orbital - Chime', 'Orbital - Chime'),
                   ('04-orbital--chime', 'orbital - chime'), ('02_orbital_-_chime', 'orbital - chime'),
                   ('A1 - Orbital - Chime', 'Orbital - Chime'))

    def test_numbers_that_belong_to_the_name(self):
        for name in ('21 Savage - Bank Account', '808 State - Pacific', '2 Unlimited - No Limit', '7.5 - Orbital',
                     'A - Chime', 'Blink-182', 'REC-2026-08-21'):
            self.files((name, name))

    def test_ids_and_copy_numbers(self):
        self.files(('Orbital - Chime [pK2sYpglU_M]', 'Orbital - Chime'), ('Orbital - Chime [1487168740]-2', 'Orbital - Chime'),
                   ('Orbital - Chime (1) [1487168740]', 'Orbital - Chime'), ('Orbital - Chime-5', 'Orbital - Chime'),
                   ('Orbital - Chime [Bonus_Track]', 'Orbital - Chime [Bonus Track]'), ('Orbital - Chime [vocals]',) * 2)

    def test_key_and_tempo(self):
        self.files(('Orbital - Chime (Extended) - 5A - 130', 'Orbital - Chime (Extended)'))

    def test_brackets_that_say_nothing(self):
        for junk in ('Official Music Video', 'official video', 'Official Audio', 'Audio', 'VIDEO', 'Lyrics', 'Official Lyric Video',
                     'Visualizer', 'HD', 'HQ', 'FREE DL', 'Free Download', 'Free Dwnl', ' 128kbps ', 'Original Mix'):
            self.files((f'Orbital - Chime ({junk})', 'Orbital - Chime'), (f'Orbital - Chime [{junk}] (Edit)', 'Orbital - Chime (Edit)'))

    def test_other_brackets_stay(self):
        for name in ('Remix', 'Radio Edit', 'Extended Mix', 'VIP', 'feat. Kirk Hammett', 'Video Edit', 'Audio Bullys Remix'):
            self.files((f'Orbital - Chime ({name})',) * 2)

    def test_signs_instead_of_spaces(self):
        self.files(('Orbital+-+Chime', 'Orbital - Chime'), ('Above + Beyond - Sirens',) * 2,
                   ('Orbital_-_Chime_(Remix)', 'Orbital - Chime (Remix)'), ('Orbital  -  Chime -', 'Orbital - Chime'),
                   ('Orbital - Where＊', 'Orbital - Where*'))

    def test_never_empty_and_always_one_line(self):
        self.files(('01', '01'), ('[1487168740]', '[1487168740]'), ('(Official Video)', '(Official Video)'), ('-', '-'))
        self.lines(('x.mp3', 'Orbital', 'Chime\r\nlive\0', 'Orbital - Chime live'),
                   ('x.mp3', 'Orbital', '(Audio)', 'Orbital - (Audio)'))
