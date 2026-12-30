"""python -m unittest - copies of a playlist for one export: what is converted, what stays, and what may be deleted."""
import base64
import contextlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from unittest import mock

import _winapi
import av
import mutagen
import numpy as np
from mutagen import id3
from mutagen.aiff import AIFF
from mutagen.flac import Picture
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4Cover, MP4FreeForm

import api
import convert
import copies
import files
import players
import realquality as q
import rekordbox
import settings
from api import Api
from players import PLAYERS
from tests import library
from tests.test_realquality import SR, write

PNG = b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\0\1\0\0\0\1\x08\2\0\0\0' + b'x' * 300
NOISE = (np.random.default_rng(1).standard_normal((2, SR * 2)) * .08).astype('f4')


class Threads(ThreadPoolExecutor):
    """In place of processes, which take a second to start."""

    def __init__(self, workers, initializer, initargs):
        convert._stop = initargs[0]
        super().__init__(workers)


def content(path):
    with open(path, 'rb') as f:
        return f.read()


def facts(path):
    """-> codec, rate, channels, seconds"""
    with av.open(path) as c:
        s = c.streams.audio[0]
        return s.codec_context.name, s.codec_context.sample_rate, s.codec_context.channels, sum(f.samples for f in c.decode(s)) / s.codec_context.sample_rate


def into(r, kind, player=''):
    """-> the ending of the converted file, or '' when it goes along as it is"""
    lossless, odd = r['claims'].endswith(' lossless'), r['claims'].split(' ')[0] in ('OGG', 'OPUS', 'WMA')
    if r['verdict'] in (q.MISSING, q.ERROR) or not (lossless or odd if kind == copies.SMALL else players.refused(r, player, False)):
        return ''
    return '.mp3' if kind == copies.SMALL else '.aiff'


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.music, self.home, self.memory = (os.path.join(self.tmp, *n) for n in (('Music',), ('Downloads', 'DJ Helper'), ('app', 'copies.json')))
        os.makedirs(self.music)
        self.copies = copies.Copies(self.memory, self.home)
        self.patch(convert, 'ProcessPoolExecutor', Threads)

    def patch(self, *what, **how):
        patch = mock.patch.object(*what, **how)
        self.addCleanup(patch.stop)
        return patch.start()

    def path(self, name):
        path = os.path.join(self.music, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def wav(self, name='a.wav', **more):
        return library.sound(self.path(name), **more)

    def encoded(self, name, codec, **more):
        write(self.path(name), codec, NOISE, **more)
        return self.path(name)

    def tracks(self, *paths):
        known = {p: q.analyze(p) if os.path.exists(p) else q.result(p, q.MISSING) for p in paths}
        return [known[p] for p in paths]

    def start(self, *paths, kind=copies.SMALL, name='Friday', player='', playlist='1'):
        return self.copies.start(playlist, name, kind, self.tracks(*paths), lambda r: into(r, kind, player))

    def make(self, *paths, **more):
        run = self.start(*paths, **more)
        run.work()
        return run

    def folder(self, *names, of='Friday (MP3 320)'):
        return os.path.join(self.home, of, *names)

    def there(self, of='Friday (MP3 320)'):
        return sorted(os.listdir(self.folder(of=of))) if os.path.isdir(self.folder(of=of)) else None

    def lines(self, of='Friday (MP3 320)'):
        return content(self.folder(of + '.m3u8', of=of)).decode('utf-8').split('\r\n')

    def listed(self, of='Friday (MP3 320)'):
        return [os.path.relpath(line, self.tmp) for line in self.lines(of) if line and line[0] != '#']

    def remembered(self):
        return json.loads(content(self.memory))['copies']

    def states(self):
        return [(r['tracks'], r['state']) for r in self.copies.rows()]

    def remember(self, **changes):
        """Somebody edits the memory of the only copy."""
        text = json.dumps(dict(copies=[{**self.remembered()[0], **changes}]))
        with open(self.memory, 'w', encoding='utf-8') as f:
            f.write(text)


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

    def test_every_player_when_none_is_chosen(self):
        self.make(self.encoded('a.flac', 'flac'), kind=copies.ANY)
        self.assertEqual(self.there('Friday (every CDJ and XDJ)'), ['Friday (every CDJ and XDJ).m3u8', 'a.aiff'])


class ThePlaylistFile(Case):
    def test_the_same_order_and_twice_is_twice(self):
        a, b, c = self.wav('a.wav'), self.encoded('b.mp3', 'libmp3lame', artist='Kolm', title='Žąsis'), self.wav('c.wav', seconds=3)
        run = self.make(c, b, a, c)
        self.assertEqual(run.ready, {a, c})
        self.assertEqual(self.lines(), ['#EXTM3U', '#EXTINF:3,c', self.folder('c.mp3'), '#EXTINF:2,Kolm - Žąsis', b,
                                        '#EXTINF:2,a', self.folder('a.mp3'), '#EXTINF:3,c', self.folder('c.mp3'), ''])

    def test_two_tracks_with_the_same_name(self):
        self.make(self.wav('one/A.wav'), self.wav('two/a.wav', seconds=3), self.encoded('three/a.flac', 'flac'))
        self.assertEqual(self.there(), ['A.mp3', 'Friday (MP3 320).m3u8', 'a (2).mp3', 'a (3).mp3'])
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['A.mp3', 'a (2).mp3', 'a (3).mp3'])

    def test_playlist_names_that_windows_does_not_accept(self):
        for name, folder in (('Gigs / 10:30 <b>"?*|', 'Gigs - 10-30 -b----- (MP3 320)'), ('...', 'Playlist (MP3 320)'), ('CON', 'CON (MP3 320)'),
                             ('..\\..\\Music', '-..-Music (MP3 320)'), ('Šokiai 夜 🎧. ', 'Šokiai 夜 🎧 (MP3 320)')):
            self.assertEqual(self.make(self.wav(), name=name, playlist=name).folder, folder)
            self.assertEqual(self.there(folder), sorted([f'{folder}.m3u8', 'a.mp3']))

    def test_long_names(self):
        run = self.make(self.wav('🎧' * 60 + 'x.wav'), name='Friday ' * 60)
        self.assertEqual((run.state, run.text, run.why), ('done', '', {}))
        for path in self.listed(run.folder) + [self.copies.place(run.folder)]:
            self.assertLess(len(path.encode('utf-16-le')) // 2, 250)

    def test_another_playlist_with_the_same_name_gets_its_own_folder(self):
        self.make(self.wav())
        self.assertEqual(self.make(self.wav(), playlist='2').folder, 'Friday (MP3 320) (2)')
        self.assertEqual(self.make(self.wav()).folder, 'Friday (MP3 320)')

    def test_a_folder_of_the_owner_with_that_name_stays_as_it_is(self):
        library.sound(self.folder('a.wav'))
        self.assertEqual(self.make(self.wav()).folder, 'Friday (MP3 320) (2)')
        self.assertEqual(self.there(), ['a.wav'])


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


class Trouble(Case):
    def cut(self, path, share=.5):
        size = os.path.getsize(path)
        with open(path, 'r+b') as f:
            f.truncate(int(size * share))
        return path

    def long(self, name, codec='flac'):
        write(self.path(name), codec, np.tile(NOISE, 6))
        return self.path(name)

    def test_a_track_that_stops_in_the_middle_is_still_in_the_copy(self):
        run = self.make(self.cut(self.long('a.flac')), self.cut(self.long('b.wav', 'pcm_s16le')), self.cut(self.long('c.mp3', 'libmp3lame')), self.long('d.wav', 'pcm_s16le'))
        self.assertEqual((run.state, run.why), ('done', {}))
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['a.mp3', 'b.mp3', 'c.mp3', 'd.mp3'])
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3', 'd.mp3'], 'the MP3 is not converted')
        self.assertAlmostEqual(facts(self.folder('b.mp3'))[3], 6, delta=.1)

    def test_damaged_bits_in_the_middle(self):
        path = self.long('a.flac')
        with open(path, 'r+b') as f:
            f.seek(os.path.getsize(path) // 2)
            f.write(b'\0' * 3000)
        run = self.make(path)
        self.assertEqual((run.state, run.why), ('done', {}))
        self.assertGreater(facts(self.folder('a.mp3'))[3], 11)

    def test_what_can_not_be_converted_stays_as_it_is(self):
        bad, good, unreadable = self.encoded('bad.flac', 'flac'), self.wav('good.wav'), self.path('none.wav')
        with open(unreadable, 'wb') as f:
            f.write(b'not audio')
        tracks = self.tracks(bad, good, unreadable)
        with open(bad, 'wb') as f:
            f.write(b'fLaC' + b'\0' * 5000)         # damaged after the check
        run = self.copies.start('1', 'Friday', copies.SMALL, tracks, lambda r: into(r, copies.SMALL))
        run.work()
        self.assertEqual((run.state, run.why), ('done', {bad: 'broken'}))
        self.assertEqual(self.listed(), [r'Music\bad.flac', r'Downloads\DJ Helper\Friday (MP3 320)\good.mp3', r'Music\none.wav'])
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'good.mp3'], 'nothing half converted')

    def test_nothing_could_be_converted(self):
        tracks = self.tracks(self.wav())
        with open(self.path('a.wav'), 'wb') as f:
            f.write(b'x')
        run = self.copies.start('1', 'Friday', copies.SMALL, tracks, lambda r: into(r, copies.SMALL))
        run.work()
        self.assertEqual((run.state, run.why, self.there()), ('done', {self.path('a.wav'): 'broken'}, ['Friday (MP3 320).m3u8']))
        self.assertEqual(self.listed(), [r'Music\a.wav'], 'it goes along as it is')

    def test_a_result_with_another_length_does_not_count(self):
        with mock.patch.object(convert, '_sound', side_effect=lambda s, t, small, real=convert._sound: real(s, t, small) + 1):
            self.assertEqual(self.make(self.wav()).why, {self.path('a.wav'): 'broken'})
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8'])

    def test_a_missing_track_is_left_out(self):
        run = self.make(self.wav(), self.path('gone.wav'), self.path('gone.mp3'))
        self.assertEqual((run.why, self.listed()), ({self.path(n): 'missing' for n in ('gone.wav', 'gone.mp3')}, [r'Downloads\DJ Helper\Friday (MP3 320)\a.mp3']))

    def test_a_file_that_crashes_the_reader_does_not_stop_the_others(self):
        broken, wanted = convert.BrokenProcessPool, convert.one

        def one(source, target, small):
            if 'bad' in source:
                with open(target + '.part', 'w'):
                    raise broken
            return wanted(source, target, small)
        with mock.patch.object(convert, 'one', one):
            run = self.make(self.wav('bad.wav'), self.wav('a.wav'), self.wav('b.wav'))
        self.assertEqual((run.state, run.why, self.there()), ('done', {self.path('bad.wav'): 'broken'}, ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3']))

    def test_not_enough_space(self):
        path = self.wav(seconds=100)
        with mock.patch.object(convert.shutil, 'disk_usage', return_value=mock.Mock(free=convert.SPARE + 4000000)), self.assertRaises(convert.NoSpace) as e:
            self.make(path)
        self.assertEqual((e.exception.need, e.exception.free), (convert.SPARE + 4080000, convert.SPARE + 4000000))
        self.assertEqual((self.there(), self.copies.rows()), (None, []))
        self.assertEqual(self.make(path).state, 'done', 'and it can start again')

    def test_the_disk_is_full_in_the_middle(self):
        with mock.patch.object(convert, '_tags', side_effect=OSError(28, 'No space')):
            run = self.make(self.wav('a.wav'), self.wav('b.wav'))
        self.assertEqual((run.state, 'full' in run.text, self.there(), self.copies.rows()), ('failed', True, None, []))

    def test_what_was_finished_before_the_disk_was_full_stays(self):
        a, b = self.wav('a.wav'), self.wav('b.wav')
        with mock.patch.object(convert, '_tags', side_effect=[[], OSError(28, 'No space')]), mock.patch.object(q, 'WORKERS', 1):
            run = self.make(a, b)
        self.assertEqual((run.state, run.text), ('failed', 'The disk is full. Make some space, then start again.'))
        self.assertEqual((self.there(), self.remembered()[0]['plan'], self.states()), (['a.mp3'], {}, [(1, 'unfinished')]))
        self.assertEqual((self.make(a, b).ready, self.there()), ({b}, ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3']), 'the next one uses it')


class Stopping(Case):
    def test_stop_keeps_what_was_converted(self):
        paths = [self.wav(f'{n}.wav') for n in range(30)]
        run = self.start(*paths)
        real = convert.one

        def one(*job):
            if len(run.ready) >= 3:
                run.stop()
            return real(*job)
        with mock.patch.object(convert, 'one', one), mock.patch.object(q, 'WORKERS', 2):
            run.work()
        done = sorted(os.path.basename(p).replace('wav', 'mp3') for p in run.ready)
        self.assertEqual((run.state, self.there(), self.remembered()[0]['plan']), ('stopped', done, {}), 'and nothing half converted')
        self.assertIn(len(done), range(3, 30))
        self.assertEqual(self.states(), [(len(done), 'unfinished')])
        again = self.make(*paths)
        self.assertEqual((again.state, again.ready, len(self.there())), ('done', set(paths) - run.ready, 31), 'the next one uses them')
        self.assertEqual(len(os.listdir(self.music)), 30)

    def test_stop_in_the_middle_of_a_track(self):
        run = self.start(self.wav(seconds=30))
        run.stop()
        with mock.patch.object(convert, '_begin'):
            convert._stop = run._stop
            self.assertEqual(convert.one(self.path('a.wav'), self.folder('a.mp3'), True), 'stopped')
        self.assertEqual(self.there(), [])
        run.work()

    def test_stop_while_updating_leaves_the_copy_as_it_was(self):
        self.make(self.wav('a.wav'))
        before = self.remembered(), content(self.folder('a.mp3')), self.lines()
        self.wav('a.wav', seconds=4)
        run = self.start(self.path('a.wav'), self.wav('b.wav'))
        run.stop()
        run.work()
        self.assertEqual((run.state, self.there()), ('stopped', ['Friday (MP3 320).m3u8', 'a.mp3']))
        self.assertEqual((self.remembered(), content(self.folder('a.mp3')), self.lines()), before)

    def test_only_one_at_a_time(self):
        run = self.start(self.wav())
        self.assertRaisesRegex(copies.Problem, 'another copy', self.start, self.path('a.wav'), name='Other')
        self.assertEqual([r['state'] for r in self.copies.rows()], ['working'], 'and nothing takes it back')
        self.assertIsNone(self.copies.delete(run.folder))
        run.work()
        self.assertEqual([r['state'] for r in self.copies.rows()], [''])

    def test_with_real_processes(self):
        with mock.patch.object(convert, 'ProcessPoolExecutor', ProcessPoolExecutor):
            run = self.make(self.wav('a.wav'), self.wav('b.wav'))
            self.assertEqual((run.state, run.why, len(run.ready)), ('done', {}, 2))
            run = self.start(*(self.wav(f'{n}.wav', seconds=60) for n in range(20)), name='Long')
            run.stop()
            run.work()
        self.assertEqual((run.state, self.there(run.folder)), ('stopped', None))


class PowerCut(Case):
    """The PC goes off in the middle, and DJ Helper is opened again."""

    def off(self, run):
        run._alone.__exit__(None, None, None)

    def cut_off(self, run):
        """While it converts b.wav. The tracks before that are finished."""
        real = convert.one

        def one(source, target, small):
            if source == self.path('b.wav'):
                with open(target + '.part', 'wb') as f:
                    f.write(b'half')
                raise SystemExit
            return real(source, target, small)
        with mock.patch.object(convert, 'one', one), mock.patch.object(q, 'WORKERS', 1), self.assertRaises(SystemExit):
            run.work()

    def test_in_the_middle_of_a_new_copy(self):
        self.cut_off(self.start(self.wav('a.wav'), self.wav('b.wav')))
        self.assertEqual(self.there(), ['a.mp3', 'b.mp3.part'])
        self.assertEqual((self.states(), self.there()), ([(1, 'unfinished')], ['a.mp3']))
        self.assertEqual(self.make(self.path('a.wav'), self.path('b.wav')).ready, {self.path('b.wav')})
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3'])

    def test_before_anything_has_its_name(self):
        run = self.start(self.wav('a.wav'), self.wav('b.wav'))
        convert.one(self.path('a.wav'), self.folder('a.mp3'), True)
        with open(self.folder('b.mp3.part'), 'wb') as f:
            f.write(b'half')
        self.off(run)
        self.assertEqual(self.there(), ['a.mp3.part', 'b.mp3.part'])
        self.assertEqual((self.copies.rows(), self.there()), ([], None))
        self.assertEqual(self.make(self.path('a.wav'), self.path('b.wav')).state, 'done')

    def test_in_the_middle_of_an_update(self):
        self.make(self.wav('a.wav'))
        before, paths = self.lines(), [self.path('a.wav'), self.wav('c.wav'), self.wav('b.wav')]
        self.cut_off(self.start(*paths))
        self.assertEqual((self.states(), self.lines()), ([(2, '')], before), 'the playlist file is the one from before')
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'c.mp3'])
        self.assertEqual(self.make(*paths).ready, {self.path('b.wav')})

    def test_at_the_very_end(self):
        """While the new files take the place of those from before. All of them are still known, and the next copy finishes it."""
        self.make(*(self.wav(f'{n}.wav') for n in 'abc'))
        run = self.start(*(self.wav(f'{n}.wav', seconds=4) for n in 'abc'))
        real, done = os.replace, []

        def replace(a, b):
            if b.endswith('.mp3'):
                if done:
                    raise SystemExit
                done.append(b)
            real(a, b)
        with mock.patch.object(files.os, 'replace', replace), contextlib.suppress(SystemExit):
            run.work()
        self.assertEqual(self.states(), [(3, 'unfinished')])
        self.assertEqual(self.there(), ['a.mp3', 'b.mp3', 'c.mp3'])
        self.assertEqual(len(self.make(*(self.path(f'{n}.wav') for n in 'abc')).ready), 3)
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3', 'c.mp3'])
        for n in 'abc':
            self.assertAlmostEqual(facts(self.folder(f'{n}.mp3'))[3], 4, delta=.1)

    def test_while_a_new_file_gets_its_name(self):
        """The memory knows it already, but it isn't there."""
        run = self.start(self.wav())
        with mock.patch.object(os, 'rename', side_effect=SystemExit), self.assertRaises(SystemExit):
            run.work()
        self.assertEqual((self.states(), self.there()), ([(0, 'unfinished')], []))
        self.assertEqual((self.make(self.path('a.wav')).ready, self.there()), ({self.path('a.wav')}, ['Friday (MP3 320).m3u8', 'a.mp3']))


class Again(Case):
    """The same copy a second time."""

    def test_only_what_is_new_or_changed(self):
        a, b, gone, c = (self.wav(f'{n}.wav') for n in ('a', 'b', 'left', 'c'))
        self.make(a, b, gone)
        before = os.stat(self.folder('a.mp3')).st_mtime_ns
        self.wav('b.wav', seconds=4)
        run = self.make(c, b, a)
        self.assertEqual((run.ready, run.why), ({b, c}, {}))
        self.assertEqual(os.stat(self.folder('a.mp3')).st_mtime_ns, before)
        self.assertAlmostEqual(facts(self.folder('b.mp3'))[3], 4, delta=.1)
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3', 'c.mp3'])
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['c.mp3', 'b.mp3', 'a.mp3'])
        self.assertTrue(os.path.exists(gone))
        self.assertEqual(len(self.copies.rows()), 1)

    def test_a_converted_file_that_was_deleted_is_made_again(self):
        self.make(self.wav())
        os.remove(self.folder('a.mp3'))
        self.assertEqual((len(self.make(self.path('a.wav')).ready), self.there()), (1, ['Friday (MP3 320).m3u8', 'a.mp3']))

    def test_an_original_that_is_gone_now(self):
        self.make(self.wav('a.wav'), self.wav('b.wav'))
        os.remove(self.path('a.wav'))
        run = self.make(self.path('a.wav'), self.path('b.wav'))
        self.assertEqual((run.why, len(self.listed())), ({}, 2), 'the converted one is still there')

    def test_a_converted_file_that_is_playing_stays(self):
        self.make(self.wav())
        self.wav(seconds=4)
        with open(self.folder('a.mp3'), 'rb'):
            run = self.make(self.path('a.wav'))
        self.assertEqual((run.state, run.why, self.there()), ('done', {self.path('a.wav'): 'used'}, ['Friday (MP3 320).m3u8', 'a.mp3']))
        self.assertEqual(len(self.make(self.path('a.wav')).ready), 1, 'and the next time it is converted')

    def test_after_deleting(self):
        self.make(self.wav())
        self.copies.delete('Friday (MP3 320)')
        self.assertEqual((self.make(self.path('a.wav')).folder, self.there()), ('Friday (MP3 320)', ['Friday (MP3 320).m3u8', 'a.mp3']))


class Originals(Case):
    def test_they_are_never_changed(self):
        paths = [self.encoded('a.flac', 'flac'), self.wav('b.wav'), self.encoded('c.mp3', 'libmp3lame')]
        t = mutagen.File(paths[0])
        t['title'] = 'x'
        t.save()

        def look():
            return [(content(p), os.stat(p).st_mtime_ns) for p in paths]
        before = look()
        for kind in (copies.SMALL, 'CDJ-2000'):
            self.make(*paths, kind=kind, player='CDJ-2000')
            self.assertEqual(self.copies.delete(f'Friday ({kind})'), {})
        self.assertEqual((look(), sorted(os.listdir(self.music))), (before, ['a.flac', 'b.wav', 'c.mp3']))


class Deleting(Case):
    """Only what DJ Helper converted itself, whatever the memory says."""

    def setUp(self):
        super().setUp()
        self.make(self.wav('a.wav'), self.wav('b.wav'))
        self.other = library.sound(self.path('other.mp3'))
        self.others = self.path('others')
        shutil.copytree(self.folder(), self.others)

    def delete(self):
        """-> what stays, after making sure that nothing else is gone"""
        stay = self.copies.delete('Friday (MP3 320)')
        self.assertEqual(sorted(os.listdir(self.music)), ['a.wav', 'b.wav', 'other.mp3', 'others'])
        self.assertEqual(len(os.listdir(self.others)), 3)
        return stay and {why: sorted(names) for why, names in stay.items()}

    def test_all_of_it(self):
        self.assertEqual((self.delete(), self.there(), self.copies.rows()), ({}, None, []))
        self.assertIsNone(self.copies.delete('Friday (MP3 320)'), 'it is gone already')

    def test_what_the_owner_put_into_the_folder_stays(self):
        library.sound(self.folder('mine.mp3'))
        library.sound(self.folder('inside', 'a.mp3'))
        self.assertEqual((self.delete(), self.there()), ({}, ['inside', 'mine.mp3']))
        self.assertEqual(self.copies.rows(), [])

    def test_a_file_whose_original_is_gone_stays(self):
        os.rename(self.path('a.wav'), self.path('others/a.wav'))
        self.assertEqual(self.copies.delete('Friday (MP3 320)'), dict(original=['a.mp3']))
        self.assertEqual((self.there(), [r['tracks'] for r in self.copies.rows()]), (['Friday (MP3 320).m3u8', 'a.mp3'], [1]))
        os.rename(self.path('others/a.wav'), self.path('a.wav'))
        self.assertEqual((self.delete(), self.there()), ({}, None), 'once it is back')

    def test_an_empty_original_is_as_good_as_gone(self):
        open(self.path('a.wav'), 'w').close()
        self.assertEqual(self.delete(), dict(original=['a.mp3']))

    def test_a_file_in_use_stays(self):
        with open(self.folder('a.mp3'), 'rb'):
            self.assertEqual(self.delete(), dict(used=['a.mp3']))
        self.assertEqual((self.delete(), self.there()), ({}, None))

    def test_names_that_lead_out_of_the_folder(self):
        was = [self.path('a.wav'), 1, 1]
        for name in (self.other, self.other.replace('\\', '/'), r'..\..\..\Music\other.mp3', '../../../Music/other.mp3', r'\Music\other.mp3',
                     rf'\\?\{self.other}', self.other[:2] + 'other.mp3', r'.\a.mp3', '..', '', 'a.mp3:x.mp3', 'a.mp3 ', None):
            self.remember(files={name: was})
            self.assertEqual(self.delete(), {}, name)
            self.assertEqual(self.there(), ['a.mp3', 'b.mp3'], name)
            self.remember(files={}, deleted=False)

    def test_folders_that_are_somewhere_else(self):
        files = self.remembered()[0]['files']
        for folder in (self.others, r'..\..\Music\others', '../../Music/others', '..', '.', '', 'C:', None, 5):
            self.remember(folder=folder, files=files, deleted=False)
            self.assertIsNone(self.copies.delete(folder), folder)
            self.delete()
            self.assertEqual(self.copies.rows(), [])
            self.assertEqual(len(self.there()), 3)
            with open(self.memory, 'w', encoding='utf-8') as f:
                json.dump(dict(copies=[dict(folder=folder, files=files)]), f)

    def test_a_folder_that_is_a_link(self):
        shutil.rmtree(self.folder())
        _winapi.CreateJunction(self.others, self.folder())
        self.assertEqual(self.copies.rows(), [])
        self.assertEqual(self.delete(), dict(odd=['a.mp3', 'b.mp3']))
        os.rmdir(self.folder())

    def test_a_file_that_is_the_original(self):
        """Then it's the only one there is."""
        for original in (self.folder('a.mp3'), self.folder('b.mp3'), self.folder().upper() + r'\.\A.MP3', self.tmp + r'\Music\..\Downloads\DJ Helper\Friday (MP3 320)\a.mp3'):
            self.remember(files={'a.mp3': [original, 1, 1]})
            self.assertEqual(self.delete(), dict(original=['a.mp3']), original)

    def test_a_hard_link_to_the_original(self):
        os.remove(self.folder('a.mp3'))
        os.link(self.path('a.wav'), self.folder('a.mp3'))
        self.assertEqual(self.delete(), dict(original=['a.mp3']))

    def test_originals_that_are_nothing(self):
        for original in ('', 'a.wav', self.music, r'\\nobody\there.wav:x'):
            self.remember(files={'a.mp3': [original, 1, 1]})
            self.assertEqual(self.delete(), dict(original=['a.mp3']), original)

    def test_a_folder_called_like_a_track(self):
        os.remove(self.folder('a.mp3'))
        library.sound(self.folder('a.mp3', 'mine.wav'))
        self.assertEqual(self.delete(), dict(odd=['a.mp3']))
        self.assertTrue(os.path.exists(self.folder('a.mp3', 'mine.wav')))

    def test_files_of_another_type(self):
        """A copy as MP3 never has a WAV in it."""
        library.sound(self.folder('mine.wav'))
        self.remember(files={'mine.wav': [self.path('a.wav'), 1, 1]})
        self.assertEqual(self.delete(), {})
        self.assertIn('mine.wav', self.there())

    def test_the_memory_of_an_older_version(self):
        old = self.remembered()[0]
        del old['asks']
        with open(self.memory, 'w', encoding='utf-8') as f:
            json.dump(dict(copies=[old]), f)
        self.assertEqual([c['state'] for c in self.copies.rows()], [''])

    def test_a_damaged_memory(self):
        for text in ('', '{', '[]', '5', '{"copies": 5}', '{"copies": [5, null, {}]}', '{"copies": [{"folder": "Friday (MP3 320)", "files": {"a.mp3": 5, "b.mp3": [1, 2, 3]}}]}'):
            with open(self.memory, 'w') as f:
                f.write(text)
            self.copies.rows()
            self.copies.without({}, [])
            self.delete()
            self.assertEqual(self.there()[-2:], ['a.mp3', 'b.mp3'], text)

    def test_an_edited_plan(self):
        """What is taken back after the PC went off goes by the same rules."""
        library.sound(self.path('other.mp3.part'))
        self.remember(plan={r'..\..\..\Music\other.mp3': [self.path('a.wav'), 1, 1], 'a.mp3': [self.path('a.wav'), 1, 1]})
        self.copies.rows()
        os.remove(self.path('other.mp3.part'))      # fails when it was deleted
        self.assertEqual(len(self.there()), 3)


class Moved(Case):
    """New copies are in the Music folder. One from before stays in the downloads until it's deleted."""

    def setUp(self):
        super().setUp()
        self.a, self.b = self.wav('a.wav'), self.encoded('b.mp3', 'libmp3lame', kbps=320)
        self.make(self.a, self.b)
        copy = self.remembered()[0]
        del copy['music']
        with open(self.memory, 'w', encoding='utf-8') as f:
            json.dump(dict(copies=[copy]), f)
        self.old, self.home = self.home, os.path.join(self.tmp, 'Music', 'DJ Helper')
        self.copies = copies.Copies(self.memory, self.home, self.old)
        self.name = 'Friday (MP3 320)'

    def in_old(self):
        folder = os.path.join(self.old, self.name)
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else None

    def test_it_works_where_it_is(self):
        both = ['Friday (MP3 320).m3u8', 'a.mp3']
        self.assertEqual([(c['folder'], c['tracks'], c['state']) for c in self.copies.rows()], [(self.name, 1, '')])
        self.assertEqual(self.copies.tracks(self.name), [(os.path.join(self.old, self.name, 'a.mp3'), self.a), (self.b, '')])
        c = self.wav('c.wav')
        run = self.make(self.a, self.b, c)
        self.assertEqual((run.state, len(run.ready), self.in_old(), self.there()), ('done', 1, [*both, 'c.mp3'], None), 'rekordbox may know the old path')

    def test_the_next_one_after_deleting_it_is_in_the_music(self):
        self.assertEqual((self.copies.delete(self.name), self.in_old(), os.path.exists(self.a)), ({}, None, True))
        self.assertEqual(self.make(self.a, self.b).state, 'done')
        self.assertEqual((self.in_old(), self.there(), len(self.remembered())), (None, ['Friday (MP3 320).m3u8', 'a.mp3'], 1))
        self.assertEqual((self.copies.delete(self.name), self.there(), os.path.exists(self.a)), ({}, None, True))

    def test_somebody_removed_the_old_folder(self):
        shutil.rmtree(os.path.join(self.old, self.name))
        self.assertEqual(self.make(self.a, self.b).state, 'done')
        self.assertEqual((self.in_old(), self.there()), (None, ['Friday (MP3 320).m3u8', 'a.mp3']))

    def test_rekordbox_still_has_the_old_one(self):
        self.copies.delete(self.name)
        self.make(self.a, self.b)
        old, new = (os.path.join(home, self.name, 'a.mp3') for home in (self.old, self.home))
        tracks = {self.a: ['1'], self.b: ['1', '2', '3'], old: ['2'], new: ['3']}
        playlists = [dict(id=i, name=name, holds=[i], tracks=t) for i, name, t in
                     (('1', 'Friday', [self.a, self.b]), ('2', self.name, [old, self.b]), ('3', self.name, [new, self.b]))]
        tracks, playlists = self.copies.without(tracks, playlists)
        self.assertEqual((tracks, [p['name'] for p in playlists]), ({self.a: ['1'], self.b: ['1']}, ['Friday']))


class InTheLibrary(Case):
    """A copy that was imported into rekordbox."""

    def setUp(self):
        super().setUp()
        self.patch(settings, 'SETTINGS', os.path.join(self.tmp, 'app', 'settings.json'))
        self.patch(settings, 'new_files', lambda: self.home)
        self.patch(settings, 'old_files', lambda: self.home)
        self.patch(rekordbox, 'KEY', library.QUICK)
        self.library = os.path.join(self.tmp, 'master.db')
        self.patch(rekordbox, 'find', lambda: self.library)
        self.patch(api, 'threading', mock.Mock(wraps=threading, Thread=lambda target, daemon: mock.Mock(start=target)))
        self.patch(q, 'scan', lambda paths, stop=None: map(self.fine, paths))
        self.db = library.make(self.library)
        self.addCleanup(self.db.close)
        library.add(self.db, 'djmdPlaylist', ID='9', Name='Gigs', ParentID='root', Attribute=1, Seq=1)
        library.add(self.db, 'djmdPlaylist', ID='1', Name='Friday', ParentID='9', Attribute=0, Seq=1)
        self.a, self.b, self.c = self.wav('a.wav'), self.encoded('b.mp3', 'libmp3lame', kbps=320), self.wav('c.wav')
        for i, p in (('10', self.a), ('11', self.b), ('12', self.c)):
            library.track(self.db, i, p.replace('\\', '/'))
        for n, i in ((3, '10'), (1, '11'), (2, '12'), (4, '12')):          # not in the order they were added
            library.add(self.db, 'djmdSongPlaylist', ID=f'1-{n}', PlaylistID='1', ContentID=i, TrackNo=n)
        self.api = Api()

    def fine(self, path):
        """The files are too short to judge them."""
        return dict(q.analyze(path), verdict=q.OK, level=320)

    def look(self):
        """-> the tracks and playlists on the screen"""
        self.db.commit()
        self.api.library()
        s = self.api.status(0)
        self.assertEqual(s['error'], '')
        ids = {p['id'] for p in s['playlists']}
        for p in s['playlists']:
            self.assertLessEqual(set(p['holds']), ids)
        for r in s['results']:
            self.assertLessEqual(set(r['lists']), ids)
        return sorted(r['name'] for r in s['results']), [p['name'] for p in s['playlists']]

    def copy(self, playlist='1'):
        return self.api.get_ready(playlist, dict(sound=copies.SMALL, player='', into='copy'))

    def import_it(self):
        library.add(self.db, 'djmdPlaylist', ID='2', Name='Friday (MP3 320)', ParentID='9', Attribute=0, Seq=2)
        for n, path in enumerate(self.listed()):
            i = '11' if path.endswith('b.mp3') else f'2{n}'
            if i != '11':
                library.add(self.db, 'djmdContent', ID=i, FolderPath=os.path.join(self.tmp, path).replace('\\', '/').upper())
            library.add(self.db, 'djmdSongPlaylist', ID=f'2-{n}', PlaylistID='2', ContentID=i, TrackNo=n + 1)

    def test_from_the_button_to_the_end(self):
        everything = ['a.wav', 'b.mp3', 'c.wav'], ['Gigs', 'Friday']
        self.assertEqual(self.look(), everything)
        self.assertEqual(self.copy(), '')
        s = self.api.getting_ready()
        self.assertEqual((s['state'], s['done'], s['total']), ('done', 2, 2))
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['b.mp3', 'c.mp3', 'a.mp3', 'c.mp3'], 'the order of rekordbox')
        self.import_it()
        self.assertEqual(self.look(), everything)
        self.assertEqual(self.api.delete_copy(s['folder']), {})
        self.assertEqual((self.look(), self.api.copies()), (everything, []), 'rekordbox still knows its tracks')
        self.assertEqual(len(self.remembered()), 1)
        self.db.execute("DELETE FROM djmdContent WHERE ID LIKE '2%'")
        self.db.execute("DELETE FROM djmdSongPlaylist WHERE PlaylistID = '2'")
        self.db.execute("DELETE FROM djmdPlaylist WHERE ID = '2'")
        self.assertEqual((self.look(), self.remembered()), (everything, []), 'now nobody has to remember it')

    def test_a_converted_track_in_a_playlist_of_the_owner(self):
        """Only the track is hidden, and the playlist can still be copied."""
        self.look()
        self.copy()
        self.import_it()
        library.add(self.db, 'djmdPlaylist', ID='3', Name='Mine', ParentID='root', Attribute=0, Seq=2)
        for n, i in enumerate(('21', '10', '11')):
            library.add(self.db, 'djmdSongPlaylist', ID=f'3-{n}', PlaylistID='3', ContentID=i, TrackNo=n + 1)
        self.assertEqual(self.look(), (['a.wav', 'b.mp3', 'c.wav'], ['Gigs', 'Friday', 'Mine']))
        self.assertEqual([p['tracks'] for p in self.api._list.playlists][-1], [self.a, self.b])
        self.assertEqual(self.copy('3'), '')
        self.assertEqual(self.api.getting_ready()['state'], 'done')

    def test_an_imported_copy_with_nothing_converted(self):
        def add(i, name, *tracks):
            library.add(self.db, 'djmdPlaylist', ID=i, Name=name, ParentID='root', Attribute=0, Seq=int(i))
            for n, t in enumerate(tracks):
                library.add(self.db, 'djmdSongPlaylist', ID=f'{i}-{n}', PlaylistID=i, ContentID=t, TrackNo=n + 1)
        add('4', 'Loud', '11')
        self.look()
        self.assertEqual(self.copy('4'), '')
        self.assertEqual([c['folder'] for c in self.api.copies()], ['Loud (MP3 320)'])
        add('5', 'Loud (MP3 320)', '11')            # imported
        add('6', 'Loud (MP3 320)', '10')            # of the owner, with the same name
        add('7', 'Loud too', '11')                  # and with the same tracks
        self.assertEqual(self.look(), (['a.wav', 'b.mp3', 'c.wav'], ['Gigs', 'Friday', 'Loud', 'Loud (MP3 320)', 'Loud too']))
        self.assertEqual([p['id'] for p in self.api._list.playlists][-3:], ['4', '6', '7'])

    def test_a_replaced_track_is_converted_from_the_new_file(self):
        self.look()
        new = self.wav('new.wav')
        self.api._list.now_is(self.a, self.fine(new), True, [('1', 3, '10', True)], 'Replaced')
        self.copy()
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['b.mp3', 'c.mp3', 'new.mp3', 'c.mp3'])

    def test_a_check_that_was_stopped(self):
        self.look()
        del self.api._list.rows[self.a]
        for answer in (self.api.plan('1'), self.copy()):
            self.assertIn('only checked in part', answer)
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))

    def test_the_size_that_is_offered(self):
        self.look()
        size = self.api.plan('1', dict(sound=copies.SMALL))['size']
        self.copy()
        real = sum(os.path.getsize(os.path.join(self.tmp, p)) for p in set(self.listed()))
        self.assertAlmostEqual(size, real, delta=real * .05)

    def test_no_space(self):
        self.look()
        with mock.patch.object(convert.shutil, 'disk_usage', return_value=mock.Mock(free=5)):
            self.copy()
        self.assertIn('not enough space', self.api.getting_ready()['text'])

    def test_show_in_folder(self):
        self.look()
        self.copy()
        with mock.patch.object(subprocess, 'Popen') as opened:
            self.api.show_copy('Friday (MP3 320)')
            self.api.show_copy('..')
        opened.assert_called_once_with(f'explorer /select,"{self.folder("Friday (MP3 320).m3u8")}"')
