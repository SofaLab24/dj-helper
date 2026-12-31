"""python -m unittest - the buttons for new tracks, without a network and without the real login."""
import os
import tempfile
import unittest
from unittest import mock

import settings
import soulseek
from api import Api
from check import players
from tracks import LIBRARY


class Buttons(unittest.TestCase):
    """What the page calls, without a network and without the real login."""

    def setUp(self):
        self.login, self.finder = ('me', 'secret'), mock.Mock()
        self.finder.knows.return_value = False
        for target, name, value in ((soulseek, 'load_login', lambda: self.login), (soulseek, 'Finder', mock.Mock(return_value=self.finder)),
                                    (settings, 'new_files', lambda: 'C:/new'), (settings, 'load', lambda: dict(share='C:/share')),
                                    (os, 'startfile', mock.Mock())):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Api()

    def test_too_short(self):
        for text in ('', ' ', 'ab', 'a - b', '!!!!'):
            self.assertEqual(self.api.look(text), 'short', text)
        self.finder.look.assert_not_called()
        self.assertEqual(self.api.look('ab1'), '')

    def test_what_a_search_gets(self):
        self.assertEqual(self.api.look('  Kolm - Ninth Floor '), '')
        self.assertEqual([c[0] for c in self.finder.method_calls], ['look'])
        self.finder.look.assert_called_once_with('Kolm - Ninth Floor', 'C:/new', 'C:/share', False)
        self.api.look('Kolm', True)
        self.finder.look.assert_called_with('Kolm', 'C:/new', 'C:/share', True)

    def test_nothing_was_looked_for_yet(self):
        self.assertEqual(self.api.finding(), dict(state='idle', new=[]))

    def test_login_first(self):
        self.login = None
        self.assertEqual((self.api.look('Kolm'), self.api.download(['x'])), ('login', 'login'))
        self.finder.look.assert_not_called()
        self.finder.download.assert_not_called()

    def test_what_is_there_needs_no_login(self):
        self.api.look('Kolm')
        self.login, self.finder.knows.return_value = None, True
        self.assertEqual(self.api.look('Kolm'), '')

    def test_the_player_only_matters_for_an_mp3(self):
        """A lossless file gets converted. 32 kHz is too low for a CDJ-3000 as MP3."""
        for goal, no in ((dict(player='CDJ-2000'), False), (dict(player='CDJ-3000'), True), (dict(player='CDJ-2000', goal=dict(player='CDJ-3000')), True)):
            with mock.patch.object(settings, 'load', lambda: goal):
                self.api.download(['x'])
            refuse = self.finder.download.call_args.args[3]
            self.assertEqual(refuse(dict(claims='MP3 320', problems=players.problems('MP3', 'mp3', 32000))), no)
            self.assertFalse(refuse(dict(claims='FLAC lossless', problems=players.problems('FLAC', 'flac', 192000, 24))))

    def test_as_aiff_or_as_mp3(self):
        self.api.download(['x'])
        self.api.download(['x'], True)
        self.assertEqual([c.args[4] for c in self.finder.download.call_args_list], [False, True])

    def test_adding_says_what_it_becomes(self):
        self.finder.status.side_effect = lambda: dict(state='done', text='', new=[dict(versions=[dict(path='new: kolm', state='', new='')])])
        self.api.look('Kolm')
        self.api._list.folder, self.api._list.library, self.api._adding = LIBRARY, 'C:/master.db', mock.Mock()
        self.api.add('new: kolm', None)
        self.api.add('new: kolm', None, small=True)
        self.assertEqual([(c.args[0], c.args[4]) for c in self.finder.download.call_args_list], [(['new: kolm'], False), (['new: kolm'], True)])

    def test_what_a_download_became(self):
        with tempfile.TemporaryDirectory() as folder:
            new = [os.path.join(folder, n) for n in ('a.aiff', 'a.mp3', 'a.flac', 'gone.mp3')]
            for path in new[:3]:
                open(path, 'w').close()
            self.finder.status.side_effect = lambda: dict(state='done', text='', new=[dict(versions=[dict(path=p, new=p) for p in new])])
            self.api.look('Kolm')
            self.assertEqual([v['into'] for v in self.api.finding()['new'][0]['versions']], ['aiff', 'mp3', '', ''])

    def test_stop_ends_only_the_new_tracks(self):
        self.api.stop_finding()                     # nothing was looked for yet
        self.api.look('Kolm')
        self.api.stop_finding()
        self.api.stop_finding(['new: kolm'])
        self.assertEqual(self.finder.stop_new.call_args_list, [mock.call(None, ''), mock.call(['new: kolm'], '')])
        self.finder.stop.assert_not_called()
        self.finder.stop_better.assert_not_called()

    def test_stop_ends_what_is_added_first(self):
        """Otherwise a track could still go in while its download is stopped."""
        self.api.look('Kolm')
        self.api._adding = self.finder.adding
        with mock.patch.object(soulseek, 'forget_login'), mock.patch.object(settings, 'save'):
            self.api.stop_finding(['new: kolm'])
            self.api.stop_finding(None, 'Kolm')
            self.api.log_out()
        self.assertEqual([c for c in self.finder.mock_calls if 'stop' in c[0]],
                         [mock.call.adding.stop(['new: kolm']), mock.call.stop_new(['new: kolm'], ''), mock.call.stop_new(None, 'Kolm'), mock.call.adding.stop(), mock.call.stop()],
                         'what is added goes on when only a search ends')

    def test_what_it_says_while_something_is_added(self):
        self.finder.status.side_effect = lambda: dict(state=finder, text='from the finder', new=[dict(versions=[dict(path='a', new=''), dict(path='b', new='')])])
        self.api.look('Kolm')
        for finder, states, result in (('done', (), ('done', 'from the finder')), ('done', ('waiting',), ('working', '')), ('idle', ('coming',), ('working', '')),
                                       ('stopped', ('waiting', 'failed'), ('working', '')), ('done', ('failed',), ('problem', 'about failed')),
                                       ('working', ('failed',), ('working', 'from the finder')), ('pausing', ('coming',), ('pausing', 'from the finder')),
                                       ('login', ('waiting',), ('login', 'from the finder')), ('working', ('coming', 'rekordbox'), ('rekordbox', 'about rekordbox'))):
            adds = {path: dict(playlist='1', state=s, text=f'about {s}') for path, s in zip('ab', states)}
            with self.subTest(finder=finder, states=states), mock.patch.object(self.api._adding, 'status', lambda: adds):
                got = self.api.finding()
                self.assertEqual((got['state'], got['text']), result)
                self.assertEqual([v['adds'] for v in got['new'][0]['versions']], [adds.get('a'), adds.get('b')])

    def test_plays_only_what_it_downloaded(self):
        new = dict(path='new: kolm', state='found', new=__file__)
        self.finder.status.side_effect = lambda: dict(state='done', text='', new=[dict(versions=[dict(new), dict(new, new='C:/gone.mp3')])])
        self.api.look('Kolm')
        self.assertEqual([v['new'] for v in self.api.finding()['new'][0]['versions']], [__file__, ''])
        for path in ('C:/gone.mp3', '', 'C:/Windows/notepad.exe', __file__):
            self.api.play(path)
        os.startfile.assert_called_once_with(__file__)
