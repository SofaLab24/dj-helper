"""python -m unittest - which files of a track are good enough to stay, and which ones aren't needed next to them."""
import unittest

from check import realquality as q
from library.old import AIFF, MP3, WHOLE, kind, leftover, more, perhaps


def file(claims, verdict=q.OK, level=320, **about):
    return {**q.result('x', verdict), 'claims': claims, 'level': level, 'kbps': 320, 'rate': 44100, 'bits': 16 if 'lossless' in claims else 0, 'channels': 2, **about}


AIF, WAV, FLAC, SMALL = (file(c) for c in ('AIFF lossless', 'WAV lossless', 'FLAC lossless', 'MP3 320'))
FAKE, UNSURE, LOW = file('WAV lossless', q.FAKE, 128), file('FLAC lossless', q.CHECK), file('MP3 192', level=192)


class Old(unittest.TestCase):
    def test_what_can_stay(self):
        table = [(AIF, AIFF), (WAV, WHOLE), (FLAC, WHOLE), (SMALL, MP3), (FAKE, ''), (UNSURE, ''), (LOW, ''), (file('M4A 256'), ''),
                 (file('AIFF lossless', stops=9), ''), (file('', q.ERROR), ''), (file('MP3 320', q.FAKE, 128, said='good'), MP3), (file('AIFF lossless', said='fake'), '')]
        for r, as_ in table:
            with self.subTest(r['claims'], verdict=r['verdict']):
                self.assertEqual(kind(r), as_)

    def test_what_is_not_needed(self):
        """Next to an AIFF, next to a WAV or FLAC, and next to an MP3 320."""
        for name, r, needless in (('aiff', AIF, (1, 0, 0)), ('wav', WAV, (1, 0, 0)), ('mp3', SMALL, (1, 0, 1)), ('m4a', file('M4A 256'), (1, 0, 1)), ('fake', FAKE, (1, 1, 1)), ('low', LOW, (1, 1, 1)),
                                  ('lossless, but not sure', UNSURE, (1, 0, 0)), ('mp3, but not sure', file('MP3 320', q.CHECK), (1, 0, 1)), ('broken', file('', q.ERROR), (0, 0, 0)), ('stops', file('MP3 320', stops=9), (1, 1, 1))):
            with self.subTest(name):
                self.assertEqual(tuple(map(int, (leftover(r, stays) for stays in (AIFF, WHOLE, MP3)))), needless)

    def test_what_may_be_lossless(self):
        for name, path, r, may in (('good', 'a.wav', WAV, True), ('not sure', 'a.flac', UNSURE, True), ('fake', 'a.wav', FAKE, False), ('mp3', 'a.mp3', SMALL, False), ('not read', 'a.flac', None, True),
                                   ('mp3, not read', 'A.MP3', None, False), ('broken', 'a.flac', file('', q.ERROR), True), ('broken mp3', 'a.mp3', file('', q.ERROR), False)):
            with self.subTest(name):
                self.assertIs(perhaps(path, r), may)

    def test_what_the_aiff_has_less_of(self):
        for old, new, why in ((dict(rate=48000), {}, 'It has 48 kHz, and the AIFF only 44.1'), (dict(bits=24), {}, 'It has 24 bits, and the AIFF only 16'), ({}, dict(channels=1), 'It has more channels than the AIFF'),
                              ({}, dict(rate=48000, bits=24), ''), ({}, {}, ''), (dict(bits=0), {}, 'Nobody can tell if the AIFF has all of it'), ({}, dict(rate=0), 'Nobody can tell if the AIFF has all of it')):
            with self.subTest(old=old, new=new):
                self.assertEqual(more({**FLAC, **old}, {**AIF, **new}), why)
        self.assertEqual(more({**FAKE, 'rate': 96000}, AIF), 'It has 96 kHz, and the AIFF only 44.1')
        for name, old, new in (('mp3', SMALL, AIF), ('fake next to a WAV', {**FAKE, 'rate': 96000}, WAV), ('fake next to an MP3 320', FAKE, SMALL)):
            with self.subTest(name):
                self.assertEqual(more(old, new), '')


if __name__ == '__main__':
    unittest.main()
