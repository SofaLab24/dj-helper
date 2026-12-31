"""python -m unittest - which files play on which CDJ or XDJ."""
import os
import re
import struct
import tempfile
import unittest

import av
import numpy as np

from check import facts
from check import realquality as q
from check.players import PLAYERS, problems, refused
from tests.sounds import write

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


class RealFiles(unittest.TestCase):
    """The facts are read from the file itself."""
    kind = 'slow'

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


class Guide(unittest.TestCase):
    def test_the_table_in_the_guide_is_right(self):
        page = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'docs', 'wont-play.md')
        with open(page, encoding='utf-8') as f:
            table = re.findall(r'^\| (\S+) \| (yes|no) \| (yes|no) \| (\d+) kHz \|$', f.read(), re.M)
        self.assertEqual(table, [(player, *('yes' if kind in types else 'no' for kind in ('FLAC', 'Apple Lossless')), str(khz))
                                 for player, (khz, types) in PLAYERS.items()])
