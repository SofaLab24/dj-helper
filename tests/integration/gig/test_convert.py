"""python -m unittest - converting tracks for a copy: which ones, into what, and with which tags."""
import base64
import errno
import multiprocessing
import os
import shutil
import struct
import threading
import wave
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from unittest import mock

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
from tests.sounds import NOISE, SR, Case, Threads, content, facts, read, with_mono_bits, write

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


class Downloads(Case):
    """What comes from Soulseek, in a process of its own like in the app."""

    def setUp(self):
        super().setUp()
        self.patch(convert, 'ProcessPoolExecutor', ProcessPoolExecutor)

    def test_what_it_becomes(self):
        aiff = dict(claims='AIFF lossless', problems=players.problems('AIFF', 'aiff', 44100, 16))
        high = dict(claims='AIFF lossless', problems=players.problems('AIFF', 'aiff', 96000, 24))
        odd = dict(claims='AIFF lossless', problems=players.problems('WAV', 'aiff', 44100, 16))
        for r, whole, small in ((aiff, '', '.mp3'), (high, '.aiff', '.mp3'), (odd, '.aiff', '.mp3'), ({**aiff, 'claims': 'AIF lossless'}, '', '.mp3'), (dict(claims='MP3 320', problems=[]), '', ''),
                                *((dict(claims=f'{kind} lossless', problems=[]), '.aiff', '.mp3') for kind in ('FLAC', 'WAV', 'ALAC'))):
            self.assertEqual((convert.into(r, False), convert.into(r, True)), (whole, small), r['claims'])

    def test_a_flac_becomes_an_aiff_with_the_same_sound(self):
        source, new = self.encoded('a.flac', 'flac', title='Kolm', artist='Naktis'), self.path('new.aiff')
        self.assertEqual(convert.alone(source, new, False, multiprocessing.Event()), '')
        np.testing.assert_array_equal(read(source), read(new))
        self.assertEqual([str(AIFF(new).tags[t]) for t in ('TIT2', 'TPE1')], ['Kolm', 'Naktis'])
        self.assertEqual(sorted(os.listdir(self.music)), ['a.flac', 'new.aiff'])

    def test_a_wav_that_is_too_good_plays_everywhere(self):
        source, new = self.encoded('a.wav', 'pcm_s24le', sr=96000), self.path('new.aiff')
        self.assertTrue(players.refused(q.analyze(source), 'CDJ-2000'))
        self.assertEqual(convert.alone(source, new, False, multiprocessing.Event()), '')
        r = q.analyze(new)
        self.assertEqual((r['claims'], r['bits'], r['rate'], r['problems'], convert.into(r, False)), ('AIFF lossless', 24, 48000, [], ''))

    def test_as_mp3_it_is_a_good_320(self):
        source, new = self.path('a.flac'), self.path('new.mp3')
        write(source, 'flac', np.tile(NOISE, 3))        # long enough to judge it
        self.assertEqual(convert.alone(source, new, True, multiprocessing.Event()), '')
        r = q.analyze(new)
        self.assertEqual((r['claims'], q.good_enough(r)), ('MP3 320', True))

    def test_a_damaged_one_and_a_stop_leave_nothing(self):
        damaged, stop = self.path('damaged.flac'), multiprocessing.Event()
        with open(damaged, 'wb') as f:
            f.write(b'fLaC' + b'x' * 999)
        self.assertEqual(convert.alone(damaged, self.path('new.aiff'), False, stop), 'broken')
        stop.set()
        self.assertEqual(convert.alone(self.encoded('a.flac', 'flac'), self.path('new.aiff'), False, stop), 'stopped')
        self.assertEqual(sorted(os.listdir(self.music)), ['a.flac', 'damaged.flac'])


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

    def test_words_that_nobody_can_read_stay_behind(self):
        t = mutagen.File(self.encoded('a.flac', 'flac'))
        t.update(title='  ', artist='Kolm@@', album='Record')
        t.save()
        with open(self.path('a.flac'), 'r+b') as f:
            whole = f.read()
            f.seek(whole.index(b'Kolm@@'))
            f.write(b'Kolm\xff\xfe')
        self.make(self.path('a.flac'))
        t = MP3(self.folder('a.mp3')).tags
        self.assertEqual(([n for n in ('TIT2', 'TPE1') if n in t], str(t['TALB'])), ([], 'Record'))

    def test_only_the_first_cover(self):
        t = mutagen.File(self.encoded('a.flac', 'flac'))
        back = self.picture()
        back.data, back.type = PNG + b'back', 4
        t.add_picture(self.picture())
        t.add_picture(back)
        t.save()
        self.make(self.path('a.flac'))
        self.assertEqual([(p.data, p.type) for p in MP3(self.folder('a.mp3')).tags.getall('APIC')], [(PNG, 3)], '3 is the front')

    def test_the_year_where_older_players_look_for_it(self):
        self.words(self.encoded('a.flac', 'flac')).save()
        self.make(self.path('a.flac'))
        t = id3.ID3(self.folder('a.mp3'), translate=False)
        self.assertEqual((t.version, str(t.get('TYER')), 'TDRC' in t), ((2, 3, 0), '2019', False))


class One(Case):
    """convert.one() itself: what is left when it goes wrong, and that no sound is missing."""

    def setUp(self):
        super().setUp()
        self.patch(convert, '_stop', None)          # another test may have pressed Stop
        self.target = os.path.join(self.tmp, 'made.aiff')

    def test_nothing_stays_when_it_fails_in_the_middle(self):
        source = self.wav()

        def fails(_):
            self.assertTrue(os.path.exists(self.target + '.part'), 'the file was begun')
            raise ValueError('damaged')
        self.patch(convert, '_tags', fails)
        self.assertEqual((convert.one(source, self.target, False), os.path.exists(self.target + '.part')), ('broken', False))

    def test_nothing_stays_when_it_is_stopped(self):
        source, convert._stop = self.wav(), threading.Event()
        convert._stop.set()
        self.assertEqual((convert.one(source, self.target, False), os.path.exists(self.target + '.part')), ('stopped', False))

    def test_a_full_disk(self):
        source = self.wav()
        with mock.patch.object(convert, '_tags', side_effect=OSError(errno.ENOSPC, 'full')):
            self.assertEqual(convert.one(source, self.target, False), 'full')
        with mock.patch.object(convert, '_tags', side_effect=ValueError), mock.patch.object(shutil, 'disk_usage') as disk:
            for free, wanted in ((2 ** 20 - 1, 'full'), (2 ** 20, 'broken')):
                disk.return_value.free = free
                self.assertEqual(convert.one(source, self.target, False), wanted, free)

    def test_a_result_that_does_not_play_everywhere(self):
        source = self.wav()
        with mock.patch.object(convert.players, 'problems', return_value=['something']):
            self.assertEqual((convert.one(source, self.target, False), os.path.exists(self.target + '.part')), ('broken', False))

    def test_a_result_of_another_length(self):
        source, real = self.wav(), convert._sound
        for off, wanted in ((.05, ''), (.2, 'broken'), (-.2, 'broken')):
            with mock.patch.object(convert, '_sound', lambda *a: real(*a) + off):       # noqa: B023
                self.assertEqual(convert.one(source, self.target, False), wanted, off)

    def test_a_track_without_any_sound(self):
        with wave.open(self.path('a.wav'), 'wb') as f:
            f.setparams((2, 2, SR, 0, 'NONE', ''))
        self.assertEqual(convert.one(self.path('a.wav'), self.target, False), 'broken')

    def test_the_end_in_the_middle_of_a_block_is_not_lost(self):
        samples = 70001
        write(self.path('a.wav'), 'pcm_s16le', NOISE[:, :samples])
        self.assertEqual(convert.one(self.path('a.wav'), self.target, False), '')
        self.assertEqual(read(self.target + '.part').shape[1], samples)
        mp3 = os.path.join(self.tmp, 'made.mp3')
        self.assertEqual(convert.one(self.path('a.wav'), mp3, True), '')
        self.assertEqual(read(mp3 + '.part').shape[1], samples)


class Many(Case):
    def setUp(self):
        super().setUp()
        self.heard = []
        self.stop = threading.Event()
        self.into = os.path.join(self.tmp, 'new', 'folder')

    def many(self, sources):
        convert.many(sources, self.into, self.stop, lambda *said: self.heard.append(said))
        return sorted(self.heard)

    def made(self, name):
        return os.path.join(self.into, name)

    def test_into_a_folder_that_is_not_there_yet(self):
        a, b = self.wav('a.wav'), self.wav('b.wav')
        self.assertEqual(self.many({a: True, b: False}), [(a, self.made('a.mp3'), ''), (b, self.made('b.aiff'), '')])
        self.assertEqual(sorted(os.listdir(self.into)), ['a.mp3', 'b.aiff'])
        self.assertEqual([facts(self.made(n))[0] for n in ('a.mp3', 'b.aiff')], ['mp3float', 'pcm_s16be'])

    def test_a_broken_one_leaves_nothing(self):
        with open(self.path('a.wav'), 'wb') as f:
            f.write(b'nothing to hear')
        self.assertEqual(self.many({self.path('a.wav'): True}), [(self.path('a.wav'), self.made('a.mp3'), 'broken')])
        self.assertEqual(os.listdir(self.into), [])

    def test_stopped(self):
        """Both are finished when the first one is heard of, and the owner stops it right then."""
        both = threading.Barrier(2)

        def one(source, target, small):
            with open(target + '.part', 'w'):
                pass
            both.wait(10)
            return ''
        self.patch(convert, 'one', one)
        self.patch(q, 'WORKERS', 2)
        convert.many({'a.wav': True, 'b.wav': True}, self.into, self.stop, lambda *said: (self.heard.append(said), self.stop.set()))
        (_, new, why), = self.heard
        self.assertEqual((os.listdir(self.into), why), ([os.path.basename(new)], ''), 'no .part of the other one')

    def test_a_name_that_is_there_already(self):
        os.makedirs(self.into)
        with open(self.made('A.MP3'), 'w') as f:
            f.write('mine')
        self.many({self.wav('a.wav'): True})
        self.assertEqual(sorted(os.listdir(self.into)), ['A.MP3', 'a (2).mp3'])
        self.assertEqual(content(self.made('A.MP3')), b'mine')

    def test_one_that_is_not_wanted_anymore(self):
        """In processes like in the app. The other one doesn't notice."""
        self.patch(convert, 'ProcessPoolExecutor', ProcessPoolExecutor)
        self.patch(convert, 'LOOK', .01)
        a, b = self.wav('a.wav'), self.wav('b.wav')
        convert.many({a: False, b: False}, self.into, multiprocessing.Event(), lambda *said: self.heard.append(said), lambda path: path == a)
        self.assertEqual((sorted(self.heard), os.listdir(self.into)), ([(a, self.made('a.aiff'), 'stopped'), (b, self.made('b.aiff'), '')], ['b.aiff']))

    def test_one_that_was_stopped_before_it_begins(self):
        """It's over long before anybody looks the second time."""
        self.patch(convert, 'LOOK', 1000)
        a = self.wav('a.wav')
        convert.many({a: False}, self.into, self.stop, lambda *said: self.heard.append(said), lambda path: True)
        self.assertEqual((self.heard, os.listdir(self.into)), ([(a, self.made('a.aiff'), 'stopped')], []))


class Several(Case):
    def test_nothing_is_begun_after_the_disk_was_full(self):
        """There is one worker, and it has the second one already when the first one is heard of."""
        begun, heard, cancelled = [], [], threading.Event()

        class Pool(Threads):
            def shutdown(self, wait=True, *, cancel_futures=False):
                super().shutdown(wait=False, cancel_futures=cancel_futures)
                cancelled.set()
                super().shutdown(wait=wait)

        def one(name):
            begun.append(name)
            if name != 'a':
                cancelled.wait(10)
            return 'full' if name == 'a' else ''
        self.patch(convert, 'ProcessPoolExecutor', Pool)
        self.patch(convert, 'one', one)
        self.patch(q, 'WORKERS', 1)
        convert.several({n: (n,) for n in 'abcd'}, threading.Event(), lambda *said: heard.append(said))
        self.assertEqual(heard, [('a', 'full')])
        self.assertLessEqual(set(begun), {'a', 'b'})

    def crashing(self, *bad, stop_at=None):
        """-> what is heard, when these tracks crash the process that reads them"""
        heard, stop = [], threading.Event()

        def one(name):
            if name == stop_at:
                stop.set()
            if name in bad:
                raise BrokenProcessPool
            return ''
        self.patch(convert, 'one', one)
        self.patch(q, 'WORKERS', 1)
        convert.several({n: (n,) for n in 'abc'}, stop, lambda *said: heard.append(said))
        return heard

    def test_a_crash_only_costs_the_track_that_crashed_it(self):
        self.assertEqual(self.crashing('b'), [('a', ''), ('b', 'broken'), ('c', '')])

    def test_stopped_after_a_crash(self):
        self.assertEqual(self.crashing('a', stop_at='a'), [], 'the others are not tried one by one')

    def test_without_any(self):
        self.patch(convert, 'ProcessPoolExecutor', mock.Mock(side_effect=AssertionError('nothing to do')))
        convert.several({}, threading.Event(), None)


class SizeAndNames(Case):
    def about(self, rate, bits, channels, seconds=100):
        return dict(seconds=seconds, rate=rate, bits=bits, channels=channels)

    def test_how_large_it_gets(self):
        for name, r, small, wanted in (('MP3', self.about(44100, 16, 2), True, 4_000_000),
                                       ('16 bit', self.about(44100, 16, 2), False, 17_640_000),
                                       ('24 bit, 96 kHz becomes 48', self.about(96000, 24, 2), False, 28_800_000),
                                       ('mono', self.about(44100, 16, 1), False, 8_820_000),
                                       ('6 channels become 2', self.about(48000, 16, 6), False, 19_200_000)):
            self.assertEqual(convert.will_take(r, small), wanted, name)

    def test_as_large_as_a_real_one(self):
        self.patch(convert, '_stop', None)
        write(self.path('a.flac'), 'flac', np.tile(NOISE, 10), flac='s32', sr=96000)
        r = q.analyze(self.path('a.flac'))
        for small, ending in ((True, '.mp3'), (False, '.aiff')):
            target = os.path.join(self.tmp, 'made' + ending)
            self.assertEqual(convert.one(self.path('a.flac'), target, small), '')
            real = os.path.getsize(target + '.part')
            self.assertAlmostEqual(convert.will_take(r, small), real, delta=real * .05)

    def test_the_disk_needs_a_little_more(self):
        need, into = 1_020_000 + 20 * 1024 * 1024, os.path.join(self.tmp, 'new', 'folder')      # 2% more, and 20 MB stay free
        with mock.patch.object(shutil, 'disk_usage') as disk:
            disk.return_value.free = need
            convert.check_space(1_000_000, into)
            self.assertTrue(os.path.isdir(into))
            disk.return_value.free = need - 1
            with self.assertRaises(convert.NoSpace) as no:
                convert.check_space(1_000_000, into)
        self.assertEqual((no.exception.need, no.exception.free), (need, need - 1))

    def test_the_nearest_rate_that_every_player_takes(self):
        for rate, wanted in ((22050, 44100), (32000, 48000), (44100, 44100), (48000, 48000), (88200, 44100), (96000, 48000), (192000, 48000)):
            self.assertEqual(convert.rate_for(rate), wanted, rate)

    def test_long_names_fit_into_a_long_folder(self):
        """Windows takes paths of up to 259 letters."""
        for length in (60, 150, 199, 220):
            folder, taken = 'C:\\' + 'f' * (length - 3), set()
            for _ in range(2):                      # the second one gets a number too
                new = convert.new_name('n' * 240 + '.flac', folder, '.aiff', taken)
                self.assertLess(len(f'{folder}\\{new}.part'), 260, length)
            self.assertTrue(new.endswith(' (2).aiff'), new)

    def test_short_names_stay(self):
        taken = {'b.mp3.part'}
        self.assertEqual([convert.new_name(rf'D:\{n}.flac', r'C:\Music', '.mp3', taken) for n in ('Song', 'SONG', 'b', ' ')],
                         ['Song.mp3', 'SONG (2).mp3', 'b (2).mp3', 'Track.mp3'])
        self.assertIn('song.mp3', taken)
