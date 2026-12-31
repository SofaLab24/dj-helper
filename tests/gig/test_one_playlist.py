"""python -m unittest - a good track that the player doesn't take becomes an AIFF in every playlist, and an MP3 only in the one that gets ready."""
import os
import tempfile
import threading
import unittest
from unittest import mock

import av
import numpy as np
from mutagen import id3
from mutagen.wave import WAVE

import api
import files
import settings
import soulseek
from api import Api
from check import players
from check import realquality as q
from gig import convert, plan
from library import rekordbox, replace
from tests.library import world as library
from tests.sounds import Threads
from tracks import Tracks

RATE, CDJ = 44100, 'CDJ-2000'
CONVERT = convert.one                               # the tests count what goes through it


def write(path, bits=32, rate=RATE, seconds=5, seed=1, kind='wav'):
    """Noise over the whole range, so the quality is as good as it gets."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sound = (np.random.default_rng(seed).standard_normal((1, rate * seconds)) * 2 ** 27).astype('<i4')
    with av.open(path, 'w', format=kind) as c:
        s = c.add_stream('flac' if kind == 'flac' else f'pcm_s{bits}le', rate=rate, layout='mono')
        if kind == 'flac' and bits == 24:
            s.codec_context.format = 's32'
        form = 's16' if bits == 16 else 's32'
        frame = av.AudioFrame.from_ndarray((sound >> 16).astype('<i2') if form == 's16' else sound, form, 'mono')
        frame.sample_rate = rate
        for f in av.AudioResampler(s.codec_context.format, 'mono', rate, 4096).resample(frame):
            c.mux(s.encode(f))
        c.mux(s.encode(None))
    return path


def content(path):
    with open(path, 'rb') as f:
        return f.read()


class Case(unittest.TestCase):
    """Song.wav has 32 bits and is in three playlists, two of them in a folder. Good.wav is fine."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.music, self.home, self.library = (os.path.join(self.tmp, n) for n in ('Music', 'DJ Helper', 'master.db'))
        self.running, self.converted, self.finder = {'explorer.exe'}, [], mock.Mock()
        self.finder.status.return_value = dict(state='done', text='', better=False, done=0, total=0, new=[], tracks=[])
        for target, name, value in ((settings, 'new_files', lambda: self.home), (settings, 'old_files', lambda: self.home), (api, 'apart', self.apart), (convert, 'one', self.counted), (convert, 'ProcessPoolExecutor', Threads), (q, 'scan', lambda paths, stop=None: map(q.analyze, paths)),
                                    (settings, 'SETTINGS', os.path.join(self.tmp, 'app', 'settings.json')), (rekordbox, 'find', lambda: self.library),
                                    (rekordbox, 'KEY', library.QUICK), (replace, 'KEY', library.QUICK),
                                    (replace, '_programs', lambda: self.running), (replace, '_covered', {}),
                                    (soulseek, 'Finder', mock.Mock(return_value=self.finder)), (soulseek, 'load_login', lambda: ('me', 'x')),
                                    (api, 'threading', mock.Mock(wraps=threading, Thread=lambda target, daemon: mock.Mock(start=target)))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.song, self.good = write(os.path.join(self.music, 'Song.wav')), write(os.path.join(self.music, 'Good.wav'), 16)
        self.aiff, self.song_mp3, self.gone = (os.path.join(self.music, n) for n in ('Song.aiff', 'Song.mp3', 'gone.mp3'))
        db = library.make(self.library)
        for i, name, parent, kind in (('9', 'Gigs', 'root', 1), ('1', 'Friday', '9', 0), ('2', 'Saturday', '9', 0), ('3', 'Sunday', 'root', 0)):
            library.add(db, 'djmdPlaylist', ID=i, Name=name, ParentID=parent, Attribute=kind, Seq=int(i) % 9)
        library.track(db, '10', self.good, '1', '3')
        library.track(db, '11', self.song, '1', '2', '3', Title='Song')
        library.track(db, '12', self.gone, '1')
        db.commit()
        db.close()
        self.api = Api()
        self.api.library()

    def apart(self, work, *args):
        return work(*args)

    def counted(self, *job):
        self.converted.append(job)
        return CONVERT(*job)

    def change(self, *sql):
        """As if rekordbox did it."""
        db = library.connect(self.library)
        for s in sql:
            db.execute(s)
        db.commit()
        db.close()

    def ask(self, sql):
        db = library.connect(self.library)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def order(self, playlist):
        return [os.path.basename(p) for p, in self.ask(
            f"SELECT FolderPath FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID = ContentID WHERE PlaylistID = '{playlist}' ORDER BY s.TrackNo")]

    def orders(self):
        return [self.order(p) for p in '123']

    def convert(self, playlist, player=CDJ, sound='320+'):
        """Gets it ready. -> the tracks that are different now"""
        seen = len(self.api._list.news)
        self.assertEqual(self.api.get_ready(playlist, dict(sound=sound, player=player, into='here')), '')
        return [r for change in self.api.changed(seen) for r in change['rows'] if not r.get('away')]

    def shrink(self, playlist):
        """Gets it ready as MP3 320, which only changes this playlist. Good.wav becomes one too."""
        return self.convert(playlist, sound=plan.SMALL)

    def undo(self, *playlists, new=None):
        return self.api.undo(new or self.aiff, list(playlists) or None)

    def shown(self, api=None):
        api = api or self.api
        return {r['path']: r['lists'] for r in api._list.results}, {p['id']: list(p['tracks']) for p in api._list.playlists}

    def right(self):
        """The list is what another check shows."""
        fresh = Api()
        fresh.library()
        self.assertEqual(self.shown(), self.shown(fresh))
        for path in {t for p in self.api._list.playlists for t in p['tracks']}:
            self.assertEqual({k: self.api._list.rows[path][k] for k in ('path', 'claims', 'size', 'name', 'level')},
                             {k: fresh._list.rows[path][k] for k in ('path', 'claims', 'size', 'name', 'level')})


class OnePlaylist(Case):
    def test_only_this_playlist_changes(self):
        before = content(self.song)
        old, new = self.shrink('1')[-2:]
        self.assertEqual((old['path'], old['lists'], new['path'], new['lists'], new['became'], new['undo']),
                         (self.song, ['2', '3'], self.song_mp3, ['1'], 'Converted', [['1']]))
        self.assertEqual(self.orders(), [['Good.mp3', 'Song.mp3', 'gone.mp3'], ['Song.wav'], ['Good.wav', 'Song.wav']])
        self.assertEqual((content(self.song), os.listdir(self.home)), (before, []))
        self.assertEqual((new['claims'], new['problems']), ('MP3 320', []))
        self.right()

    def test_an_aiff_goes_into_every_playlist(self):
        before = content(self.song)
        new, = self.convert('1')
        self.assertEqual((new['path'], new['lists'], new['became'], new['undo']), (self.aiff, ['1', '2', '3'], 'Converted', [['1', '2', '3']]))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.aiff', 'gone.mp3'], ['Song.aiff'], ['Good.wav', 'Song.aiff']])
        self.assertEqual(self.ask("SELECT count(*) FROM djmdContent WHERE ID = '11'"), [(1,)], 'still in the collection')
        self.assertEqual((content(self.song), os.listdir(self.home)), (before, []))
        self.assertEqual((new['claims'], new['bits'], new['problems']), ('AIFF lossless', 24, []))
        self.right()

    def test_one_playlist_after_the_other(self):
        self.shrink('1')
        self.shrink('2')
        self.assertEqual(self.orders(), [['Good.mp3', 'Song.mp3', 'gone.mp3'], ['Song.mp3'], ['Good.wav', 'Song.wav']])
        self.right()
        self.assertEqual([r['name'] for r in self.shrink('3')], ['Good.mp3', 'Song.mp3'], 'the old ones are in no playlist anymore')
        self.assertEqual((self.orders()[2], len(self.converted)), (['Good.mp3', 'Song.mp3'], 2), 'each of them once')
        self.right()

    def test_twice_in_the_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = '11' WHERE ID = '1-3'")
        self.api.library()
        self.shrink('1')
        self.assertEqual(self.orders(), [['Good.mp3', 'Song.mp3', 'Song.mp3'], ['Song.wav'], ['Good.wav', 'Song.wav']])
        self.right()
        self.undo('1', new=self.song_mp3)
        self.assertEqual(self.order('1'), ['Good.mp3', 'Song.wav', 'Song.wav'])
        self.right()

    def test_twice_in_the_library(self):
        """rekordbox has the same file as Song.wav and as SONG.WAV."""
        db = library.connect(self.library)
        library.track(db, '13', os.path.join(self.music, 'SONG.WAV'), '2')
        db.commit()
        db.close()
        self.api.library()
        before = self.ask('SELECT PlaylistID, TrackNo, ContentID FROM djmdSongPlaylist ORDER BY 1, 2')
        self.shrink('2')
        self.assertEqual((self.order('2'), len(self.ask("SELECT 1 FROM djmdContent WHERE FolderPath LIKE '%Song.mp3'"))), (['Song.mp3'] * 2, 1))
        self.assertEqual(self.shown()[0], {self.song: ['1', '3'], self.good: ['1', '3'], self.gone: ['1'], self.song_mp3: ['2']})
        self.undo('2', new=self.song_mp3)
        self.assertEqual(self.ask('SELECT PlaylistID, TrackNo, ContentID FROM djmdSongPlaylist ORDER BY 1, 2'), before, 'each of them where it was')
        self.assertEqual(self.shown()[0][os.path.join(self.music, 'SONG.WAV')], ['2'])

    def test_no_longer_in_this_playlist(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ID = '2-1'")
        before = self.ask('SELECT * FROM djmdContent'), self.ask('SELECT * FROM djmdSongPlaylist')
        self.assertEqual(self.shrink('2'), [])
        self.assertIn("isn't in this playlist anymore", self.api.getting_ready()['tracks'][0]['text'])
        self.assertEqual((self.ask('SELECT * FROM djmdContent'), self.ask('SELECT * FROM djmdSongPlaylist')), before)


class TheFile(Case):
    def about(self, name, player=CDJ, **more):
        path = write(os.path.join(self.music, name), **more)
        library_ = library.connect(self.library)
        library.track(library_, name, path, '3')
        library_.commit()
        library_.close()
        self.api.library()
        new = next(r for r in reversed(self.convert('3', player)) if r['name'].startswith(name[0]))
        return new['claims'], new['bits'], new['rate']

    def test_bits_and_rate(self):
        self.assertEqual(self.about('a.flac', kind='flac', bits=16), ('AIFF lossless', 16, 44100))
        self.assertEqual(self.about('b.flac', kind='flac', bits=24), ('AIFF lossless', 24, 44100))
        self.assertEqual(self.about('c.wav', bits=24, rate=96000), ('AIFF lossless', 24, 48000))

    def test_the_tags_come_along(self):
        tags = WAVE(self.song)
        tags.add_tags()
        tags.tags.add(id3.TPE1(encoding=3, text='Kolm'))
        tags.tags.add(id3.TIT2(encoding=3, text='Ninth Floor'))
        tags.save()
        self.api.library()
        self.assertEqual(self.convert('1')[-1]['search'], 'Kolm - Ninth Floor')

    def test_it_is_used_again(self):
        self.shrink('1')
        self.api = Api()                        # the app was closed in the meantime
        self.api.library()
        self.shrink('2')
        self.assertEqual((len(self.converted), self.orders()[:2]), (2, [['Good.mp3', 'Song.mp3', 'gone.mp3'], ['Song.mp3']]), 'Good.wav and Song.wav, once')
        self.assertEqual(self.ask("SELECT count(*) FROM djmdContent WHERE FolderPath LIKE '%Song.mp3'"), [(1,)])
        self.right()
        self.undo('2', new=self.song_mp3)
        self.assertEqual((self.orders()[:2], os.path.isfile(self.song_mp3)), ([['Good.mp3', 'Song.mp3', 'gone.mp3'], ['Song.wav']], True), 'the other playlist keeps it')
        self.right()

    def test_it_is_not_used_when_it_is_gone_or_older_or_does_not_play(self):
        self.shrink('1')
        os.utime(self.song)
        os.utime(self.song_mp3, (5, 5))
        self.assertEqual(self.shrink('2')[-1]['name'], 'Song (2).mp3', 'the original was changed after that')
        os.remove(os.path.join(self.music, 'Song (2).mp3'))
        self.assertEqual(self.shrink('3')[-1]['name'], 'Song (2).mp3')
        self.assertEqual(len(self.converted), 4, 'Song.wav three times, and Good.wav once')

    def test_one_that_does_not_play_is_not_used(self):
        other = write(os.path.join(self.music, 'other.wav'))
        files.save(settings.beside('replaced.json'), **{os.path.normcase(self.song): other})
        self.assertEqual(self.convert('1')[-1]['path'], self.aiff)

    def test_what_was_converted_before_has_to_be_newer_and_fine(self):
        def used():
            r = self.api._converted_before(self.song, CDJ, '.aiff')
            return r and r['path']

        def times(song, aiff):
            os.utime(self.song, ns=(song, song))
            os.utime(self.aiff, ns=(aiff, aiff))
        self.convert('1')
        self.assertEqual(used(), self.aiff)
        times(10 ** 18, 10 ** 18)
        self.assertIsNone(used(), 'nobody knows which one is newer')
        times(10 ** 18, 10 ** 18 + 1000)
        self.assertEqual(used(), self.aiff)
        known = self.api._checked.tracks()[self.aiff]
        for wrong in (dict(verdict=q.ERROR), dict(stops=3), dict(problems=players.problems('AIFF', 'aiff', 96000, 24)),
                      dict(problems=players.problems('AIFF', 'aiff', 44100, 16, True))):         # it only might not play
            with mock.patch.dict(self.api._checked.tracks(), {self.aiff: [known[0], {**known[1], **wrong}]}):
                self.assertIsNone(used(), wrong)
        self.assertEqual(used(), self.aiff)
        os.remove(self.song)
        self.assertIsNone(used(), 'the old one is gone')

    def test_a_taken_name(self):
        for folder in (self.music, self.home):
            write(os.path.join(folder, 'Song.aiff'), kind='wav')
        mine = content(self.aiff)
        self.assertEqual(self.convert('1')[-1]['name'], 'Song (2).aiff')
        self.assertEqual((content(self.aiff), content(os.path.join(self.home, 'Song.aiff'))), (mine, mine))


class Taking(Case):
    """Undo."""

    def test_everything_is_back(self):
        everything = [self.ask(f'SELECT * FROM {t} ORDER BY ID') for t in ('djmdContent', 'djmdPlaylist')], self.orders(), self.shown()
        self.convert('1')
        gone, old = self.undo('1')
        self.assertEqual((gone['away'], old['lists']), (True, ['1', '2', '3']))
        self.assertTrue(old['back'], 'not again with the button for all of them')
        shown = self.shown()
        self.assertEqual(([self.ask(f'SELECT * FROM {t} ORDER BY ID') for t in ('djmdContent', 'djmdPlaylist')], self.orders()), everything[:2])
        self.assertEqual((shown[1], shown[0]), (everything[2][1], everything[2][0]))
        self.assertEqual((os.listdir(self.home), os.path.exists(self.aiff)), (['Song.aiff'], False))
        self.right()
        self.convert('1')
        self.assertEqual((len(self.converted), os.listdir(self.home)), (1, []), 'the same file again')

    def test_one_change_after_the_other(self):
        self.shrink('1')
        self.assertEqual(self.shrink('2')[-1]['undo'], [['1'], ['2']])
        self.assertEqual(self.undo('3', new=self.song_mp3), [], 'nothing to take back here')
        self.undo('1', new=self.song_mp3)
        self.assertEqual(self.orders(), [['Good.mp3', 'Song.wav', 'gone.mp3'], ['Song.mp3'], ['Good.wav', 'Song.wav']])
        self.assertTrue(os.path.isfile(self.song_mp3))
        self.right()
        self.undo(new=self.song_mp3)
        self.assertEqual((self.order('2'), os.path.isfile(self.song_mp3)), (['Song.wav'], False), 'now nobody needs it')
        self.right()

    def test_what_took_its_place_is_only_forgotten_with_the_last_playlist(self):
        def remembered():
            return files.load(settings.beside('replaced.json'))
        good = {os.path.normcase(self.good): os.path.join(self.music, 'Good.mp3')}
        self.shrink('1')
        self.shrink('2')
        self.undo('1', new=self.song_mp3)
        self.assertEqual(remembered(), {**good, os.path.normcase(self.song): self.song_mp3}, 'Saturday still has the new one')
        self.undo('2', new=self.song_mp3)
        self.assertEqual(remembered(), good)

    def test_what_another_file_replaced_is_not_forgotten(self):
        self.convert('1')
        entry = {os.path.normcase(self.song): 'C:/another.aiff'}
        files.save(settings.beside('replaced.json'), **entry)
        self.undo('1')
        self.assertEqual(files.load(settings.beside('replaced.json')), entry)

    def test_a_full_disk(self):
        self.convert('1')
        before = self.orders()
        with mock.patch.object(replace, 'take_back', side_effect=OSError(28, 'No space left on device')):
            self.assertEqual(self.undo('1'), 'The disk is full, so nothing was changed')
        self.assertEqual(self.orders(), before)
        self.assertEqual(len(self.undo('1')), 2, 'it can be tried again')

    def test_it_was_in_this_playlist_already(self):
        self.convert('1')
        self.change("""INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, created_at, updated_at) VALUES ('x', '1', '11', 4, 'x', 'x')""")
        self.api.library()
        self.convert('1')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3'])
        self.right()
        self.undo('1')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Song.wav'], 'only what the last change took')
        self.right()

    def test_a_found_track_that_was_converted_after_that(self):
        """found.wav took the place of gone.mp3, and became found.mp3 in one playlist. The first Undo doesn't break the second."""
        self.change("UPDATE djmdSongPlaylist SET ContentID = '12' WHERE ID = '2-1'")
        self.api.library()
        self.finder.status.return_value.update(done=1, total=1, tracks=[dict(path=self.gone, state='found', text='', new=write(os.path.join(self.home, 'found.wav')))])
        self.shrink('1')
        self.api.answer(self.gone, 'use')
        self.assertEqual((self.order('1')[2], self.order('2')), ('found.mp3', ['found.wav']))
        self.right()
        self.api.undo(os.path.join(self.music, 'found.wav'), None)
        self.assertEqual((self.order('1')[2], self.order('2')), ('found.mp3', ['gone.mp3']))
        self.api.undo(os.path.join(self.music, 'found.mp3'), None)
        self.assertEqual((self.order('1')[2], self.order('2')), ('found.wav', ['gone.mp3']))


class Together(Case):
    """The other buttons, after one playlist was changed."""

    def test_undo_while_rekordbox_is_open(self):
        self.convert('1')
        self.running.add('rekordbox.exe')
        self.assertEqual(self.undo('1'), 'Close rekordbox first, then try again')
        self.assertEqual(self.order('1')[1], 'Song.aiff')

    def test_undo_after_another_check(self):
        before = self.orders()
        self.convert('1')
        self.api.library()
        self.assertEqual(self.api._list.rows[self.aiff]['undo'], [['1', '2', '3']])
        self.assertEqual(len(self.undo('1')), 2)
        self.assertEqual(self.orders(), before)
        self.right()

    def test_another_check_in_the_middle(self):
        real = replace.put

        def put(*args):
            self.api._list = Tracks(api.LIBRARY, self.api._list)
            self.api._list.state = 'done'
            return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.assertEqual(self.convert('1'), [])
        self.assertEqual((self.order('1')[1], self.api._list.results), ('Song.aiff', []), 'the new check finds it by itself')
