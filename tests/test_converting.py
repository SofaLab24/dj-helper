"""python -m unittest - a good track that the player doesn't take: it becomes an AIFF, in the playlists the owner chose."""
import os
import shutil
import tempfile
import unittest
from concurrent.futures.process import BrokenProcessPool
from unittest import mock

import av
import numpy as np
from mutagen import id3
from mutagen.wave import WAVE

import app
import copies
import realquality as q
import replace
import soulseek
from tests import library

RATE, CDJ = 44100, 'CDJ-2000'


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


class Rule(unittest.TestCase):
    """What gets converted, and what is looked for."""

    def result(self, problem=('WAV', 'wav', RATE, 32), claims='WAV lossless', verdict=q.OK, level=320, **more):
        return {**q.result('x', verdict), 'claims': claims, 'level': level, 'problems': app.players.problems(*problem), **more}

    def test_a_good_lossless_track(self):
        flac = self.result(('FLAC', 'flac', RATE, 16), 'FLAC lossless')
        self.assertTrue(app.to_convert(self.result(), 320, CDJ))
        self.assertTrue(app.to_convert(self.result(), 0, CDJ))
        self.assertTrue(app.to_convert(self.result(('WAV', 'wav', RATE, 16, True)), 320, CDJ), 'it might not play')
        self.assertEqual([app.to_convert(flac, 320, p) for p in ('', CDJ, 'CDJ-3000')], [True, True, False], 'every CDJ and XDJ is like a player')

    def test_everything_else_is_looked_for(self):
        for why, r in (('worse', self.result(level=160, verdict=q.FAKE)), ('not sure', self.result(level=0, verdict=q.CHECK)),
                       ('cut off', self.result(stops=100)), ('gone', self.result(verdict=q.MISSING)), ('unreadable', self.result(verdict=q.ERROR)),
                       ('not lossless', self.result(('OGG', 'ogg', RATE), 'OGG 320'))):
            self.assertTrue(app.not_good(r, 320, CDJ), why)
            self.assertFalse(app.to_convert(r, 320, CDJ), why)

    def test_the_quality_decides(self):
        r = self.result(level=192, verdict=q.FAKE)
        self.assertEqual([app.to_convert(r, below, CDJ) for below in (0, 192, 256)], [False, True, False])


class Case(unittest.TestCase):
    """Song.wav has 32 bits and is in three playlists, two of them in a folder. Good.wav is fine."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.music, self.home, self.library = (os.path.join(self.tmp, n) for n in ('Music', 'DJ Helper', 'master.db'))
        self.running, self.converted, self.finder = {'explorer.exe'}, [], mock.Mock()
        self.finder.status.return_value = dict(state='idle', new=[], tracks=[])
        for target, name, value in ((app, 'new_files', lambda: self.home), (app, 'apart', self.apart), (q, 'scan', lambda paths, stop=None: map(q.analyze, paths)),
                                    (app, 'SETTINGS', os.path.join(self.tmp, 'app', 'settings.json')), (app.rekordbox, 'find', lambda: self.library),
                                    (app.rekordbox, 'KEY', library.QUICK), (replace, 'KEY', library.QUICK),
                                    (replace, '_programs', lambda: self.running), (replace, '_covered', {}),
                                    (soulseek, 'Finder', mock.Mock(return_value=self.finder)), (soulseek, 'load_login', lambda: ('me', 'x')),
                                    (app, 'threading', mock.Mock(wraps=app.threading, Thread=lambda target, daemon: mock.Mock(start=target)))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.song, self.good = write(os.path.join(self.music, 'Song.wav')), write(os.path.join(self.music, 'Good.wav'), 16)
        self.aiff, self.gone = (os.path.join(self.music, n) for n in ('Song.aiff', 'gone.mp3'))
        db = library.make(self.library)
        for i, name, parent, kind in (('9', 'Gigs', 'root', 1), ('1', 'Friday', '9', 0), ('2', 'Saturday', '9', 0), ('3', 'Sunday', 'root', 0)):
            library.add(db, 'djmdPlaylist', ID=i, Name=name, ParentID=parent, Attribute=kind, Seq=int(i) % 9)
        library.track(db, '10', self.good, '1', '3')
        library.track(db, '11', self.song, '1', '2', '3', Title='Song')
        library.track(db, '12', self.gone, '1')
        db.commit()
        db.close()
        self.api = app.Api()
        self.api.library()

    def apart(self, work, *args):
        if work is copies.convert:
            self.converted.append(args)
        return work(*args)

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

    def convert(self, *playlists, path=None, anyway=False, player=CDJ):
        """What the button does in these playlists, or in the whole library. -> what the page gets, without the tracks that are gone"""
        fresh = self.api.replace(path or self.song, anyway, 320, player, list(playlists) or None)
        return [r for r in fresh if not r.get('away')] if isinstance(fresh, list) else fresh

    def undo(self, *playlists):
        return self.api.undo(self.aiff, list(playlists) or None)

    def shown(self, api=None):
        api = api or self.api
        return {r['path']: r['lists'] for r in api._results}, {p['id']: p['tracks'] for p in api._playlists}

    def right(self):
        """The list is what another check shows."""
        fresh = app.Api()
        fresh.library()
        self.assertEqual(self.shown(), self.shown(fresh))
        for path in {t for p in self.api._playlists for t in p['tracks']}:
            self.assertEqual({k: self.api._rows[path][k] for k in ('path', 'claims', 'size', 'name', 'level')},
                             {k: fresh._rows[path][k] for k in ('path', 'claims', 'size', 'name', 'level')})


class OnePlaylist(Case):
    def test_only_this_playlist_changes(self):
        before = content(self.song)
        old, new = self.convert('1')
        self.assertEqual((old['path'], old['lists'], new['path'], new['lists'], new['became'], new['undo']),
                         (self.song, ['2', '3'], self.aiff, ['1'], 'Converted', [['1']]))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.aiff', 'gone.mp3'], ['Song.wav'], ['Good.wav', 'Song.wav']])
        self.assertEqual(self.ask("SELECT count(*) FROM djmdContent WHERE ID = '11'"), [(1,)], 'still in the collection')
        self.assertEqual((content(self.song), os.listdir(self.home)), (before, []))
        self.assertEqual((new['claims'], new['bits'], new['problems']), ('AIFF lossless', 24, []))
        self.assertTrue(app.to_convert(old, 320, CDJ))
        self.right()

    def test_a_folder_and_the_whole_library(self):
        self.convert('9', '1', '2')
        self.assertEqual(self.orders(), [['Good.wav', 'Song.aiff', 'gone.mp3'], ['Song.aiff'], ['Good.wav', 'Song.wav']])
        self.right()
        self.assertEqual([r['path'] for r in self.convert()], [self.aiff], 'the old one is in no playlist anymore')
        self.assertEqual((self.orders()[2], len(self.converted)), (['Good.wav', 'Song.aiff'], 1))
        self.right()

    def test_twice_in_the_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = '11' WHERE ID = '1-3'")
        self.api.library()
        self.convert('1')
        self.assertEqual(self.orders(), [['Good.wav', 'Song.aiff', 'Song.aiff'], ['Song.wav'], ['Good.wav', 'Song.wav']])
        self.right()
        self.undo('1')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'Song.wav'])
        self.right()

    def test_twice_in_the_library(self):
        """rekordbox has the same file as Song.wav and as SONG.WAV."""
        db = library.connect(self.library)
        library.track(db, '13', os.path.join(self.music, 'SONG.WAV'), '2')
        db.commit()
        db.close()
        self.api.library()
        before = self.ask('SELECT PlaylistID, TrackNo, ContentID FROM djmdSongPlaylist ORDER BY 1, 2')
        self.convert('2')
        self.assertEqual((self.order('2'), len(self.ask("SELECT 1 FROM djmdContent WHERE FolderPath LIKE '%.aiff'"))), (['Song.aiff'] * 2, 1))
        self.assertEqual(self.shown()[0], {self.song: ['1', '3'], self.good: ['1', '3'], self.gone: ['1'], self.aiff: ['2']})
        self.undo('2')
        self.assertEqual(self.ask('SELECT PlaylistID, TrackNo, ContentID FROM djmdSongPlaylist ORDER BY 1, 2'), before, 'each of them where it was')
        self.assertEqual(self.shown()[0][os.path.join(self.music, 'SONG.WAV')], ['2'])

    def test_in_no_playlist(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = '11'")
        self.api.library()
        self.convert()
        self.right()
        self.assertIn(self.aiff, self.shown()[0])
        self.assertNotIn(self.song, self.shown()[0])
        self.undo()
        self.right()
        self.assertIn(self.song, self.shown()[0])

    def test_no_longer_in_this_playlist(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ID = '2-1'")
        before = self.ask('SELECT * FROM djmdContent'), self.ask('SELECT * FROM djmdSongPlaylist')
        r, = self.convert('2')
        self.assertIn("isn't in this playlist anymore", r['note'])
        self.assertEqual((self.ask('SELECT * FROM djmdContent'), self.ask('SELECT * FROM djmdSongPlaylist')), before)

    def test_only_what_has_to_be_converted(self):
        self.assertIsNone(self.convert('1', path=self.good))
        self.assertIsNone(self.convert('1', path='C:/Windows/notepad.exe'))

    def test_not_in_a_folder(self):
        self.api.scan(self.music)
        self.assertIsNone(self.convert())
        self.assertEqual(self.converted, [])


class TheFile(Case):
    def about(self, name, player=CDJ, **more):
        path = write(os.path.join(self.music, name), **more)
        library_ = library.connect(self.library)
        library.track(library_, name, path, '3')
        library_.commit()
        library_.close()
        self.api.library()
        new = self.convert('3', path=path, player=player)[-1]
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
        self.convert('1')
        self.api = app.Api()                        # the app was closed in the meantime
        self.api.library()
        self.convert('2')
        self.assertEqual((len(self.converted), self.orders()[:2]), (1, [['Good.wav', 'Song.aiff', 'gone.mp3'], ['Song.aiff']]))
        self.assertEqual(self.ask("SELECT count(*) FROM djmdContent WHERE FolderPath LIKE '%.aiff'"), [(1,)])
        self.right()
        self.undo('2')
        self.assertEqual((self.orders()[:2], os.path.isfile(self.aiff)), ([['Good.wav', 'Song.aiff', 'gone.mp3'], ['Song.wav']], True), 'the other playlist keeps it')
        self.right()

    def test_it_is_not_used_when_it_is_gone_or_older_or_does_not_play(self):
        self.convert('1')
        os.utime(self.song)
        os.utime(self.aiff, (5, 5))
        self.assertEqual(self.convert('2')[-1]['name'], 'Song (2).aiff', 'the original was changed after that')
        os.remove(os.path.join(self.music, 'Song (2).aiff'))
        self.assertEqual(self.convert('3')[-1]['name'], 'Song (2).aiff')
        self.assertEqual(len(self.converted), 3)

    def test_one_that_does_not_play_is_not_used(self):
        other = write(os.path.join(self.music, 'other.wav'))
        app.save(app.beside('replaced.json'), **{os.path.normcase(self.song): other})
        self.assertEqual(self.convert('1')[-1]['path'], self.aiff)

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
        self.assertEqual((old['note'], old['offer']), ('The old track is back in its playlists', 'anyway'), 'not again with the button at the bottom')
        shown = self.shown()
        self.assertEqual(([self.ask(f'SELECT * FROM {t} ORDER BY ID') for t in ('djmdContent', 'djmdPlaylist')], self.orders()), everything[:2])
        self.assertEqual((shown[1], shown[0]), (everything[2][1], everything[2][0]))
        self.assertEqual((os.listdir(self.home), os.path.exists(self.aiff)), (['Song.aiff'], False))
        self.right()
        self.convert('1')
        self.assertEqual((len(self.converted), os.listdir(self.home)), (1, []), 'the same file again')

    def test_one_change_after_the_other(self):
        self.convert('1')
        self.assertEqual(self.convert('2')[-1]['undo'], [['1'], ['2']])
        self.assertIsNone(self.undo('3'), 'nothing to take back here')
        self.undo('1')
        self.assertEqual(self.orders(), [['Good.wav', 'Song.wav', 'gone.mp3'], ['Song.aiff'], ['Good.wav', 'Song.wav']])
        self.assertTrue(os.path.isfile(self.aiff))
        self.right()
        self.undo()
        self.assertEqual((self.order('2'), os.path.isfile(self.aiff)), (['Song.wav'], False), 'now nobody needs it')
        self.right()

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
        """found.wav took the place of gone.mp3, and became found.aiff in one playlist. The first Undo doesn't break the second."""
        self.change("UPDATE djmdSongPlaylist SET ContentID = '12' WHERE ID = '2-1'")
        self.api.library()
        before = self.orders()
        new = write(os.path.join(self.home, 'found.wav'))
        self.finder.status.return_value['tracks'] = [dict(path=self.gone, search='', state='found', text='WAV lossless', new=new)]
        self.api._finder = self.finder
        found, = self.convert(path=self.gone, anyway=True)
        self.assertEqual(found['lists'], ['1', '2'], 'in all playlists')
        converted = self.convert('1', path=found['path'])[-1]
        self.assertEqual((self.order('1')[2], self.order('2')), (os.path.basename(converted['path']), [os.path.basename(found['path'])]))
        self.right()
        self.api.undo(found['path'], None)
        self.assertEqual((self.order('1')[2], self.order('2')), (os.path.basename(converted['path']), ['gone.mp3']))
        self.api.undo(converted['path'], None)
        self.assertEqual((self.order('1')[2], self.order('2')), (os.path.basename(found['path']), ['gone.mp3']))
        self.assertEqual(before[2], self.order('3'))


class Refusing(Case):
    def stays(self, note, offer, fresh):
        r, = fresh
        self.assertIn(note, r['note'])
        self.assertEqual((r['offer'], r['lists']), (offer, ['1', '2', '3']))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.wav', 'gone.mp3'], ['Song.wav'], ['Good.wav', 'Song.wav']])

    def test_rekordbox_is_open(self):
        self.running.add('rekordbox.exe')
        for anyway in (False, True):
            self.assertEqual(self.convert('1', anyway=anyway), 'Close rekordbox first, then try again')
        self.assertEqual(self.converted, [], 'before spending time on it')
        self.running.remove('rekordbox.exe')
        self.convert('1')
        self.running.add('rekordbox.exe')
        self.assertEqual(self.undo('1'), 'Close rekordbox first, then try again')
        self.assertEqual(self.order('1')[1], 'Song.aiff')

    def test_rekordbox_is_opened_while_it_converts(self):
        def apart(work, *args):
            self.running.add('rekordbox.exe')
            return self.apart(work, *args)
        with mock.patch.object(app, 'apart', apart):
            self.assertEqual(self.convert('1'), 'Close rekordbox first, then try again')
        self.running.remove('rekordbox.exe')
        self.convert('1')
        self.assertEqual((len(self.converted), os.listdir(self.home)), (1, []), 'the file is used the next time')

    def test_cues_have_to_be_wanted(self):
        self.change("INSERT INTO djmdCue (ID, ContentID, created_at, updated_at) VALUES ('1', '11', 'x', 'x')")
        self.stays('Has 1 cue, and it stays with the old track', 'anyway', self.convert('1'))
        self.assertEqual(self.converted, [])
        old, _ = self.convert('1', anyway=True)
        self.assertEqual((self.order('1')[1], old['note']), ('Song.aiff', ''))

    def test_it_cannot_be_converted(self):
        for result, note, offer in (('broken', "It can't be converted", ''), ('full', 'The disk is full', 'replace'), (BrokenProcessPool(), "It can't be converted", '')):
            with mock.patch.object(app, 'apart', side_effect=[result]):
                self.stays(note, offer, self.convert('1'))
            self.assertEqual(os.listdir(self.home), [])
            self.api.find([self.song], 320, CDJ)
            self.assertEqual(self.finder.start.called, not offer, 'only a damaged one is looked for')
            self.finder.start.reset_mock()
            self.api._results[[r['path'] for r in self.api._results].index(self.song)].pop('broken')

    def test_a_crash_leaves_nothing(self):
        def crash(work, source, target, small):
            shutil.copyfile(source, target + '.part')
            raise BrokenProcessPool
        with mock.patch.object(app, 'apart', crash):
            self.convert('1')
        self.assertEqual((os.listdir(self.home), os.path.isfile(self.song)), ([], True))

    def test_the_drive_is_gone(self):
        os.rename(self.song, self.song + 'x')
        self.stays("its drive isn't plugged in", 'replace', self.convert('1'))
        os.rename(self.song + 'x', self.song)


class Together(Case):
    """The other buttons, after one playlist was changed."""

    def test_it_is_never_looked_for(self):
        paths = [r['path'] for r in self.api._results]
        self.assertEqual(self.api.find(paths, 320, CDJ), '')
        self.assertEqual([r['path'] for r in self.finder.start.call_args.args[0]], [self.gone])
        self.assertEqual(self.api.find([self.song], 320, CDJ), 'nothing')
        self.convert('1')
        self.api.find([r['path'] for r in self.api._results], 320, CDJ)
        self.assertEqual([r['path'] for r in self.finder.start.call_args.args[0]], [self.gone])
        self.assertTrue(self.undo('1'), 'also after another search')

    def test_what_a_copy_takes(self):
        sizes = {p: self.api.copy_choices(p, CDJ) for p in '12'}
        self.assertEqual([[c['kind'] for c in s] for s in sizes.values()], [['MP3 320', CDJ]] * 2)
        self.convert('1')
        self.assertEqual([[c['kind'] for c in self.api.copy_choices(p, CDJ)] for p in '12'], [['MP3 320'], ['MP3 320', CDJ]])
        self.assertEqual([r['path'] for r in self.api._whole('1')[1]], [self.good, self.aiff, self.gone])
        self.assertEqual([r['path'] for r in self.api._whole('2')[1]], [self.song])

    def test_the_saved_list(self):
        self.convert('1')
        path, self.api._window = os.path.join(self.tmp, 'list.txt'), mock.Mock()
        self.api._window.create_file_dialog.return_value = (path,)
        with mock.patch.object(app.os, 'startfile'):
            self.assertIn('1 track saved', self.api.export('x', [self.aiff]))

    def test_another_check_while_it_converts(self):
        def apart(work, *args):
            self.api._reset(app.LIBRARY)
            return self.apart(work, *args)
        with mock.patch.object(app, 'apart', apart):
            self.assertIsNone(self.convert('1'))
        self.assertEqual((self.order('1')[1], self.api._results), ('Song.aiff', []), 'the new check finds it by itself')
