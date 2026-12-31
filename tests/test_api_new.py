"""python -m unittest - the buttons for new tracks, without a network and without the real login."""
import os
import unittest
from unittest import mock

import settings
import soulseek
from api import Api
from check import players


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
        self.assertEqual([c[0] for c in self.finder.method_calls], ['good_enough', 'look'], 'first which versions the player takes')
        self.finder.look.assert_called_once_with('Kolm - Ninth Floor', 'C:/new', 'C:/share')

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

    def test_the_player_decides(self):
        for goal, flac in (({}, False), (dict(player='CDJ-2000NXS'), False), (dict(player='CDJ-3000'), True), (dict(player='XDJ-XZ'), True),
                               (dict(player='CDJ-2000NXS', goal=dict(player='CDJ-3000')), True)):       # the last one of a gig
            with mock.patch.object(settings, 'load', lambda: goal):
                self.api.look('Kolm')
                self.api.download(['x'])
            got, types = self.finder.good_enough.call_args.args
            self.assertEqual((got, '.flac' in types), (320, flac))
            refuse = self.finder.download.call_args.args[3]
            self.assertEqual(refuse(dict(problems=players.problems('FLAC', 'flac', 44100, 16))), not flac)

    def test_stop_ends_only_the_new_tracks(self):
        self.api.stop_finding()                     # nothing was looked for yet
        self.api.look('Kolm')
        self.api.stop_finding()
        self.api.stop_finding('new: kolm')
        self.assertEqual(self.finder.stop_new.call_args_list, [mock.call(''), mock.call('new: kolm')])
        self.finder.stop.assert_not_called()
        self.finder.stop_better.assert_not_called()

    def test_plays_only_what_it_downloaded(self):
        new = dict(path='new: kolm', state='found', new=__file__)
        self.finder.status.side_effect = lambda: dict(state='done', text='', new=[dict(versions=[dict(new), dict(new, new='C:/gone.mp3')])])
        self.api.look('Kolm')
        self.assertEqual([v['new'] for v in self.api.finding()['new'][0]['versions']], [__file__, ''])
        for path in ('C:/gone.mp3', '', 'C:/Windows/notepad.exe', __file__):
            self.api.play(path)
        os.startfile.assert_called_once_with(__file__)
