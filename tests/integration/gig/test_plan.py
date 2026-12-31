"""python -m unittest - the plan for a playlist of a real library."""
import os
import threading
import unittest
from unittest import mock

import settings
import soulseek
from check import realquality as q
from tests.pretend.gig import NEW, RATE, Gig, goal


class Planning(Gig):
    def test_each_track_and_the_size(self):
        p = self.api.plan('1', goal())
        self.assertEqual({os.path.basename(t['path']): t['do'] for t in p['tracks']}, {'Good.wav': '', 'Song.wav': 'aiff', 'gone.mp3': 'find', 'Fake.flac': 'find'})
        rows = self.api._list.rows
        self.assertEqual(p['size'], os.path.getsize(self.good) + int(rows[self.song]['seconds'] * RATE * 3) + 360 * 176400 + int(rows[self.fake]['seconds'] * 176400))
        self.assertEqual((self.finder.asked, self.converted, os.path.exists(self.home)), ([], [], False))
        self.assertGreater(p['seconds'], 2 * soulseek.SEARCH_GAP)

    def test_mp3(self):
        p = self.api.plan('1', goal('MP3 320'))
        rows = self.api._list.rows
        self.assertEqual(p['size'], sum(int((rows[f]['seconds'] or 360) * 40000) for f in (self.good, self.song, self.gone, self.fake)))
        self.assertEqual([t['do'] for t in p['tracks']], ['mp3', 'mp3', 'find', 'find'])

    def test_twice_in_the_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = '11' WHERE ID = '1-3'")
        self.api.library()
        self.assertEqual([os.path.basename(t['path']) for t in self.api.plan('1', goal())['tracks']], ['Good.wav', 'Song.wav', 'Fake.flac'])

    def test_what_was_found_already(self):
        before = self.api.plan('1', goal())
        self.ready()
        p = self.api.plan('1', goal())
        self.assertEqual(before['seconds'] - p['seconds'], soulseek.SEARCH_GAP)
        with mock.patch.object(q, 'scan', side_effect=AssertionError('it read a file')):
            self.assertEqual(self.api.plan('1', goal()), p)

    def test_the_size_of_what_was_found_already(self):
        """It goes along as it is. When the file isn't what was checked, it has to be looked for again."""
        before = self.api.plan('1', goal(player=NEW))
        self.ready(player=NEW)
        new, checked = os.path.join(self.home, 'Better.flac'), self.api._checked.tracks()
        looked_for = int(self.api._list.rows[self.fake]['seconds'] * 176400)
        self.assertEqual(self.api.plan('1', goal(player=NEW))['size'], before['size'] - looked_for + os.path.getsize(new))
        known = checked.pop(new)
        self.assertEqual(self.api.plan('1', goal(player=NEW)), before, 'never checked')
        checked[new] = known
        os.utime(new, (1, 1))
        self.assertEqual(self.api.plan('1', goal(player=NEW)), before, 'changed since then')
        os.remove(new)
        self.assertEqual(self.api.plan('1', goal(player=NEW)), before, 'gone')

    def test_the_goal_is_remembered_when_it_starts(self):
        self.api.plan('1', goal('MP3 320'))
        self.assertEqual(self.api.plan('1')['goal'], goal(player=''), 'only looked at')
        self.ready(sound='MP3 320')
        self.ready('3', player=NEW)
        self.reopened()
        self.assertEqual([self.api.plan(p)['goal'] for p in '123'], [goal('MP3 320'), goal(player=NEW), goal(player=NEW)])

    def test_a_goal_that_can_not_be_remembered_does_not_stop_it(self):
        with mock.patch.object(settings, 'save', side_effect=OSError('in use')):
            self.assertEqual(self.ready('3')['state'], 'done')

    def test_without_a_login(self):
        self.login = None
        self.assertEqual(len(self.api.plan('1', goal())['tracks']), 4)
        self.assertEqual(self.api.get_ready('1', goal()), 'login')
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))
        self.assertEqual(self.ready('3')['state'], 'done', 'nothing has to be found')

    def test_not_while_the_library_is_being_changed(self):
        said = []
        with self.api._replacing:
            asked = threading.Thread(target=lambda: said.append(self.api.get_ready('1', goal())), daemon=True)
            asked.start()
            asked.join(5)
            self.assertEqual(said, ['DJ Helper is busy with your library. Try again in a moment'], 'it says so right away')
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))

    def test_skip_the_login(self):
        self.login = None
        self.assertEqual(self.api.get_ready('1', goal(), True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.names(), self.finder.asked), ('done', ['Good.wav', 'Song.aiff', 'Fake.aiff'], []))
        self.assertEqual(self.row(self.fake)['text'], 'Not searched, because you pressed Skip')

    def test_a_check_that_was_stopped(self):
        del self.api._list.rows[self.good]
        for answer in (self.api.plan('1', goal()), self.api.get_ready('1', goal())):
            self.assertIn('only checked in part', answer)


if __name__ == '__main__':
    unittest.main()
