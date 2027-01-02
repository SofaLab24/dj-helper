"""python -m unittest - copies of a playlist for one export: what is in them, and what stays when something goes wrong."""
import _winapi
import contextlib
import json
import os
import subprocess
import threading
from concurrent.futures import ProcessPoolExecutor
from unittest import mock

import numpy as np

import api
import files
import settings
from api import Api
from check import realquality as q
from gig import convert, copies
from library import rekordbox
from tests.pretend import library
from tests.sounds import NOISE, Case, busy, content, facts, into, mark, write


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
            if os.path.basename(source) == 'bad.wav':       # not anywhere in the path: the temporary folder has a random name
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

    def test_another_window_can_start_after_one_that_failed(self):
        kept = None                                 # with everything in it, so that Python doesn't clean up the lock by itself
        with mock.patch.object(convert, 'check_space', side_effect=OSError(28, 'No space')):
            try:
                self.start(self.wav())
            except copies.Problem as e:
                kept = e
        self.assertIn('No space', str(kept))
        self.copies = copies.Copies(self.memory, self.home)
        self.assertEqual(self.make(self.path('a.wav')).state, 'done')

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

    def test_a_half_file_that_is_in_use(self):
        a = self.wav()
        run = self.start(a)
        with open(self.folder('a.mp3.part'), 'wb') as f:
            f.write(b'half')
        run.stop()
        with open(self.folder('a.mp3.part'), 'rb'):
            run.work()
        self.assertEqual((run.state, self.there()), ('stopped', ['a.mp3.part']))
        self.assertEqual(self.remembered()[0]['files'], {'a.mp3': [a, *files.stamp(a)]}, "it isn't forgotten")
        self.assertEqual((self.copies.delete(run.folder), self.there()), ({}, None))

    def test_stop_a_copy_in_which_nothing_was_converted(self):
        b = self.encoded('b.mp3', 'libmp3lame', kbps=320)
        self.make(b)
        before = self.lines()
        self.assertEqual((self.there(), self.listed()), (['Friday (MP3 320).m3u8'], [r'Music\b.mp3']))
        run = self.start(b, self.wav())
        run.stop()
        run.work()
        self.assertEqual((run.state, self.there()), ('stopped', ['Friday (MP3 320).m3u8']))
        self.assertEqual((self.lines(), self.states(), self.remembered()[0]['deleted']), (before, [(0, '')], False))

    def test_only_one_at_a_time(self):
        run = self.start(self.wav())
        self.assertRaisesRegex(copies.Problem, 'another copy', self.start, self.path('a.wav'), name='Other')
        self.assertEqual([r['state'] for r in self.copies.rows()], ['working'], 'and nothing takes it back')
        self.assertRaisesRegex(copies.Problem, 'making this copy', self.copies.delete, run.folder)
        run.work()
        self.assertEqual([r['state'] for r in self.copies.rows()], [''])

    def test_with_real_processes(self):
        with mock.patch.object(convert, 'ProcessPoolExecutor', ProcessPoolExecutor):
            run = self.make(self.wav('a.wav'), self.wav('b.wav'))
            self.assertEqual((run.state, run.why, len(run.ready)), ('done', {}, 2))
            run = self.start(*(self.wav(f'{n}.wav', seconds=60) for n in range(20)), name='Long', playlist='2')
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

    def test_deleting_it_right_after_that(self):
        """Before anybody tidied up."""
        self.cut_off(self.start(self.wav('a.wav'), self.wav('b.wav')))
        self.assertEqual((self.copies.delete('Friday (MP3 320)'), self.there()), ({}, None))

    def test_deleting_it_after_the_very_end(self):
        """Some of the files are new and some are from before, and all of them are from us."""
        self.make(*(self.wav(f'{n}.wav') for n in 'ab'))
        run, real = self.start(*(self.wav(f'{n}.wav', seconds=4) for n in 'ab')), os.replace

        def replace(a, b):
            if b.endswith('b.mp3'):
                raise SystemExit
            real(a, b)
        with mock.patch.object(files.os, 'replace', replace), contextlib.suppress(SystemExit):
            run.work()
        self.copies.rows()
        self.assertEqual((self.copies.delete('Friday (MP3 320)'), self.there()), ({}, None))

    def test_after_a_new_version_took_the_place_of_an_old_one(self):
        """The memory can't say yet which version it is. The new file has its name already, and isn't converted again."""
        self.make(self.wav('a.wav'))
        a, b = self.wav('a.wav', seconds=4), self.wav('b.wav')
        run, real = self.start(a, b), os.replace

        def replace(old, new):
            real(old, new)
            if new.endswith('.mp3'):
                raise SystemExit
        with mock.patch.object(files.os, 'replace', replace), self.assertRaises(SystemExit):
            run.work()
        self.assertEqual(self.remembered()[0]['files'], {'a.mp3': [a, 0, 0], 'b.mp3': [b, *files.stamp(b)]})
        self.assertEqual(self.make(a, b).ready, {a})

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
                self.assertEqual(self.make(self.wav(), name=f'New {n}', playlist=f'new {n}').state, 'done')
            self.assertEqual(self.known(), dict.fromkeys(['Friday', 'Saturday', *(f'New {i}' for i in range(n + 1))], False))

    def test_making_one_while_it_stays_in_use(self):
        for n, error in enumerate((OSError, OSError, OSError, copies.Problem)):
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
        with busy(self.memory, after=3):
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

    def test_one_that_was_overwritten(self):
        """A copy from an older version doesn't know how its files were, only when it was made. Then a later date tells."""
        for older, later, known in ((False, False, True), (True, True, True), (True, False, False)):
            with self.subTest(older=older, later=later):
                name = f'{older}{later}'
                a, of = self.wav(f'{name}.wav'), f'{name} (MP3 320)'
                self.make(a, name=name, playlist=name)
                if older:
                    memory = files.read(self.memory)
                    for c in memory['copies']:
                        del c['made']
                    files.write(self.memory, json.dumps(memory))
                mp3 = self.folder(f'{name}.mp3', of=of)
                with open(mp3, 'wb') as f:
                    f.write(b'another recording')
                when = 4 * 10 ** 18 if later else 10 ** 18
                os.utime(mp3, ns=(when, when))
                self.make(a, name=name, playlist=name)
                self.assertEqual(content(mp3), b'another recording')
                self.assertEqual([os.path.basename(p) for p in self.listed(of)], [f'{name} (2).mp3' if known else f'{name}.mp3'])
                self.copies.delete(of)
                self.assertEqual(self.there(of), [f'{name}.mp3'] if known else None)

    def test_stopped_while_it_compares(self):
        """Then nobody knows yet whether it was overwritten, so the next copy compares again."""
        a, asked = self.wav(), []
        self.make(a)
        mp3 = self.folder('a.mp3')
        os.utime(mp3, ns=(10 ** 18, 10 ** 18))
        before = content(self.memory)
        for sounds in (None, True, True):
            run = self.copies.start('1', 'Friday', copies.SMALL, self.tracks(a), lambda r: '.mp3', same=lambda *two: asked.append(two) or sounds)
            if sounds is None:
                self.assertEqual((run, content(self.memory)), (None, before), 'nothing was planned')
            else:
                run.work()
            self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3'])
        self.assertEqual(asked, [(a, mp3)] * 2)

    def test_overwritten_and_the_original_is_gone(self):
        """Then nobody can compare them, and it may be the only one there is."""
        self.make(self.wav())
        os.remove(self.path('a.wav'))
        os.utime(self.folder('a.mp3'), ns=(10 ** 18, 10 ** 18))
        self.make(self.path('a.wav'))
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['a.mp3'])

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

    def test_one_that_was_playing_and_then_overwritten(self):
        a = self.wav()
        self.make(a)
        self.wav(seconds=4)
        with open(self.folder('a.mp3'), 'rb'):
            self.make(a)
        mine = library.sound(self.folder('a.mp3'), seconds=3)
        before = mark(mine)
        run = self.make(a)
        self.assertEqual((mark(mine), run.stays, [os.path.basename(p) for p in self.listed()]), (before, ['a.mp3'], ['a (2).mp3']))

    def test_a_track_that_left_the_playlist(self):
        a, b = self.wav('a.wav'), self.wav('b.wav')
        for later in (lambda: self.make(a), lambda: self.copies.delete('Friday (MP3 320)')):
            self.make(a, b)
            with open(self.folder('b.mp3'), 'rb'):
                self.make(a)
            self.assertEqual((self.there(), sorted(self.remembered()[0]['files'])), (['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3'], ['a.mp3', 'b.mp3']),
                             'it is playing, so it stays and is still known')
            self.assertEqual(len(self.listed()), 1)
            later()
            self.assertNotIn('b.mp3', self.there() or [])
            self.assertNotIn('b.mp3', self.remembered()[0]['files'])

    def test_a_copy_for_a_player_after_opening_the_app_again(self):
        self.make(self.encoded('a.flac', 'flac'), kind='CDJ-2000', player='CDJ-2000')
        self.copies = copies.Copies(self.memory, self.home)
        self.assertEqual(self.there('Friday (CDJ-2000)'), ['Friday (CDJ-2000).m3u8', 'a.aiff'])
        self.assertEqual((self.states(), list(self.remembered()[0]['files'])), ([(1, '')], ['a.aiff']))

    def test_after_deleting(self):
        self.make(self.wav())
        self.copies.delete('Friday (MP3 320)')
        self.assertEqual((self.make(self.path('a.wav')).folder, self.there()), ('Friday (MP3 320)', ['Friday (MP3 320).m3u8', 'a.mp3']))


class Renamed(Case):
    """The playlist got another name after the copy was made."""

    def setUp(self):
        super().setUp()
        self.a, self.b = self.wav('a.wav'), self.wav('b.wav')
        self.make(self.a)

    def there_are(self, *folders):
        self.assertEqual(sorted(c['folder'] for c in self.copies.rows()), sorted(folders))

    def test_the_copy_is_updated_and_keeps_its_name(self):
        self.assertEqual(self.copies.called('1', 'Night', 'MP3 320'), 'Friday (MP3 320)', 'the window says it before')
        run = self.make(self.a, self.b, name='Night')
        self.assertEqual((run.folder, run.ready), ('Friday (MP3 320)', {self.b}))
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3'])
        self.there_are('Friday (MP3 320)')

    def test_another_kind_is_another_copy(self):
        self.make(self.a, name='Night', kind='CDJ-2000', player='CDJ-2000')
        self.there_are('Friday (MP3 320)', 'Night (CDJ-2000)')

    def test_another_playlist_that_has_the_old_name_now(self):
        self.assertEqual(self.make(self.a, playlist='2').folder, 'Friday (MP3 320) (2)')

    def test_a_deleted_copy_does_not_give_its_name(self):
        self.copies.delete('Friday (MP3 320)')
        self.assertEqual(self.make(self.a, name='Night').folder, 'Night (MP3 320)')

    def test_of_two_copies_the_one_with_the_new_name(self):
        self.two(2, 3)
        self.assertEqual(self.copies.called('1', 'Night', 'MP3 320'), 'Night (MP3 320)')
        self.assertEqual(self.copies.called('1', 'Friday', 'MP3 320'), 'Friday (MP3 320)')
        self.copies.delete('Night (MP3 320)')
        self.assertEqual(self.copies.called('1', 'Night', 'MP3 320'), 'Friday (MP3 320)', 'only this one is there now')

    def test_of_two_copies_with_old_names_the_newest(self):
        for friday, night, newest in ((2, 3, 'Night (MP3 320)'), (3, 2, 'Friday (MP3 320)')):
            self.two(friday, night)
            self.assertEqual(self.copies.called('1', 'Party', 'MP3 320'), newest)

    def two(self, friday, night):
        """An older version of the app made a second copy. The numbers say when they were made."""
        os.makedirs(self.folder(of='Night (MP3 320)'), exist_ok=True)
        copy = self.remembered()[0]
        files.write(self.memory, json.dumps(dict(copies=[dict(copy, when=friday), dict(copy, name='Night', folder='Night (MP3 320)', files={}, when=night)])))


class MovedOriginals(Case):
    """DJ Helper moved a file that two copies may use. "Friday" has a.mp3, made from a.wav, and m.mp3 as it is. "Saturday" has b.mp3."""

    def setUp(self):
        super().setUp()
        self.a, self.m = self.wav('a.wav'), self.encoded('m.mp3', 'libmp3lame', kbps=320)
        self.make(self.a, self.m)
        self.make(self.wav('b.wav'), name='Saturday', playlist='2')
        self.lists = [self.folder(f'{n} (MP3 320).m3u8', of=f'{n} (MP3 320)') for n in ('Friday', 'Saturday')]

    def move(self, old):
        """-> where it is now, and the files that were written"""
        new = self.path('moved/' + os.path.basename(old))
        os.rename(old, new)
        with mock.patch.object(files, 'write', wraps=files.write) as write:
            self.copies.follow(old.upper(), new)
        return new, [c.args[0] for c in write.call_args_list]

    def test_one_that_was_converted(self):
        memory, lists = self.remembered(), [content(p) for p in self.lists]
        new, written = self.move(self.a)
        memory[0]['files']['a.mp3'][0] = new        # and the size, the time and everything else as before
        self.assertEqual((self.remembered(), written), (memory, [self.memory]))
        self.assertEqual([content(p) for p in self.lists], lists)
        self.assertEqual((self.copies.delete('Friday (MP3 320)'), self.there()), ({}, None), 'it still knows its original')

    def test_one_that_is_in_the_copy_as_it_is(self):
        memory, (friday, saturday) = content(self.memory), [content(p) for p in self.lists]
        new, written = self.move(self.m)
        self.assertEqual([content(p) for p in self.lists], [friday.replace(self.m.encode(), new.encode()), saturday])
        self.assertIn(new, self.lines())
        self.assertEqual((content(self.memory), written), (memory, self.lists[:1]))

    def test_one_that_no_copy_uses(self):
        before = [content(p) for p in (self.memory, *self.lists)]
        self.assertEqual(self.move(self.wav('other.wav'))[1], [])
        self.assertEqual([content(p) for p in (self.memory, *self.lists)], before)

    def test_a_folder_that_is_a_link(self):
        others = self.path('others')
        os.rename(self.folder(), others)
        _winapi.CreateJunction(others, self.folder())
        self.addCleanup(os.rmdir, self.folder())
        before = content(self.lists[0])
        self.assertEqual(self.move(self.m)[1], [])
        self.assertEqual(content(self.lists[0]), before)


class Several(Case):
    """Three copies, with one track each."""

    def setUp(self):
        super().setUp()
        self.names = [self.make(self.wav(f'{n}.wav'), name=n, playlist=n).folder for n in 'abc']

    def test_each_has_its_own_tracks(self):
        a, b, c = self.names
        self.copies.delete(c)
        self.assertEqual([self.copies.tracks(n) for n in (a, b, c, 'nothing')],
                         [[(self.folder('a.mp3', of=a), self.path('a.wav'))], [(self.folder('b.mp3', of=b), self.path('b.wav'))], [], []])

    def test_only_one_still_waits_for_the_owner(self):
        for yes, state in ((True, 'unfinished'), (False, '')):
            self.copies.asks(self.names[1], yes)
            self.assertEqual({r['folder']: r['state'] for r in self.copies.rows()}, dict(zip(self.names, ('', state, ''))))

    def test_saved_reasons_follow_and_reset(self):
        a = self.names[0]
        one = dict(path=self.path('a.wav'), new=self.path('b.wav'), text='You kept the old one', mark='fake')
        self.copies.asks(a, False, [one])
        self.assertEqual(next(r['left'] for r in self.copies.rows() if r['folder'] == a), [one])
        with mock.patch.object(files, 'write') as write:
            self.copies.asks(a, False, [one])
        write.assert_not_called()

        # damaged entries in copies.json are skipped, valid ones stay
        raw = files.read(self.memory)
        entry = next(c for c in raw['copies'] if c['folder'] == a)
        entry['left'] = [one, 'bad', dict(path='', new='', text='x', mark='fake'), dict(path='x', new=1, text='y', mark='fake')]
        files.write(self.memory, json.dumps(raw))
        self.assertEqual(next(r['left'] for r in self.copies.rows() if r['folder'] == a), [one])

        # follow updates both path and new in left
        moved_a, moved_b = self.path('a2.wav'), self.path('b2.wav')
        self.copies.follow(self.path('a.wav'), moved_a)
        self.copies.follow(self.path('b.wav'), moved_b)
        self.assertEqual(next(r['left'] for r in self.copies.rows() if r['folder'] == a),
                         [dict(path=moved_a, new=moved_b, text='You kept the old one', mark='fake')])

        # a stopped run keeps the old reasons; a finished run clears them
        run = self.copies.start('a', 'a', copies.SMALL, [q.analyze(self.wav('a.wav'))], lambda r: '.mp3')
        run.stop()
        run.work()
        self.assertEqual(next(r['left'] for r in self.copies.rows() if r['folder'] == a),
                         [dict(path=moved_a, new=moved_b, text='You kept the old one', mark='fake')])
        self.make(self.wav('a.wav'), name='a', playlist='a')
        self.assertEqual(next(r['left'] for r in self.copies.rows() if r['folder'] == a), [])

    def test_rekordbox_forgot_a_deleted_one(self):
        a, b, c = self.names
        for n in (a, b):
            self.copies.delete(n)
        known = {self.folder('b.mp3', of=b): ['1']}, []
        left = [m for m in self.remembered() if m['folder'] != a]
        self.copies.without(*known)
        self.assertEqual(self.remembered(), left, 'b is still in rekordbox, and c is still there')
        with mock.patch.object(files, 'write') as write:
            self.copies.without(*known)
        write.assert_not_called()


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

    def test_get_ready_again_in_each_copy(self):
        self.look()
        for sound in (copies.SMALL, '320+'):
            self.assertEqual(self.api.get_ready('1', dict(sound=sound, player='CDJ-2000', into='copy')), '')
        settings.save(goals={'1': dict(sound='320+', player='', into='here')})      # and Change it was the last one
        self.db.execute("UPDATE djmdPlaylist SET Name = 'Night' WHERE ID = '1'")
        self.look()
        sounds = {'Friday (MP3 320)': copies.SMALL, 'Friday (CDJ-2000)': '320+'}
        self.assertEqual({c['folder'] for c in self.api.copies()}, set(sounds))
        for c in self.api.copies():
            offer = self.api.plan('1', c['goal'])
            self.assertEqual((offer['copy'], offer['goal']['sound'], offer['goal']['into']), (c['folder'], sounds[c['folder']], 'copy'))
            self.assertEqual(self.api.get_ready('1', offer['goal']), '')
            now = self.api.getting_ready()
            self.assertEqual((now['folder'], now['kind'], offer['kind']), (c['folder'], c['kind'], c['kind']))
        self.assertEqual(len(self.api.copies()), 2)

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

    def test_playlist_changed_since_the_copy(self):
        self.look()
        self.copy()
        state = lambda: [(c['state'], c.get('added'), c.get('removed')) for c in self.api.copies()]
        self.assertEqual(state(), [('', None, None)])
        self.import_it()
        self.db.execute("UPDATE djmdPlaylist SET Name = 'Friday Night' WHERE ID = '1'")
        self.api = Api()
        self.look()
        self.assertEqual(state(), [('', None, None)], 'reopening, importing and renaming change nothing')

        # reorder in rekordbox
        self.db.execute("UPDATE djmdSongPlaylist SET TrackNo = 10 WHERE ID = '1-1'")
        self.look()
        self.assertEqual(state(), [('changed', 0, 0)])

        # add a new track and remove one in rekordbox
        d = self.wav('d.wav')
        library.add(self.db, 'djmdContent', ID='13', FolderPath=d.replace('\\', '/'))
        library.add(self.db, 'djmdSongPlaylist', ID='1-5', PlaylistID='1', ContentID='13', TrackNo=5)
        self.db.execute("DELETE FROM djmdSongPlaylist WHERE ID = '1-1'")
        self.look()
        self.assertEqual(state(), [('changed', 1, 1)])

        # Start again clears the notice and only converts the new track
        converted = []
        real = convert.one
        with mock.patch.object(convert, 'one', lambda *job: (converted.append(os.path.basename(job[0])), real(*job))[1]):
            self.copy()
        self.assertEqual((state(), converted), ([('', None, None)], ['d.wav']))

        # follow updates of when a file is moved
        moved = self.wav('moved.wav')
        self.api._copies().follow(d, moved)
        self.db.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '13'", (moved.replace('\\', '/'),))
        self.look()
        self.assertEqual(state(), [('', None, None)])

        # a copy from an older version without of, and one whose playlist was deleted, stay as they are
        raw = files.read(self.memory)
        raw['copies'][0].pop('of', None)
        files.write(self.memory, json.dumps(raw))
        self.assertEqual(state(), [('', None, None)], 'without of')
        self.copy()
        self.db.execute("DELETE FROM djmdSongPlaylist WHERE PlaylistID = '1'")
        self.db.execute("DELETE FROM djmdPlaylist WHERE ID = '1'")
        self.look()
        self.assertEqual(state(), [('', None, None)], 'playlist deleted')
