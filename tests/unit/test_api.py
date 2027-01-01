"""python -m unittest - which rekordbox library the app uses, and starting and stopping a check."""
import os
import tempfile
import threading
import unittest
from unittest import mock

import api
import files
import settings
from api import Api
from check import realquality as q
from library import rekordbox
from tracks import LIBRARY


class Checks(unittest.TestCase):
    """One check after the other. They only run when a test says so."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder, self.begun = os.path.join(tmp.name, 'Music'), []
        self.track = os.path.join(self.folder, 'House', 'a.mp3')
        os.makedirs(os.path.dirname(self.track))
        open(self.track, 'w').close()
        for target, name, value in ((settings, 'SETTINGS', os.path.join(tmp.name, 'app', 'settings.json')),
                                    (q, 'scan', lambda paths, stop: [q.result(p, q.OK) for p in paths]),
                                    (rekordbox, 'find', lambda: 'master.db'), (rekordbox, 'read', lambda path: ({self.track: ['1']}, [])),
                                    (threading, 'Thread', lambda target, daemon: mock.Mock(start=lambda: self.begun.append(target)))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Api()
        self.api._window = mock.Mock()

    def test_the_folder_that_was_picked(self):
        self.api._window.create_file_dialog.return_value = (self.folder + os.sep,)
        self.assertEqual(self.api.choose(), self.folder)
        self.begun.pop()()
        s = self.api.status(0)
        self.assertEqual((s['folder'], s['error'], [(r['path'], r['folder']) for r in s['results']]), (self.folder, '', [(self.track, 'House')]))

    def test_no_folder_was_picked(self):
        self.api._window.create_file_dialog.return_value = None
        self.assertIsNone(self.api.choose())
        self.assertEqual((self.begun, self.api.status(0)['state']), ([], 'idle'))

    def test_cancel(self):
        self.api.scan(self.folder)
        self.assertFalse(self.api.status(0)['stopped'])
        self.api.cancel()
        self.assertTrue(self.api.status(0)['stopped'])

    def test_a_new_one_stops_the_old_one(self):
        self.api.scan(self.folder)
        old = self.api._list
        self.assertEqual(self.api.library(), LIBRARY)
        self.assertTrue(old.stop.is_set())
        s = self.api.status(0)
        self.assertEqual((s['folder'], s['stopped']), (LIBRARY, False))

    def test_an_old_one_that_comes_to_the_library_too_late(self):
        self.api.library()
        old = self.api._list
        self.api.library()
        self.begun[0]()
        self.assertEqual((old.state, old.error, old.results), ('done', '', []))
        self.begun[1]()
        self.assertEqual([r['path'] for r in self.api.status(0)['results']], [self.track])


class StoppedEarly(unittest.TestCase):
    def test_playlists_are_known_even_when_stopped_while_reading_the_library(self):
        api = Api()
        lists = [dict(id='1', name='Friday', full='Friday', depth=0, folder=False, holds=['1'])]

        def read(path):
            api.cancel()
            return {'C:/gone.mp3': ['1']}, lists
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(settings, 'SETTINGS', os.path.join(tmp, 'settings.json')), \
                mock.patch.object(rekordbox, 'read', read), mock.patch.object(rekordbox, 'find', lambda: 'x'), \
                mock.patch.object(threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            api.library()
        self.assertEqual(api.status(0)['playlists'], lists)


class ChosenLibrary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.usual, self.other = (os.path.join(tmp.name, n) for n in ('master.db', 'other.db'))
        for path in (self.usual, self.other):
            open(path, 'w').close()
        for target, name, value in ((settings, 'SETTINGS', os.path.join(tmp.name, 'new folder', 'settings.json')),
                                    (rekordbox, 'find', lambda: self.usual), (rekordbox, 'read', lambda path: ({}, []))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Api()
        self.api._window = mock.Mock()

    def choose(self, path):
        self.api._window.create_file_dialog.return_value = path and (path,)
        return self.api.choose_library()

    def used(self):
        return Api().which_library()        # a new one, as after opening the app again

    def test_found_by_itself(self):
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_choice_is_remembered(self):
        self.assertEqual(self.choose(self.other), '')
        self.assertEqual(self.used(), dict(path=self.other, chosen=True))

    def test_where_the_dialog_opens(self):
        for usual, folder in ((self.usual, os.path.dirname(self.usual)), (None, os.path.dirname(rekordbox.ROOT))):
            with mock.patch.object(rekordbox, 'find', lambda: usual):
                self.choose(None)
            self.assertEqual(self.api._window.create_file_dialog.call_args.kwargs['directory'], folder)

    def test_choosing_the_usual_one_goes_back_to_automatic(self):
        self.choose(self.other)
        self.choose(self.usual)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_chosen_file_that_is_gone_is_ignored(self):
        self.choose(self.other)
        os.remove(self.other)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_other_settings_are_kept(self):
        settings.save(something=1)
        self.choose(self.other)
        self.assertEqual(settings.load(), dict(something=1, library=self.other))

    def test_cancel_and_unreadable_files_change_nothing(self):
        self.assertIsNone(self.choose(None))
        with mock.patch.object(rekordbox, 'read', side_effect=RuntimeError("can't read")):
            self.assertEqual(self.choose(self.other), "can't read")
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def gig(self, working, upgrades=False, same=False):
        self.api._gig = mock.Mock(**{'working.return_value': working, 'upgrades.return_value': upgrades, 'same.return_value': same, 'status.return_value': dict(state='almost')})
        self.api._gig.name = 'Friday'

    def look(self):
        """As the page does after a choice."""
        with mock.patch.object(threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            self.api.library()

    def asks(self):
        """A gig waits for an answer, and there is something to undo."""
        self.look()
        self.gig(False)
        self.api._list.changes['new.wav'] = [dict(old='old.wav', stamp=None, how='Replaced', lists=[], places=[], lost=[], added=False)]

    def left(self):
        self.look()
        return self.api.getting_ready()['state'], list(self.api._list.changes)

    def test_not_while_tracks_are_being_changed(self):
        for upgrades, reason in ((False, 'getting Friday ready'), (True, 'upgrading tracks')):
            self.gig(True, upgrades)
            self.assertIn(reason, self.choose(self.other))
        self.api._window.create_file_dialog.assert_not_called()
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_not_when_tracks_are_being_changed_since_the_dialog_opened(self):
        self.api._window.create_file_dialog.side_effect = lambda *_, **__: self.gig(True) or (self.other,)
        self.assertIn('getting Friday ready', self.api.choose_library())
        self.assertTrue(self.api._gig)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_questions_and_undo_of_the_old_library_are_gone(self):
        self.asks()
        self.assertEqual(self.choose(self.other), '')
        self.assertEqual(self.left(), ('idle', []))

    def test_the_same_library_again_changes_nothing(self):
        self.asks()
        self.assertEqual(self.choose(self.usual.upper()), '')
        self.assertEqual(self.left(), ('almost', ['new.wav']))

    def test_questions_stay_when_nothing_was_chosen(self):
        self.asks()
        self.assertIsNone(self.choose(None))
        self.assertEqual(self.left(), ('almost', ['new.wav']))
        with mock.patch.object(files, 'write', side_effect=OSError('disk full')):
            self.assertEqual(self.choose(self.other), 'disk full')
        self.assertEqual(self.left(), ('almost', ['new.wav']))

    def test_the_first_library_keeps_the_upgrade_of_a_folder(self):
        self.gig(True, upgrades=True)
        self.look()
        self.assertEqual((self.api._list.library, self.api._list.error), (self.usual, ''))
        self.assertTrue(self.api._gig)


class WentWrong(unittest.TestCase):
    def test_what_the_screen_says(self):
        for e, text in ((OSError(28, 'No space left on device'), 'The disk is full'), (OSError(0, '', 'x', 5), 'into this folder'),
                        (OSError(0, '', 'C:/x.mp3', 2), 'gone: C:/x.mp3'), (OSError(5, 'Strange'), 'Nothing was changed: Strange')):
            self.assertIn(text, files.went_wrong(e))


class CopyChanged(unittest.TestCase):
    def copies(self, of, tracks, state='', playlist='1', playlists=None):
        a = Api()
        a._list.playlists = [dict(id='1', tracks=tracks)] if playlists is None else playlists
        row = dict(folder='Friday (CDJ-2000)', playlist=playlist, kind='CDJ-2000', when=1, tracks=1, size=1, state=state, of=of)
        with mock.patch.object(a, '_copies', return_value=mock.Mock(rows=lambda: [dict(row)])):
            return a.copies()[0]

    def test_when_a_playlist_changed(self):
        for of, now, wanted in (
            ([r'D:\A.mp3', r'D:\B.mp3'], [r'd:\a.mp3', r'D:\b.mp3'], ('', None, None)),
            ([r'D:\A.mp3'], [r'D:\A.mp3', r'D:\B.mp3', r'D:\C.mp3'], ('changed', 2, 0)),
            ([r'D:\A.mp3', r'D:\B.mp3'], [r'D:\A.mp3'], ('changed', 0, 1)),
            ([r'D:\A.mp3', r'D:\B.mp3'], [r'D:\A.mp3', r'D:\C.mp3', r'D:\D.mp3'], ('changed', 2, 1)),
            ([r'D:\A.mp3', r'D:\B.mp3'], [r'D:\B.mp3', r'D:\A.mp3'], ('changed', 0, 0)),
            ([r'D:\A.mp3'], [r'D:\A.mp3', r'd:\a.mp3'], ('changed', 1, 0)),
            ([r'D:\A.mp3', r'D:\A.mp3'], [r'D:\A.mp3'], ('changed', 0, 1)),
            ([r'D:\A.mp3', r'D:\B.mp3', r'D:\A.mp3'], [r'D:\A.mp3', r'D:\A.mp3', r'D:\B.mp3'], ('changed', 0, 0)),
        ):
            c = self.copies(of, now)
            self.assertEqual((c['state'], c.get('added'), c.get('removed')), wanted, (of, now))
            self.assertNotIn('of', c)

    def test_when_it_stays_as_it_is(self):
        self.assertEqual(self.copies([], [r'D:\A.mp3'])['state'], '', 'old copy without of')
        self.assertEqual(self.copies([r'D:\A.mp3'], [], playlist='9')['state'], '', 'playlist was deleted')
        for state in ('working', 'unfinished'):
            self.assertEqual(self.copies([r'D:\A.mp3'], [r'D:\B.mp3'], state=state)['state'], state, 'comes first')
