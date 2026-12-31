"""python -m unittest - what is there when the app opens, and which tracks get checked again."""
import ast
import json
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock

import numpy as np

import api
import files
import settings
from api import Api
from check import checked
from check import realquality as q
from library import rekordbox
from tests.library import world as library
from tests.sounds import SR, write


class Case(unittest.TestCase):
    kind = 'slow'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, self.music, self.library = tmp.name, os.path.join(tmp.name, 'Music'), os.path.join(tmp.name, 'master.db')
        self.asked, self.verdict = [], q.OK         # which tracks were checked, and what comes out
        for target, name, value in ((settings, 'SETTINGS', os.path.join(tmp.name, 'app', 'settings.json')), (q, 'scan', self.scan),
                                    (rekordbox, 'find', lambda: self.library if os.path.exists(self.library) else None),
                                    (rekordbox, 'KEY', library.QUICK)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.a, self.b = (library.sound(os.path.join(self.music, n)) for n in ('a.wav', 'b.wav'))

    def scan(self, paths, stop=None):
        for p in paths:
            self.asked.append(os.path.basename(p))
            yield q.result(p, self.verdict)

    def make_library(self):
        db = library.make(self.library)
        library.add(db, 'djmdPlaylist', ID='1', Name='Friday', ParentID='root', Attribute=0, Seq=1)
        for p in (self.a, self.b):
            library.track(db, os.path.basename(p), p, '1')
        db.commit()
        db.close()

    def check(self, api=None, work=None):
        """Checks the folder and waits for it. -> the tracks that were really checked"""
        api, self.asked = api or Api(), []
        with mock.patch.object(threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            (work or (lambda: api.scan(self.music)))()
        self.status = api.status(0)
        self.assertEqual((self.status['state'], self.status['error']), ('done', ''))
        return sorted(self.asked)


class CheckedBefore(Case):
    def test_the_same_tracks_are_not_checked_again(self):
        self.assertEqual(self.check(), ['a.wav', 'b.wav'])
        first = self.status['results']
        self.assertEqual(self.check(), [])
        self.assertEqual(self.status['results'], first)

    def test_the_size_is_there_but_not_remembered(self):
        for _ in range(2):      # from the check, then from checked.json
            self.check()
            self.assertEqual([r['size'] for r in self.status['results']], [os.path.getsize(self.a), os.path.getsize(self.b)])
        for _, r in files.load(settings.beside('checked.json'))['tracks'].values():
            self.assertNotIn('size', r)

    def test_a_missing_file_has_no_size(self):
        self.make_library()
        os.remove(self.a)
        api = Api()
        self.check(api, api.library)
        self.assertEqual({r['name']: r['size'] for r in self.status['results']}, {'a.wav': 0, 'b.wav': os.path.getsize(self.b)})

    def test_new_and_changed_tracks_are_checked(self):
        self.check()
        library.sound(self.a, 3)
        library.sound(os.path.join(self.music, 'c.wav'))
        self.assertEqual(self.check(), ['a.wav', 'c.wav'])
        self.assertEqual(self.check(), [])

    def test_another_date_is_a_change_too(self):
        self.check()
        os.utime(self.a, (1, 1))
        self.assertEqual(self.check(), ['a.wav'])

    def test_again_in_the_same_window(self):
        api = Api()
        self.check(api)
        os.utime(self.a, (1, 1))
        self.assertEqual(self.check(api), ['a.wav'])

    def test_folder_and_library_share_what_they_know(self):
        self.make_library()
        self.check()
        api = Api()
        self.assertEqual(self.check(api, api.library), [])
        self.assertEqual([r['lists'] for r in self.status['results']], [['1'], ['1']])
        self.assertNotIn('folder', self.status['results'][0], 'that is only for a folder')

    def test_another_version_checks_everything(self):
        self.check()
        with mock.patch.object(checked, 'judges', lambda: 'newer'):
            self.assertEqual(self.check(), ['a.wav', 'b.wav'])
            self.assertEqual(self.check(), [])

    def test_everything_that_judges_a_track_counts(self):
        """The check itself, and every file of the app that it imports, also through another one."""
        src, found, new = os.path.dirname(os.path.dirname(q.__file__)), set(), {'check/realquality.py'}
        while new:
            name = new.pop()
            found.add(name)
            with open(os.path.join(src, name), encoding='utf-8') as f:
                nodes = list(ast.walk(ast.parse(f.read())))
            names = [a.name for n in nodes if isinstance(n, ast.Import) for a in n.names]
            for n in nodes:
                if isinstance(n, ast.ImportFrom):       # a dot is the folder of this file, and what comes from a folder can be a file in it
                    module = '.'.join(filter(None, [os.path.dirname(name) if n.level else '', n.module]))
                    names += [module, *(f'{module}.{a.name}' for a in n.names)]
            paths = {n.replace('.', '/') + '.py' for n in names}
            new |= {p for p in paths if os.path.isfile(os.path.join(src, p))} - found
        with mock.patch.object(files, 'stamp', lambda path: os.path.relpath(path, src).replace(os.sep, '/')):
            self.assertEqual(sorted(checked.judges()), sorted(found))

    def test_the_exe_and_the_code_are_the_version(self):
        self.assertNotIn(None, checked.judges())
        with mock.patch.object(sys, 'frozen', True, create=True), mock.patch.object(sys, 'executable', self.a):
            was = checked.judges()
            os.utime(self.a, (1, 1))
            self.assertNotEqual(checked.judges(), was)

    def test_unreadable_and_missing_tracks_are_tried_again(self):
        self.verdict = q.ERROR
        self.check()
        self.assertEqual(self.check(), ['a.wav', 'b.wav'])
        self.verdict = q.OK
        self.check()
        self.make_library()
        os.rename(self.a, self.a + 'x')
        api = Api()
        self.check(api, api.library)
        self.assertEqual({r['name']: r['verdict'] for r in self.status['results']}, {'a.wav': q.MISSING, 'b.wav': q.OK})

    def test_a_damaged_file_only_means_checking_again(self):
        self.check()
        with open(settings.beside('checked.json'), encoding='utf-8') as f:
            good = f.read()
        for bad in (good[:-40], '', '[]', '{}', '\0\0', json.dumps({**json.loads(good), 'tracks': 5})):
            with open(settings.beside('checked.json'), 'w', encoding='utf-8') as f:
                f.write(bad)
            self.assertEqual(self.check(), ['a.wav', 'b.wav'], bad)
            self.assertEqual(self.check(), [])

    def test_a_crash_while_saving_keeps_the_old_file(self):
        self.check()
        os.utime(self.a, (1, 1))
        with mock.patch.object(files.os, 'replace', side_effect=OSError('no power')):
            self.check()
        self.assertEqual(self.check(), ['a.wav'])

    def test_tracks_that_are_gone_are_forgotten(self):
        self.check()
        os.remove(self.a)
        os.utime(self.b, (1, 1))
        self.check()
        self.assertEqual(list(files.load(settings.beside('checked.json'))['tracks']), [self.b])

    def test_a_stopped_check_keeps_what_it_finished(self):
        def one(paths, stop):
            yield next(self.scan(paths))
        with mock.patch.object(q, 'scan', one):
            first = self.check()
        self.assertEqual(sorted(first + self.check()), ['a.wav', 'b.wav'])

    def test_closing_the_window_in_the_middle_keeps_it_too(self):
        api = Api()

        def closed(paths, stop):
            yield next(self.scan(paths))
            api._checked.save()
            self.kept = list(files.load(settings.beside('checked.json'))['tracks'])
        with mock.patch.object(q, 'scan', closed):
            first = self.check(api)
        self.assertEqual([os.path.basename(p) for p in self.kept], first)

    def test_a_second_check_while_the_first_one_stops(self):
        """The first one still has a track in work when the second one starts, and ends after it."""
        other = library.sound(os.path.join(self.tmp, 'Other', 'c.wav'))
        api, working, go_on, threads, start = Api(), threading.Event(), threading.Event(), [], threading.Thread

        def slow(paths, stop):
            if any(p == other for p in paths):
                return (yield from self.scan(paths))
            yield next(self.scan(paths))
            working.set()
            go_on.wait(10)
            yield from self.scan(paths[1:])

        def thread(target, daemon):
            threads.append(start(target=target, daemon=daemon))
            return threads[-1]
        with mock.patch.object(q, 'scan', slow), mock.patch.object(threading, 'Thread', thread):
            api.scan(self.music)
            self.assertTrue(working.wait(10))
            api.scan(os.path.dirname(other))
            threads[1].join(10)
            go_on.set()
            threads[0].join(10)
        self.assertEqual([r['name'] for r in api.status(0)['results']], ['c.wav'])
        self.assertEqual({os.path.basename(p) for p in files.load(settings.beside('checked.json'))['tracks']}, {'a.wav', 'b.wav', 'c.wav'})
        self.assertEqual(self.check(), [])

    def test_every_fact_is_the_same_as_from_a_full_check(self):
        noise = (np.random.default_rng(1).standard_normal((2, SR * 8)) * .08).astype('f4')
        for name, *how in (('real.flac', 'flac', noise), ('small.mp3', 'libmp3lame', noise, 128), ('high.flac', 'flac', noise, 0, 96000),
                           ('claims.mp3', 'libmp3lame', noise * 1e-3, 320), ('low.mp3', 'libmp3lame', noise, 64, 22050)):
            write(os.path.join(self.music, name), *how, artist='Žąsis', title='"Ąžuolas"')
        with open(os.path.join(self.music, 'broken.mp3'), 'wb') as f:
            f.write(b'nothing')

        def scan(paths, stop):
            for p in paths:
                self.asked.append(os.path.basename(p))
                yield q.analyze(p)
        with mock.patch.object(q, 'scan', scan):
            self.assertEqual(len(self.check()), 8)
            full = {r['name']: r for r in self.status['results']}
            self.assertEqual(self.check(), ['broken.mp3'])
        again = {r['name']: r for r in self.status['results']}
        self.assertEqual({n for n, r in full.items() if r['verdict'] == q.ERROR}, {'broken.mp3'})
        self.assertTrue(full['high.flac']['problems'])
        self.assertEqual(again, full)
        for name, r in full.items():
            self.assertEqual({k: type(v) for k, v in again[name].items()}, {k: type(v) for k, v in r.items()}, name)


class Said(Case):
    """What the owner said about a track."""

    def test_it_is_still_there_after_the_app_was_closed(self):
        now = checked.Checked()
        now.say(self.a, 'good')
        now.say(self.b, 'fake')
        for one in (now, checked.Checked()):
            self.assertEqual([one.said(p) for p in (self.a, self.b, self.a.upper(), self.a + 'x')], ['good', 'fake', 'good', ''])
        now.say(self.a, '')
        self.assertEqual([one.said(self.a) for one in (now, checked.Checked())], ['', ''])
        self.assertEqual(list(files.load(settings.beside('said.json'))), [os.path.normcase(self.b)])

    def test_another_version_of_the_app_keeps_it(self):
        self.check()
        Api()._checked.say(self.a, 'good')
        with mock.patch.object(checked, 'judges', lambda: 'newer'):
            self.assertEqual(self.check(), ['a.wav', 'b.wav'])
        self.assertEqual([r['said'] for r in self.status['results']], ['good', ''])

    def test_a_changed_file_is_asked_about_again(self):
        now = checked.Checked()
        now.say(self.a, 'good')
        library.sound(self.a, 3)
        self.assertEqual([one.said(self.a) for one in (now, checked.Checked())], ['', ''])
        now.say(self.a, 'fake')
        os.remove(self.a)
        self.assertEqual(now.said(self.a), '')

    def test_a_file_that_is_gone_has_no_answer(self):
        now = checked.Checked()
        now.say(self.a + 'x', 'good')
        self.assertEqual(now.said(self.a + 'x'), '')

    def test_it_goes_along_when_the_file_is_moved(self):
        now, new = checked.Checked(), os.path.join(self.tmp, 'new.wav')
        now.say(self.a, 'good')
        os.rename(self.a, new)
        now.follow(self.a, new)
        now.follow(self.b, self.b + 'x')
        self.assertEqual([one.said(new) for one in (now, checked.Checked())], ['good', 'good'])
        self.assertEqual(list(files.load(settings.beside('said.json'))), [os.path.normcase(new)])

    def test_another_name_in_capitals_is_the_same_file(self):
        now = checked.Checked()
        now.say(self.a, 'good')
        now.follow(self.a, self.a.upper())
        self.assertEqual([one.said(self.a) for one in (now, checked.Checked())], ['good', 'good'])

    def test_the_results_of_the_checks_are_without_it(self):
        api = Api()
        api._checked.say(self.a, 'fake')
        self.check(api)
        self.assertEqual([r['said'] for r in self.status['results']], ['fake', ''])
        self.assertEqual(api._checked.result(self.a)['said'], 'fake')
        os.utime(self.b, (1, 1))
        api._checked.say(self.b, 'good')
        self.assertEqual(api._checked.result(self.b)['said'], 'good')
        api._checked.save()
        self.assertEqual([r['said'] for _, r in files.load(settings.beside('checked.json'))['tracks'].values()], ['', ''])

    def test_a_damaged_file_has_no_answers(self):
        now = files.stamp(self.a)
        for bad in ('', '[]', '\0', *(json.dumps({os.path.normcase(self.a): was}) for was in (5, None, [], [now], [now, 'great'], [now, ''], [now, ['good']], 'good', {}))):
            files.write(settings.beside('said.json'), bad)
            one = checked.Checked()
            self.assertEqual(one.said(self.a), '', bad)
            one.say(self.a, 'good')
            self.assertEqual(checked.Checked().said(self.a), 'good', bad)

    def test_when_it_can_not_be_saved_it_counts_until_the_app_is_closed(self):
        now = checked.Checked()
        with mock.patch.object(files.os, 'replace', side_effect=OSError('the disk is full')):
            now.say(self.a, 'good')
        self.assertEqual((now.said(self.a), checked.Checked().said(self.a)), ('good', ''))


class Opening(Case):
    def open(self, *dropped):
        api = Api()
        with mock.patch.object(threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            api._open(*dropped)
        return api.status(0)

    def test_with_a_library(self):
        self.make_library()
        s = self.open()
        self.assertEqual((s['state'], s['folder'], len(s['results']), s['playlists'][0]['name']), ('done', 'your rekordbox library', 2, 'Friday'))

    def test_with_a_folder_on_the_exe(self):
        self.make_library()
        self.assertEqual(self.open(self.music)['folder'], self.music)

    def test_with_something_else_on_the_exe(self):
        self.make_library()
        self.assertEqual(self.open(self.a)['folder'], 'your rekordbox library')

    def test_without_a_library(self):
        self.assertEqual(self.open()['state'], 'idle')

    def test_with_a_library_that_cannot_be_read(self):
        with open(self.library, 'w') as f:
            f.write('something else')
        s = self.open()
        self.assertEqual((s['state'], s['results']), ('done', []))
        self.assertIn("can't read this rekordbox library", s['error'])
