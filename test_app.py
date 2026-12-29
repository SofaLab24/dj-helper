"""python -m unittest - what the app remembers, which rekordbox library it uses and what is in a saved list."""
import os
import tempfile
import unittest
from unittest import mock

import app


class Remembered(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(app, 'SETTINGS', os.path.join(tmp.name, 'settings.json'))
        patch.start()
        self.addCleanup(patch.stop)

    def test_nothing_at_first(self):
        self.assertEqual(app.Api().settings(), {})

    def test_choice_is_still_there_next_time(self):
        app.Api().remember('below', 320)
        self.assertEqual(app.Api().settings(), dict(below=320))

    def test_player_is_still_there_next_time(self):
        app.Api().remember('player', 'CDJ-2000NXS')
        self.assertEqual(app.Api().settings(), dict(player='CDJ-2000NXS'))

    def test_other_names_are_refused(self):
        app.Api().remember('library', 'C:/other.db')
        self.assertEqual(app.load_settings(), {})

    def test_other_settings_are_kept_and_not_shown_to_the_page(self):
        app.save_settings(library='C:/other.db')
        app.Api().remember('below', 192)
        self.assertEqual(app.load_settings(), dict(library='C:/other.db', below=192))
        self.assertEqual(app.Api().settings(), dict(below=192))


class SavedListName(unittest.TestCase):
    def test_names_windows_accepts(self):
        for name, file in (('Friday below 320k', 'Friday below 320k.txt'),
                           ('Gigs / Friday fake', 'Gigs - Friday fake.txt'),
                           ('What? 10:30 <b>"AC\\DC"</b>|* fake', 'What- 10-30 -b--AC-DC---b--- fake.txt'),
                           ('Two\nlines\tfake', 'Two-lines-fake.txt'),
                           (' ..Later... ', 'Later.txt'),
                           ('Šokiai 夜 fake', 'Šokiai 夜 fake.txt')):
            self.assertEqual(app.file_name(name), file)

    def test_long_name_keeps_the_quality(self):
        name = app.file_name('Gigs / ' * 50 + 'Friday below 320k')
        self.assertLess(len(name), 110)
        self.assertTrue(name.endswith('Friday below 320k.txt'))

    def test_is_suggested_when_saving(self):
        api = app.Api()
        api._window = mock.Mock()
        api._window.create_file_dialog.return_value = None
        self.assertIsNone(api.export('Gigs / Friday below 320k', []))
        self.assertEqual(api._window.create_file_dialog.call_args.kwargs['save_filename'], 'Gigs - Friday below 320k.txt')


class SavedList(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'list.txt')
        patch = mock.patch.object(app.os, 'startfile')
        self.opened = patch.start()
        self.addCleanup(patch.stop)
        self.api = app.Api()
        self.api._results = [app.q.result(f'C:/{n}.mp3', app.q.OK) for n in ('b', 'Žąsis', 'a', 'B', 'c')]

    def save(self, *names, path=None):
        self.api._window = mock.Mock()
        self.api._window.create_file_dialog.return_value = (path or self.path,)
        return self.api.export('Friday', [f'C:/{n}.mp3' for n in names])

    def saved(self):
        with open(self.path, 'rb') as f:
            return f.read().decode('utf-8')

    def test_a_line_per_track_in_the_order_on_screen(self):
        self.assertEqual(self.save('Žąsis', 'b', 'a'), f'3 tracks saved to {self.path}')
        self.assertEqual(self.saved(), 'Žąsis\r\nb\r\na\r\n')

    def test_each_name_once(self):
        self.assertEqual(self.save('b', 'B'), f'1 track saved to {self.path}')
        self.assertEqual(self.saved(), 'b\r\n')

    def test_only_tracks_from_the_scan(self):
        self.save('a', 'something else')
        self.assertEqual(self.saved(), 'a\r\n')

    def test_opens_by_itself(self):
        self.save('a')
        self.opened.assert_called_once_with(self.path)

    def test_saved_even_when_it_does_not_open(self):
        self.opened.side_effect = OSError('no app for this')
        self.assertEqual(self.save('a'), f'1 track saved to {self.path}')

    def test_always_a_text_file(self):
        self.save('a', path=self.path[:-4])
        self.assertEqual(self.saved(), 'a\r\n')
        self.opened.assert_called_once_with(self.path)

    def test_cannot_save(self):
        self.assertIn('Could not save', self.save('a', path=os.path.join(self.path, 'no such folder', 'x.txt')))
        self.opened.assert_not_called()


class StoppedEarly(unittest.TestCase):
    def test_playlists_are_known_even_when_stopped_while_reading_the_library(self):
        api = app.Api()
        lists = [dict(id='1', name='Friday', full='Friday', depth=0, folder=False, holds=['1'])]

        def read(path):
            api.cancel()
            return {'C:/gone.mp3': ['1']}, lists
        with mock.patch.object(app.rekordbox, 'read', read), mock.patch.object(app.rekordbox, 'find', lambda: 'x'), \
                mock.patch.object(app.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            api.library()
        self.assertEqual(api.status(0)['playlists'], lists)


class ChosenLibrary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.usual, self.other = (os.path.join(tmp.name, n) for n in ('master.db', 'other.db'))
        for path in (self.usual, self.other):
            open(path, 'w').close()
        for target, name, value in ((app, 'SETTINGS', os.path.join(tmp.name, 'new folder', 'settings.json')),
                                    (app.rekordbox, 'find', lambda: self.usual), (app.rekordbox, 'read', lambda path: ({}, []))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = app.Api()
        self.api._window = mock.Mock()

    def choose(self, path):
        self.api._window.create_file_dialog.return_value = path and (path,)
        return self.api.choose_library()

    def used(self):
        return app.Api().which_library()        # a new one, as after opening the app again

    def test_found_by_itself(self):
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_choice_is_remembered(self):
        self.assertEqual(self.choose(self.other), '')
        self.assertEqual(self.used(), dict(path=self.other, chosen=True))

    def test_choosing_the_usual_one_goes_back_to_automatic(self):
        self.choose(self.other)
        self.choose(self.usual)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_chosen_file_that_is_gone_is_ignored(self):
        self.choose(self.other)
        os.remove(self.other)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_other_settings_are_kept(self):
        app.save_settings(something=1)
        self.choose(self.other)
        self.assertEqual(app.load_settings(), dict(something=1, library=self.other))

    def test_cancel_and_unreadable_files_change_nothing(self):
        self.assertIsNone(self.choose(None))
        with mock.patch.object(app.rekordbox, 'read', side_effect=RuntimeError("can't read")):
            self.assertEqual(self.choose(self.other), "can't read")
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))


if __name__ == '__main__':
    unittest.main()
