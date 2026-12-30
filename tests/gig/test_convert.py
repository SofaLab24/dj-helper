"""python -m unittest - converting tracks for a copy: which ones, into what, and with which tags."""
import base64
import os
import struct

import av
import mutagen
import numpy as np
from mutagen import id3
from mutagen.aiff import AIFF
from mutagen.flac import Picture
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4Cover, MP4FreeForm

from check import players
from check import realquality as q
from check.players import PLAYERS
from gig import convert, copies
from tests.sounds import NOISE, SR, Case, facts, read, with_mono_bits

PNG = b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\0\1\0\0\0\1\x08\2\0\0\0' + b'x' * 300


class Small(Case):
    def test_only_lossless_tracks_and_types_that_no_player_plays(self):
        self.encoded('a.flac', 'flac')
        self.encoded('b.m4a', 'alac')
        self.encoded('c.ogg', 'vorbis')
        self.encoded('d.opus', 'libopus', sr=48000)
        self.encoded('e.wma', 'wmav2', kbps=192)
        self.encoded('f.mp3', 'libmp3lame', kbps=192)
        self.encoded('g.m4a', 'aac', kbps=256)
        self.wav('h.wav')
        run = self.make(*(self.path(n) for n in sorted(os.listdir(self.music))))
        self.assertEqual((run.state, run.why, len(run.ready)), ('done', {}, 6))
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3', 'c.mp3', 'd.mp3', 'e.mp3', 'h.mp3'])
        self.assertEqual([os.path.split(p)[1] for p in self.listed()], ['a.mp3', 'b.mp3', 'c.mp3', 'd.mp3', 'e.mp3', 'f.mp3', 'g.m4a', 'h.mp3'])
        self.assertEqual(self.listed()[5], r'Music\f.mp3')

    def test_320_with_the_same_length_and_channels(self):
        for source, rate, channels in ((self.wav('mono.wav'), 44100, 1), (self.encoded('a.flac', 'flac', sr=48000), 48000, 2),
                                       (self.encoded('high.flac', 'flac', flac='s32', sr=96000), 48000, 2), (self.wav('low.wav', rate=22050), 44100, 1),
                                       (self.encoded('88.flac', 'flac', sr=88200), 44100, 2)):
            self.make(source)
            made = self.folder(os.path.splitext(os.path.basename(source))[0] + '.mp3')
            codec, r, c, seconds = facts(made)
            self.assertEqual((codec[:3], r, c), ('mp3', rate, channels), source)
            self.assertAlmostEqual(seconds, facts(source)[3], delta=.1)
            with av.open(made) as f:
                self.assertAlmostEqual(f.streams.audio[0].codec_context.bit_rate, 320000, delta=1000)


class ForAPlayer(Case):
    OF = 'Friday (CDJ-2000)'

    def for_player(self, *paths, player='CDJ-2000'):
        return self.make(*paths, kind=player, player=player)

    def test_only_what_does_not_play_there(self):
        run = self.for_player(self.encoded('a.flac', 'flac'), self.wav('b.wav'), self.encoded('c.wav', 'pcm_s32le'), self.encoded('d.mp3', 'libmp3lame'))
        self.assertEqual((run.state, run.why), ('done', {}))
        self.assertEqual(self.there(self.OF), ['Friday (CDJ-2000).m3u8', 'a.aiff', 'c.aiff'])
        self.assertEqual(self.listed(self.OF), [rf'Downloads\DJ Helper\{self.OF}\a.aiff', r'Music\b.wav', rf'Downloads\DJ Helper\{self.OF}\c.aiff', r'Music\d.mp3'])

    def test_24_bit_stays_and_only_above_48_khz_is_brought_down(self):
        for name, more, codec, rate in (('16.flac', {}, 'pcm_s16be', 44100), ('24.flac', dict(flac='s32'), 'pcm_s24be', 44100),
                                        ('48.flac', dict(flac='s32', sr=48000), 'pcm_s24be', 48000), ('88.flac', dict(sr=88200), 'pcm_s16be', 44100),
                                        ('96.flac', dict(flac='s32', sr=96000), 'pcm_s24be', 48000), ('176.flac', dict(sr=176400), 'pcm_s16be', 44100)):
            source = self.encoded(name, 'flac', **more)
            self.assertEqual(self.for_player(source).why, {}, name)
            made = facts(self.folder(name.replace('flac', 'aiff'), of=self.OF))
            self.assertEqual(made[:2], (codec, rate), name)
            self.assertAlmostEqual(made[3], facts(source)[3], delta=.1)

    def test_nothing_is_lost(self):
        """Every sample of a 24-bit track is the same."""
        source = self.encoded('a.flac', 'flac', flac='s32')
        self.for_player(source)

        def sound(path):
            with av.open(path) as c:
                return np.concatenate([f.to_ndarray().reshape(-1) for f in c.decode(audio=0)]) >> 8
        self.assertTrue(np.array_equal(sound(source), sound(self.folder('a.aiff', of=self.OF))))

    def test_the_result_plays_on_every_player(self):
        sources = [self.encoded('a.flac', 'flac', flac='s32', sr=192000), self.encoded('b.wav', 'pcm_f32le', sr=96000), self.encoded('c.ogg', 'vorbis')]
        for player in PLAYERS:
            os.makedirs(self.home, exist_ok=True)
            run = self.for_player(*sources, player=player)
            self.assertEqual((run.state, run.why), ('done', {}), player)
            for path in self.listed(f'Friday ({player})'):
                self.assertFalse(players.refused(q.analyze(os.path.join(self.tmp, path)), player, False), (player, path))
            self.copies.delete(f'Friday ({player})')

    def test_a_few_mono_frames_in_a_stereo_mp3(self):
        source = self.path('a.mp3')
        whole = with_mono_bits(source, np.tile(NOISE, 5))
        for small, codec in ((True, 'mp3float'), (False, 'pcm_s16be')):
            target = os.path.join(self.tmp, 'made' + ('.mp3' if small else '.aiff'))
            self.assertEqual(convert.one(source, target, small), '')
            made = facts(target + '.part')
            self.assertEqual(made[:3], (codec, SR, 2))
            self.assertAlmostEqual(made[3], facts(whole)[3], delta=.2)
            sound = read(target + '.part')
            for at in (1, 8):                       # in both halves
                self.assertGreater(np.abs(sound[:, at * SR:(at + 1) * SR]).mean(), .03, 'not silent')

    def test_every_player_when_none_is_chosen(self):
        self.make(self.encoded('a.flac', 'flac'), kind=copies.ANY)
        self.assertEqual(self.there('Friday (every CDJ and XDJ)'), ['Friday (every CDJ and XDJ).m3u8', 'a.aiff'])


class Tags(Case):
    """The words and the cover, from each type to MP3 and to AIFF."""

    def check(self, source, *more, kinds=(copies.SMALL, 'CDJ-2000'), genre='House;Techno'):
        for kind, type_, ending in ((copies.SMALL, MP3, 'mp3'), ('CDJ-2000', AIFF, 'aiff')):
            if kind in kinds:
                self.assertEqual(self.make(source, kind=kind, player='CDJ-2000').why, {})
                t = type_(self.folder(f'a.{ending}', of=f'Friday ({kind})')).tags
                self.assertEqual(t.version, (2, 3, 0), 'older CDJs')
                self.assertEqual([str(t[n]) for n in ('TIT2', 'TPE1', 'TALB', 'TCON', *more)],
                                 ['Žąsis', 'Kolm', 'Record', genre, *(self.WORDS[n] for n in more)], source)
                self.assertEqual([(p.data, p.mime) for p in t.getall('APIC')], [(PNG, 'image/png')], source)

    WORDS = dict(TPE2='Many', TDRC='2019', TRCK='3/9', TPUB='Label', TKEY='8A', TBPM='124')

    def picture(self):
        p = Picture()
        p.data, p.mime, p.type = PNG, 'image/png', 3
        return p

    def words(self, path):
        t = mutagen.File(path)
        t.update(title='Žąsis', artist='Kolm', album='Record', genre=['House', 'Techno'], albumartist='Many', date='2019-05-01',
                 tracknumber='3/9', label='Label', initialkey='8A', bpm='124', comment='Nice')
        return t

    def test_flac(self):
        t = self.words(self.encoded('a.flac', 'flac'))
        t.add_picture(self.picture())
        t.save()
        self.check(self.path('a.flac'), *self.WORDS)
        self.assertEqual(str(MP3(self.folder('a.mp3')).tags.getall('COMM')[0]), 'Nice')

    def test_ogg_and_opus(self):
        for name, codec, sr in (('a.ogg', 'vorbis', SR), ('a.opus', 'libopus', 48000)):
            t = self.words(self.encoded(name, codec, sr=sr))
            t['metadata_block_picture'] = [base64.b64encode(self.picture().write()).decode()]
            t.save()
            self.check(self.path(name), *self.WORDS)
            self.copies.delete('Friday (MP3 320)')
            self.copies.delete('Friday (CDJ-2000)')

    def test_m4a(self):
        t = mutagen.File(self.encoded('a.m4a', 'alac'))
        t.update({'\xa9nam': 'Žąsis', '\xa9ART': 'Kolm', '\xa9alb': 'Record', '\xa9gen': ['House', 'Techno'], 'aART': 'Many', '\xa9day': '2019', 'trkn': [(3, 9)],
                  'tmpo': [124], 'covr': [MP4Cover(PNG, MP4Cover.FORMAT_PNG)], '----:com.apple.iTunes:LABEL': [MP4FreeForm(b'Label')],
                  '----:com.apple.iTunes:initialkey': [MP4FreeForm(b'8A')]})
        t.save()
        self.check(self.path('a.m4a'), *self.WORDS)

    def test_wma(self):
        t = mutagen.File(self.encoded('a.wma', 'wmav2', kbps=192))
        t.update({'Title': 'Žąsis', 'Author': 'Kolm', 'WM/AlbumTitle': 'Record', 'WM/Genre': 'House'})
        t['WM/Picture'] = [mutagen.asf.ASFByteArrayAttribute(struct.pack('<bi', 3, len(PNG)) + 'image/png\0\0'.encode('utf-16-le') + PNG)]
        t.save()
        self.check(self.path('a.wma'), genre='House')

    def test_wav_and_aiff_keep_all_id3(self):
        for name, codec in (('a.wav', 'pcm_s16le'), ('a.aiff', 'pcm_s16be')):
            t = mutagen.File(self.encoded(name, codec))
            t.add_tags()
            for f in (id3.TIT2(3, 'Žąsis'), id3.TPE1(3, 'Kolm'), id3.TALB(3, 'Record'), id3.TCON(3, ['House', 'Techno']), id3.TXXX(3, 'MOOD', 'Dark'),
                      id3.POPM('me', 200), id3.TLEN(3, '99'), id3.APIC(3, 'image/png', 3, '', PNG)):
                t.tags.add(f)
            t.save()
            self.check(self.path(name), kinds=(copies.SMALL,), genre='House/Techno')
            t = MP3(self.folder('a.mp3')).tags
            self.assertEqual((str(t['TXXX:MOOD']), t['POPM:me'].rating, 'TLEN' in t), ('Dark', 200, False))
            self.copies.delete('Friday (MP3 320)')

    def test_wav_with_the_old_kind_of_tags(self):
        self.make(self.encoded('a.wav', 'pcm_s16le', title='Žąsis', artist='Kolm'))
        self.assertEqual(str(MP3(self.folder('a.mp3')).tags['TIT2']), 'Žąsis')

    def test_no_title_stays_no_title(self):
        self.make(self.encoded('a.flac', 'flac', artist='Kolm'))
        t = MP3(self.folder('a.mp3')).tags
        self.assertEqual((str(t['TPE1']), 'TIT2' in t), ('Kolm', False))
