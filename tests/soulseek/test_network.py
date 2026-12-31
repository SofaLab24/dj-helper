"""python -m unittest - the login, what Soulseek says, the settings of the library, and taking back a download."""
import asyncio
import os
import socket
import tempfile
import unittest
from unittest import mock

from aioslsk.protocol.primitives import AttributeKey

from soulseek import login, network


class Login(unittest.TestCase):
    TARGET = 'DJ Helper test'

    def setUp(self):
        login.forget_login(self.TARGET)
        self.addCleanup(login.forget_login, self.TARGET)

    def test_save_load_forget(self):
        self.assertIsNone(login.load_login(self.TARGET))
        login.save_login('Žąsis', 'pass wörd 夜', self.TARGET)
        self.assertEqual(login.load_login(self.TARGET), ('Žąsis', 'pass wörd 夜'))
        login.save_login('b', 'new', self.TARGET)
        self.assertEqual(login.load_login(self.TARGET), ('b', 'new'))
        login.forget_login(self.TARGET)
        self.assertIsNone(login.load_login(self.TARGET))


class Messages(unittest.TestCase):
    def said(self, text, server=True):
        net = network.Network()
        net._client = mock.Mock()                   # still connected
        net._message(mock.Mock(message=mock.Mock(message=text, is_server_message=lambda: server)))
        return net.trouble()

    def test_banned_counts_as_lost_when_the_server_says_so(self):
        self.assertEqual(self.said('You have been banned for 30 minutes.'), 'lost')
        self.assertEqual(self.said('Welcome'), '')
        self.assertEqual(self.said('You are banned', server=False), '')


class Connecting(unittest.TestCase):
    def test_only_an_open_connection_can_be_lost(self):
        """Others look at it already while it logs in. They took it for a lost one, and that means a long pause."""
        net, client, seen = network.Network(), mock.Mock(session=None), []

        async def start():
            seen.append(net.trouble())

        async def log_in():
            seen.append(net.trouble())
            client.session = 'me'
        client.start, client.login = start, log_in
        with mock.patch('aioslsk.client.SoulSeekClient', return_value=client):
            asyncio.run(net.open('me', 'x', '', 'C:/new'))
        seen.append(net.trouble())
        client.session = None
        self.assertEqual([*seen, net.trouble()], ['', '', '', 'lost'])


class LibrarySettings(unittest.TestCase):
    def test_leaves_the_router_alone_and_never_reconnects_by_itself(self):
        with mock.patch.dict(os.environ, DEBUG='yes', NETWORK='x'):
            s = network.Network.settings('me', 'x', '', 'C:/new')
        self.assertFalse(s.network.upnp.enabled)
        self.assertFalse(s.network.server.reconnect.auto)
        self.assertEqual(s.shares.directories, [])

    def test_shares_only_the_folder_that_was_given(self):
        s = network.Network.settings('me', 'x', os.path.dirname(__file__), 'C:/new')
        self.assertEqual([(d.path, d.share_mode.value) for d in s.shares.directories], [(os.path.dirname(__file__), 'everyone')])

    def test_another_port_when_the_usual_one_is_taken(self):
        with socket.socket() as s:
            s.bind(('0.0.0.0', 0))
            taken = s.getsockname()[1]
            self.assertNotIn(network._free_port(taken), (0, taken))


class Answers(unittest.TestCase):
    def test_only_what_is_new_and_nothing_after_it_is_forgotten(self):
        def answer(who):
            data = mock.Mock(filename=who + '.mp3', filesize=5)
            data.get_attribute_map.return_value = {AttributeKey.BITRATE: 320, AttributeKey.DURATION: 60}
            return mock.Mock(username=who, shared_items=[data], has_free_slots=True, queue_size=2, avg_speed=3)
        net, request = network.Network(), mock.Mock(results=[answer('anna')])
        net._client = mock.Mock()
        self.assertEqual(net.answers(request), [('anna', 'anna.mp3', 5, 320, 60, True, 2, 3)])
        request.results.append(answer('ben'))
        self.assertEqual(([f.user for f in net.answers(request)], net.answers(request)), (['ben'], []))
        net._client.searches.remove_request.assert_not_called()
        net.forget(request)
        net._client.searches.remove_request.assert_called_once_with(request)


class TakingBack(unittest.TestCase):
    def test_waits_for_a_file_that_is_just_being_made(self):
        """Otherwise it would appear after we deleted it."""
        with tempfile.TemporaryDirectory() as folder:
            path, there = os.path.join(folder, 'x'), []
            t = mock.Mock(local_path=path)
            t.state.VALUE.name = 'DOWNLOADING'
            net = network.Network()
            net._client = mock.Mock()
            net._client.transfers.remove = mock.AsyncMock(side_effect=lambda t: there.append(os.path.exists(path)))

            async def both():
                asyncio.get_running_loop().call_later(.1, lambda: open(path, 'w').close())
                await net.drop(t)
            asyncio.run(both())
        self.assertEqual(there, [True])
