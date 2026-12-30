"""python -m unittest - copies of a playlist for one export: what is in them, and what stays when something goes wrong."""
import contextlib
import os
import subprocess
import threading
from concurrent.futures import ProcessPoolExecutor
from unittest import mock

import numpy as np

import api
import convert
import copies
import files
import realquality as q
import rekordbox
import settings
from api import Api
from tests import library
from tests.sounds import NOISE, Case, busy, content, facts, into, write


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


class BusyMemory(Case):
    """A virus scanner has the memory open. No copy may be forgotten because of that."""

    def setUp(self):
        super().setUp()
        for name in ('Friday', 'Saturday'):
            self.make(self.wav(), name=name, playlist=name)
        self.before = content(self.memory)

    def known(self):
        return {c['name']: c['deleted'] for c in self.remembered()}

    def test_making_one_while_it_is_in_use_for_a_moment(self):
        for n in range(7):                          # that's how often it is read
            with self.subTest(n), busy(self.memory, 1, after=n):
                self.assertEqual(self.make(self.wav(), name=f'New {n}', playlist='new').state, 'done')
            self.assertEqual(self.known(), dict.fromkeys(['Friday', 'Saturday', *(f'New {i}' for i in range(n + 1))], False))

    def test_making_one_while_it_stays_in_use(self):
        for n, error in enumerate((OSError, OSError, copies.Problem)):
            with self.subTest(n), busy(self.memory, after=n):
                self.assertRaisesRegex(error, 'Permission denied', self.start, self.wav(), name='New')
            self.assertEqual((content(self.memory), self.there('New (MP3 320)')), (self.before, None))
        self.assertEqual(self.make(self.wav(), name='New').state, 'done', 'and it works again after that')

    def test_it_gets_busy_while_one_is_made(self):
        run = self.start(self.wav(), name='New')
        with busy(self.memory):
            run.work()
        self.assertEqual((run.state, run.text), ('failed', 'The copy could not be made: Permission denied'))
        self.assertEqual(self.known(), dict(Friday=False, Saturday=False, New=False))
        self.assertEqual(self.make(self.wav(), name='New').state, 'done')

    def test_deleting_one_while_it_is_in_use_for_a_moment(self):
        for n, name in enumerate(('Friday', 'Saturday')):
            with busy(self.memory, 1, after=n):
                self.assertEqual(self.copies.delete(f'{name} (MP3 320)'), {})
            self.assertEqual(self.known(), dict(Friday=True, Saturday=n == 1))

    def test_deleting_one_while_it_stays_in_use(self):
        there = self.there()
        with busy(self.memory):
            self.assertRaises(OSError, self.copies.delete, 'Friday (MP3 320)')
        self.assertEqual((content(self.memory), self.there()), (self.before, there), 'nothing is deleted')
        with busy(self.memory, after=1):
            self.assertRaises(OSError, self.copies.delete, 'Friday (MP3 320)')
        self.assertEqual((content(self.memory), self.there()), (self.before, None))
        self.assertEqual(self.copies.delete('Friday (MP3 320)'), {})
        self.assertEqual(self.known(), dict(Friday=True, Saturday=False))

    def test_other_changes_while_it_stays_in_use(self):
        with busy(self.memory):
            self.assertRaises(OSError, self.copies.follow, self.path('a.wav'), self.path('b.wav'))
        with busy(self.memory, after=1):
            self.assertRaises(OSError, self.copies.asks, 'Friday (MP3 320)', True)
        self.assertEqual(content(self.memory), self.before)
        self.copies.delete('Friday (MP3 320)')
        with busy(self.memory, after=1):
            self.copies.without({}, [])
        self.assertEqual(self.known(), dict(Friday=True, Saturday=False), 'not even the deleted one that rekordbox forgot')

    def test_what_is_only_shown_is_empty_then(self):
        with busy(self.memory):
            self.assertEqual((self.copies.rows(), self.copies.place('Friday (MP3 320)'), self.copies.tracks('Friday (MP3 320)')), ([], None, []))
            self.copies.asks('Friday (MP3 320)', True)
            self.assertEqual(self.copies.without({'a': []}, []), ({'a': []}, []))
            self.assertEqual(self.copies.called('5', 'New', copies.SMALL), 'New (MP3 320)')
        self.assertEqual(content(self.memory), self.before)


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
