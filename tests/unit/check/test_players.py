"""python -m unittest - which files play on which CDJ or XDJ."""
import os
import re
import unittest

from check import facts
from check.players import PLAYERS, problems, refused

NAMES = list(PLAYERS)
UP_TO_96 = {'CDJ-3000X', 'CDJ-3000', 'CDJ-2000NXS2', 'OPUS-QUAD', 'XDJ-AZ'}
APPLE_LOSSLESS = UP_TO_96 | {'CDJ-1500X', 'OMNIS-DUO', 'XDJ-1000MK2'}
FLAC = APPLE_LOSSLESS | {'XDJ-RX3', 'XDJ-XZ'}
ALL = set(NAMES)


def says(found):
    return {p['text']: (p['sure'], {NAMES[i] for i in p['players']}) for p in found}


class Formats(unittest.TestCase):
    def check(self, facts, **expected):
        """expected: won't / might = {text: players}"""
        want = {t: (True, p) for t, p in expected.get('wont', {}).items()}
        want.update({t: (False, p) for t, p in expected.get('might', {}).items()})
        self.assertEqual(says(problems(*facts)), want, facts)

    def test_there_are_22_players(self):
        self.assertEqual(len(PLAYERS), 22)

    def test_plays_everywhere(self):
        for facts in (('MP3', 'mp3', 44100), ('MP3', 'mp3', 48000), ('AAC', 'm4a', 44100), ('AAC', 'aac', 48000), ('AAC', 'mp4', 44100),
                      ('WAV', 'wav', 44100, 16), ('WAV', 'wav', 48000, 24), ('AIFF', 'aif', 44100, 24), ('AIFF', 'aiff', 48000, 16), ('WAV', 'wav', 44100)):
            self.check(facts)

    def test_flac_and_apple_lossless(self):
        self.check(('FLAC', 'flac', 44100, 16), wont={"FLAC doesn't play on {}": ALL - FLAC})
        self.check(('FLAC', 'flac', 48000, 24), wont={"FLAC doesn't play on {}": ALL - FLAC})
        self.check(('Apple Lossless', 'm4a', 44100, 24), wont={"Apple Lossless doesn't play on {}": ALL - APPLE_LOSSLESS})

    def test_types_no_player_lists(self):
        for kind, ending in (('OGG', 'ogg'), ('Opus', 'opus'), ('WMA', 'wma'), ('This file type', 'wav')):
            self.check((kind, ending, 48000), wont={kind + " doesn't play on {}": ALL})

    def test_sample_rate(self):
        self.check(('WAV', 'wav', 96000, 24), wont={'96 kHz is too high for {}': ALL - UP_TO_96})
        self.check(('AIFF', 'aiff', 88200, 24), wont={'88.2 kHz is too high for {}': ALL - UP_TO_96})
        self.check(('WAV', 'wav', 192000, 24), wont={'192 kHz is too high for {}': ALL})
        self.check(('WAV', 'wav', 32000, 16), wont={'32 kHz is too low for {}': ALL})
        self.check(('WAV', 'wav', 64000, 16), wont={'64 kHz is too high for {}': ALL - UP_TO_96, "64 kHz doesn't play on {}": UP_TO_96})
        self.check(('AAC', 'm4a', 96000), wont={'96 kHz is too high for {}': ALL})
        self.check(('MP3', 'mp3', 48001), wont={'48.001 kHz is too high for {}': ALL})

    def test_mp3_and_aac_with_a_low_sample_rate(self):
        some = {'CDJ-3000X', 'CDJ-3000', 'CDJ-1500X', 'OPUS-QUAD', 'OMNIS-DUO', 'XDJ-AZ'}
        for kind, ending in (('MP3', 'mp3'), ('AAC', 'm4a')):
            self.check((kind, ending, 32000), wont={'32 kHz is too low for {}': some})
            self.check((kind, ending, 22050), might={'22.05 kHz might not play on {}': ALL})

    def test_odd_sample_rates_around_32_khz(self):
        for kind, ending in (('MP3', 'mp3'), ('AAC', 'm4a')):
            self.check((kind, ending, 31999), might={'31.999 kHz might not play on {}': ALL})
            self.check((kind, ending, 32001), wont={"32.001 kHz doesn't play on {}": ALL})

    def test_bit_depth(self):
        for bits in (8, 32, 64):
            self.check(('WAV', 'wav', 44100, bits), wont={f"{bits}-bit WAV doesn't play on {{}}": ALL})
        self.check(('AIFF', 'aif', 44100, 32), wont={"32-bit AIFF doesn't play on {}": ALL})
        self.check(('FLAC', 'flac', 44100, 0), wont={"FLAC doesn't play on {}": ALL - FLAC})     # not known

    def test_wrong_ending(self):
        self.check(('MP3', 'wav', 44100), might={'MP3 called .wav might not play on {}': ALL})
        self.check(('WAV', 'aiff', 44100, 16), might={'WAV called .aiff might not play on {}': ALL})

    def test_extensible_header(self):
        self.check(('WAV', 'wav', 44100, 24, True), might={'Some players refuse the way this WAV was saved': ALL})

    def test_only_the_first_problem_of_each_player(self):
        self.check(('WAV', 'wav', 96000, 32, True), wont={"32-bit WAV doesn't play on {}": ALL})
        self.check(('FLAC', 'flac', 96000, 24), wont={"FLAC doesn't play on {}": ALL - FLAC, '96 kHz is too high for {}': FLAC - UP_TO_96})
        self.check(('WAV', 'wav', 96000, 24, True), wont={'96 kHz is too high for {}': ALL - UP_TO_96},
                   might={'Some players refuse the way this WAV was saved': UP_TO_96})


class Refused(unittest.TestCase):
    def test_refused(self):
        def problem(sure, *players):
            return dict(sure=sure, players=[NAMES.index(p) for p in players])
        wont, might = problem(True, 'CDJ-3000', 'XDJ-RR'), problem(False, 'CDJ-3000', 'XDJ-RR')
        for what, found, player, for_sure, perhaps in (
                ('no problem', [], 'CDJ-3000', False, False),
                ('no problem, any player', [], '', False, False),
                ("won't play on it", [wont], 'CDJ-3000', True, True),
                ("won't play on another one", [wont], 'CDJ-350', False, False),
                ("won't play on some player", [wont], '', True, True),
                ('might not play on it', [might], 'CDJ-3000', False, True),
                ('might not play on another one', [might], 'CDJ-350', False, False),
                ('might not play on some player', [might], '', False, True),
                ("might not play on it, and won't on another one", [might, problem(True, 'CDJ-350')], 'CDJ-3000', False, True),
                ('the second problem is the one', [problem(True, 'CDJ-350'), wont], 'CDJ-3000', True, True)):
            r = dict(problems=found)
            self.assertEqual((refused(r, player), refused(r, player, False)), (for_sure, perhaps), what)


class Guide(unittest.TestCase):
    def test_the_table_in_the_guide_is_right(self):
        page = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), 'docs', 'wont-play.md')
        with open(page, encoding='utf-8') as f:
            table = re.findall(r'^\| (\S+) \| (yes|no) \| (yes|no) \| (\d+) kHz \|$', f.read(), re.M)
        self.assertEqual(table, [(player, *('yes' if kind in types else 'no' for kind in ('FLAC', 'Apple Lossless')), str(khz))
                                 for player, (khz, types) in PLAYERS.items()])
