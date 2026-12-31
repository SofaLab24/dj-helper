"""python -m unittest - the picture of the sound, the Soulseek account, and that the app starts without loading everything."""
import base64
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from unittest import mock

import api
import settings
import soulseek
from api import Api
from check import players
from check import realquality as q
from library import rekordbox
from tests.sounds import NOISE, write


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
        self.api._find_better([], None, False)
        return self.finder.start.call_args.args[3]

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
