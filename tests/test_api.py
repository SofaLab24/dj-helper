"""python -m unittest - which rekordbox library the app uses, starting and stopping a check, the picture of the sound, what is in a
saved list, and the Soulseek account."""
import base64
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib
from unittest import mock

import api
import files
import settings
import soulseek
from api import Api
from check import players
from check import realquality as q
from library import rekordbox
from tests.sounds import NOISE, write
from tracks import LIBRARY


class SavedListName(unittest.TestCase):
    def test_names_windows_accepts(self):
        for name, file in (('Friday below 320k', 'Friday below 320k.txt'),
                           ('Gigs / Friday fake', 'Gigs - Friday fake.txt'),
                           ('What? 10:30 <b>"AC\\DC"</b>|* fake', 'What- 10-30 -b--AC-DC---b--- fake.txt'),
                           ('Two\nlines\tfake', 'Two-lines-fake.txt'),
                           (' ..Later... ', 'Later.txt'),
                           ('Šokiai 夜 fake', 'Šokiai 夜 fake.txt')):
            self.assertEqual(api.file_name(name), file)

    def test_long_name_keeps_the_quality(self):
        self.assertEqual(api.file_name('x' * 200 + 'Friday below 320k'), 'x' * 83 + 'Friday below 320k.txt')

    def test_is_suggested_when_saving(self):
        api = Api()
        api._window = mock.Mock()
        api._window.create_file_dialog.return_value = None
        self.assertIsNone(api.export('Gigs / Friday below 320k', []))
        self.assertEqual(api._window.create_file_dialog.call_args.kwargs['save_filename'], 'Gigs - Friday below 320k.txt')


class SavedList(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'list.txt')
        patch = mock.patch.object(os, 'startfile')
        self.opened = patch.start()
        self.addCleanup(patch.stop)
        self.api = Api()
        self.api._list.results = [q.result(f'C:/{n}.mp3', q.OK) for n in ('b', 'Žąsis', 'a', 'B', 'c')]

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


class PictureOfTheSound(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.broken = (os.path.join(tmp.name, n) for n in ('a.wav', 'broken.wav'))
        write(self.path, 'pcm_s16le', NOISE)
        with open(self.broken, 'w') as f:
            f.write('no sound')
        self.api = Api()

    def test_a_png_that_every_browser_can_read(self):
        self.api._list.paths.add(self.path)
        kind, _, data = self.api.spectrogram(self.path).partition(',')
        data, chunks = base64.b64decode(data), []
        self.assertEqual((kind, data[:8]), ('data:image/png;base64', b'\x89PNG\r\n\x1a\n'))
        data = data[8:]
        while data:
            end = 8 + struct.unpack('>I', data[:4])[0]
            self.assertEqual(data[end:end + 4], struct.pack('>I', zlib.crc32(data[4:end])), f'the checksum of {data[4:8]}')
            chunks.append((data[4:8], data[8:end]))
            data = data[end + 4:]
        self.assertEqual([name for name, _ in chunks], [b'IHDR', b'IDAT', b'IEND'])
        self.assertEqual(struct.unpack('>IIBBBBB', chunks[0][1]), (640, 336, 8, 0, 0, 0, 0), '8 bits of grey')
        self.assertEqual(chunks[2][1], b'')
        rows = b''.join(b'\0' + row.tobytes() for row in q.spectrogram(self.path, 640, 336))
        self.assertTrue(zlib.decompress(chunks[1][1]) == rows, 'another picture')      # without printing all of it

    def test_none_for_other_files_and_broken_ones(self):
        self.assertIsNone(self.api.spectrogram(self.path), 'not in the list')
        self.api._list.paths.add(self.broken)
        self.assertIsNone(self.api.spectrogram(self.broken))


class OnThisPC(unittest.TestCase):
    def test_a_damaged_file_only_crashes_another_process(self):
        self.assertNotIn(api.apart(os.getpid), (None, os.getpid()))
        self.assertEqual(api.apart(max, 3, 7), 7)

    def test_the_players_and_rekordbox(self):
        with mock.patch.object(os, 'startfile') as opened:
            for program in ('', 'C:/rekordbox.exe'):
                with mock.patch.object(rekordbox, 'program', lambda: program):
                    self.assertEqual(Api().choices(), dict(players=list(players.PLAYERS), rekordbox=program != ''))
                    Api().open_rekordbox()
        opened.assert_called_once_with('C:/rekordbox.exe')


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

    def gig(self, working, upgrades=False):
        self.api._gig = mock.Mock(**{'working.return_value': working, 'upgrades.return_value': upgrades, 'status.return_value': dict(state='almost')})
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


class Account(unittest.TestCase):
    """What has to do with Soulseek, without a network and without the real login."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, self.login = tmp.name, ('me', 'secret pass')
        self.finder = mock.Mock()
        self.finder.status.return_value = dict(state='idle', text='', new=[])
        for target, name, value in ((settings, 'SETTINGS', os.path.join(tmp.name, 'settings.json')),
                                    (soulseek, 'Finder', mock.Mock(return_value=self.finder)),
                                    (soulseek, 'load_login', lambda: self.login),
                                    (soulseek, 'save_login', mock.Mock()), (soulseek, 'forget_login', mock.Mock()),
                                    (os, 'startfile', mock.Mock()), (api, 'subprocess', mock.Mock())):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Api()
        self.api._window = mock.Mock()

    def shared(self):
        """What a search gives to others."""
        self.api._find_better([], (), None, False)
        return self.finder.start.call_args.args[4]

    def test_play_and_show_only_known_files(self):
        self.api.play('C:/new/good.mp3')                # nothing was looked for yet
        self.api._list.paths.add('C:/good.mp3')
        self.api._gig = mock.Mock(status=lambda: dict(tracks=[dict(new=''), dict(new='C:/new/good.mp3')]))
        for path in ('C:/new/other.mp3', '', 'C:/Windows/notepad.exe'):
            self.api.play(path)
            self.api.reveal(path)
        os.startfile.assert_not_called()
        api.subprocess.Popen.assert_not_called()
        self.api.play('C:/new/good.mp3')
        self.api.reveal('C:/new/good.mp3')
        self.api.play('C:/good.mp3')
        self.assertEqual([c.args[0] for c in os.startfile.call_args_list], ['C:/new/good.mp3', 'C:/good.mp3'])
        api.subprocess.Popen.assert_called_once()

    def test_shares_nothing_until_a_folder_is_chosen(self):
        self.assertEqual(self.shared(), '')
        self.api._window.create_file_dialog.return_value = None
        self.api.choose_share()
        self.assertEqual(self.api.account(), dict(name='me', share=''))
        self.api._window.create_file_dialog.return_value = (self.tmp,)
        self.api.choose_share()
        self.assertEqual(self.shared(), self.tmp)
        self.api.share_nothing()
        self.assertEqual(self.api.account()['share'], '')

    def test_password_goes_nowhere_else(self):
        settings.save(player='CDJ-3000')
        self.assertEqual(self.api.log_in(' me ', 'secret pass'), '')
        soulseek.save_login.assert_called_once_with('me', 'secret pass')
        with open(settings.SETTINGS) as f:
            self.assertNotIn('secret', f.read())
        self.assertNotIn('secret pass', self.api.account().values())
        soulseek.save_login.side_effect = OSError('secret pass')
        self.assertNotIn('secret', self.api.log_in('me', 'secret pass'))

    def test_empty_name_or_password(self):
        for name, password in (('', 'x'), ('  ', 'x'), ('me', '')):
            self.assertTrue(self.api.log_in(name, password))
        soulseek.save_login.assert_not_called()

    def test_log_out_stops_first_and_forgets_the_login_and_the_folder(self):
        settings.save(share=self.tmp, player='CDJ-3000')
        self.api._soulseek()
        order = mock.Mock()
        order.attach_mock(self.finder.stop, 'stop')
        order.attach_mock(soulseek.forget_login, 'forget')
        self.api.log_out()
        self.assertEqual([c[0] for c in order.mock_calls], ['stop', 'forget'])
        self.assertEqual(settings.load(), dict(share='', player='CDJ-3000'))

    def test_the_real_folders(self):
        with mock.patch.object(settings.winreg, 'QueryValueEx', return_value=(self.tmp, 1)) as asked:
            self.assertEqual((settings.new_files(), settings.old_files()), (os.path.join(self.tmp, 'DJ Helper'),) * 2)
        self.assertEqual([c[0][1] for c in asked.call_args_list], ['My Music', '{374DE290-123F-4565-9164-39C4925E467B}'])
        with mock.patch.object(settings.winreg, 'QueryValueEx', side_effect=FileNotFoundError):
            self.assertEqual((settings.new_files(), settings.old_files()), tuple(os.path.join(os.path.expanduser('~'), n, 'DJ Helper') for n in ('Music', 'Downloads')))

    def test_opening_the_app_does_not_load_soulseek(self):
        code = "import sys, app; app.Api(); sys.exit('soulseek' in sys.modules or 'aioslsk' in sys.modules)"
        subprocess.run([sys.executable, '-c', code], cwd=os.path.dirname(api.__file__), check=True)


class WentWrong(unittest.TestCase):
    def test_what_the_screen_says(self):
        for e, text in ((OSError(28, 'No space left on device'), 'The disk is full'), (OSError(0, '', 'x', 5), 'into this folder'),
                        (OSError(0, '', 'C:/x.mp3', 2), 'gone: C:/x.mp3'), (OSError(5, 'Strange'), 'Nothing was changed: Strange')):
            self.assertIn(text, files.went_wrong(e))
