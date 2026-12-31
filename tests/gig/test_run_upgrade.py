"""python -m unittest - an upgrade of single tracks."""
import os
import subprocess
import threading
import unittest
from unittest import mock

import api
import files
import settings
import soulseek
from check import realquality as q
from library import replace
from tests.gig.test_one_playlist import CDJ, content
from tests.gig.world import NEW, Gig, goal


class Upgrade(Gig):
    """One press: a better version is found, checked and put into every playlist that has the old one."""

    def up(self, *paths, place=None):
        self.assertEqual(self.api.upgrade(list(paths) or [self.fake], place), '')
        return self.api.getting_ready()

    def before(self):
        return [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'], ['Song.wav', 'Fake.flac'], ['Good.wav', 'Song.wav']]

    def flac(self):
        """The owner has a player that takes it."""
        settings.save(player=NEW)

    def test_one_track(self):
        self.flac()
        music = content(self.fake)
        s = self.up(place='1')
        self.assertEqual((s['state'], s['done'], s['total'], s['playlist'], s['text']), ('done', 1, 1, '1', ''))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.wav', 'gone.mp3', 'Better.flac'], ['Song.wav', 'Better.flac'], ['Good.wav', 'Song.wav']])
        self.right()
        self.assertEqual((content(self.fake), self.converted, self.api.copies()), (music, [], []))
        change, = self.api.changed(0)
        old, new = change['rows']
        self.assertEqual((change['old'], old['away'], new['path'], new['became'], new['undo'], new['was']),
                         (self.fake, True, os.path.join(self.music, 'Better.flac'), 'Replaced', [['1', '2']], dict(name='Fake.flac', state='fake', path=self.fake)))
        self.assertEqual((new['state'], new['bars'], self.api.changed(1)), ('good', '3', []))
        self.assertEqual(settings.load(), dict(player=NEW), 'the goal of the last gig stays')

    def test_undo(self):
        self.flac()
        self.up()
        gone, old = self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual((gone['away'], old['path'], old['back'], self.orders(), os.listdir(self.home)), (True, self.fake, True, self.before(), ['Better.flac']))
        self.right()
        self.finder.asked.clear()
        self.up()
        self.assertEqual((self.order('2'), self.finder.asked), (['Song.wav', 'Better.flac'], []), 'the same file again')

    def test_only_what_is_bad(self):
        self.up(self.good, self.song, self.gone, self.fake, 'C:/Windows/notepad.exe')
        self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac'])
        self.assertEqual(self.api.upgrade([self.good], None), '')

    def test_nothing_is_converted(self):
        """The player takes no FLAC, so the better FLAC is no better."""
        settings.save(player=CDJ)
        self.up()
        self.assertEqual((self.orders(), self.finder.types, self.row(self.fake)['state']), (self.before(), soulseek.TYPES, 'ready'))
        self.assertIn('Nobody has a better one', self.row(self.fake)['text'])
        self.somebody('Fake.flac', 'Plain.wav', 'pcm_s16le')
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Plain.wav'])

    def worth_320(self):
        self.api._list.rows[self.fake].update(verdict=q.FAKE, level=320, claims='WAV lossless')

    def test_a_fake_that_sounds_like_a_320_only_gets_a_lossless_one(self):
        self.finder.files.clear()
        self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320)
        self.worth_320()
        self.up()
        self.assertEqual((self.orders(), self.row(self.fake)['text'][:23]), (self.before(), 'Nobody has a better one'))
        self.somebody('Fake.flac', 'Real.wav', 'pcm_s16le')
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Real.wav'])

    def test_another_fake_takes_a_320(self):
        self.finder.files.clear()
        self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320)
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Honest.mp3'])

    def test_what_the_owner_calls_fake_only_gets_a_lossless_one_when_it_sounds_like_a_320(self):
        for level, picky in ((320, {self.fake}), (256, set())):
            self.api._list.rows[self.fake].update(verdict=q.CHECK, level=level, claims='WAV lossless', said='fake')
            self.api.upgrade([self.fake], None)
            self.assertEqual(self.finder.picky, picky, level)
            self.api._gig = None

    def test_an_earlier_320_is_not_lossless_either(self):
        self.finder.files.clear()
        self.up()
        self.api._memory().keep(self.fake, 'found', self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320))
        self.worth_320()
        self.up()
        self.assertEqual(self.orders(), self.before())

    def test_more_can_join(self):
        self.flac()
        self.somebody('gone.mp3', 'There.mp3', 'libmp3lame', kbps=320)
        said = []

        def meanwhile():
            if not said:
                said.append(None)
                said.append(self.api.upgrade([self.gone], None))
                said.append(self.api.upgrade([self.fake], None))
                said.append([(os.path.basename(t['path']), t['state']) for t in self.api.getting_ready()['tracks']])
        self.finder.meanwhile = meanwhile
        s = self.up()
        self.assertEqual(said[1:], ['', '', [('Fake.flac', 'waiting'), ('gone.mp3', 'waiting')]], 'the same one twice is once')
        self.assertEqual((self.finder.asked, s['state'], self.waits()), (['Fake.flac', 'gone.mp3'], 'almost', {'gone.mp3': 'new'}))
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_a_question_stays_while_another_one_is_looked_for(self):
        self.flac()
        self.other = True
        self.up()
        self.up(self.gone)
        self.assertEqual((self.waits(), len(self.api.getting_ready()['tracks'])), ({'Fake.flac': 'new'}, 2))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.order('2'), self.api.getting_ready()['state']), (['Song.wav', 'Better.flac'], 'done'))

    def test_a_found_one_goes_in_while_the_others_are_looked_for(self):
        self.flac()
        orders = []
        self.finder.meanwhile = lambda: orders.append(self.order('2')[1])
        self.up(self.fake, self.gone)
        self.up(self.gone)
        self.assertIn('Fake.flac', orders)
        self.assertIn('Better.flac', orders)

    def test_another_version_and_cues_wait(self):
        self.flac()
        self.other = True
        self.cues('Fake.flac', 2)
        s = self.up()
        self.assertEqual((s['state'], self.waits(), self.orders()), ('almost', {'Fake.flac': 'new'}, self.before()))
        self.assertIn('Has 2 cues, and they stay with the old track. May be another version', self.row(self.fake)['text'])
        self.assertTrue(self.api._known(self.row(self.fake)['new']), 'to listen to it')
        self.api.answer(self.fake, 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.orders()), ('done', self.before()))

    def test_only_cues(self):
        self.flac()
        self.cues('Fake.flac')
        self.up()
        self.assertEqual((self.row(self.fake)['text'], self.orders()), ('Has 1 cue, and it stays with the old track', self.before()))
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_login_first(self):
        self.flac()
        self.login = None
        self.assertEqual((self.api.upgrade([self.fake], None), self.api.getting_ready()), ('login', dict(state='idle')))
        self.login = ('me', 'x')
        self.assertEqual(self.up()['state'], 'done')

    def test_a_refused_login(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'login', 'Soulseek says that the password is wrong.'
        self.finder.meanwhile = meanwhile
        s = self.up()
        self.assertEqual((s['state'], s['login'], s['text']), ('failed', True, 'Soulseek says that the password is wrong.'))

    def test_soulseek_is_down(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'problem', 'No connection to Soulseek.'
        self.finder.meanwhile = meanwhile
        s = self.up()
        self.assertEqual((s['state'], s['login'], s['text']), ('failed', False, 'No connection to Soulseek.'))

    def test_rekordbox_is_open(self):
        self.flac()
        looks, seen = [], []

        def programs():
            looks.append(1)
            seen.append((self.api.getting_ready()['state'], self.api.getting_ready()['text']))
            return {'rekordbox.exe'} if len(looks) < 9 else {'explorer.exe'}
        with mock.patch.object(replace, '_programs', programs):
            self.assertEqual(self.up()['state'], 'done')
        self.assertIn(('rekordbox', 'Close rekordbox, then it goes on by itself'), seen)
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_stop(self):
        self.finder.meanwhile = lambda: self.api.stop_getting_ready()
        self.assertEqual((self.up()['state'], self.orders()), ('stopped', self.before()))
        self.finder.meanwhile = lambda: None
        self.flac()
        self.assertEqual((self.up()['state'], self.order('2')), ('done', ['Song.wav', 'Better.flac']))

    def test_a_file_that_is_in_use(self):
        self.flac()
        real = replace.put

        def put(*args):
            with open(args[2]):
                return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.up()
        self.assertIn('Another program uses it', self.row(self.fake)['text'])
        self.assertEqual(self.orders(), self.before())

    def test_no_longer_in_the_library(self):
        self.flac()
        self.change("DELETE FROM djmdContent WHERE ID = 'Fake.flac'", "DELETE FROM djmdSongPlaylist WHERE ContentID = 'Fake.flac'")
        self.up()
        self.assertEqual((self.row(self.fake)['state'], self.api.changed(0)), ('ready', []))
        self.assertIn('library', self.row(self.fake)['text'])

    def test_in_no_playlist(self):
        self.flac()
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Fake.flac'")
        self.api.library()
        self.up()
        self.right()
        self.assertEqual([r['name'] for r in self.api.changed(0)[0]['rows']], ['Fake.flac', 'Better.flac'])
        self.assertNotIn(self.fake, self.shown()[0])

    def test_a_folder_only_gets_the_file(self):
        self.flac()
        self.api.scan(self.music)
        s = self.up()
        self.assertEqual((s['state'], self.row(self.fake)['new'], self.compared), ('done', os.path.join(self.home, 'Better.flac'), []))
        self.assertEqual((self.orders(), self.api.changed(0)), (self.before(), []))
        with mock.patch.object(subprocess, 'Popen') as opened:
            self.api.reveal(os.path.join(self.home, 'Better.flac'))
        self.assertTrue(opened.called)

    def test_the_old_file_is_gone(self):
        self.flac()
        os.remove(self.fake)
        self.api.library()
        self.up()
        self.assertEqual((self.waits(), self.compared, self.orders()), ({'Fake.flac': 'new'}, [], self.before()))
        self.assertIn('Your old file is gone, so there is nothing to compare', self.row(self.fake)['text'])
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual(self.orders(), self.before())

    def test_the_new_file_is_gone(self):
        self.flac()
        self.other = True
        self.up()
        os.remove(os.path.join(self.home, 'Better.flac'))
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.orders(), self.before())
        self.assertIn('gone', self.row(self.fake)['text'])

    def test_they_can_not_be_compared(self):
        self.flac()
        with mock.patch.object(api, 'apart', side_effect=ValueError('damaged')):
            self.up()
        self.assertEqual((self.waits(), self.orders()), ({'Fake.flac': 'new'}, self.before()))

    def test_a_second_press(self):
        self.flac()
        self.up()
        there = os.path.join(self.music, 'Better.flac')
        self.assertEqual(self.api.upgrade([self.fake], None), '')
        self.assertEqual((self.finder.asked, self.order('2')), (['Fake.flac'], ['Song.wav', 'Better.flac']))
        self.assertTrue(self.api.undo(there, None))
        self.assertEqual(self.api.undo(there, None), [])
        self.assertEqual(self.orders(), self.before())

    def test_two_presses_at_the_same_moment(self):
        self.flac()
        with self.api._replacing:                   # the first one is just at it
            second = threading.Thread(target=self.api.upgrade, args=([self.fake], None))
            second.start()
            second.join(.1)
            self.assertEqual((second.is_alive(), self.finder.asked), (True, []))
        second.join()
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_undo_after_rekordbox_analyzed_it(self):
        """Then rekordbox knows things about the new one, so it stays where it is."""
        self.flac()
        self.up()
        self.change("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL = 'Better.flac'")
        there = os.path.join(self.music, 'Better.flac')
        self.api.undo(there, None)
        self.assertEqual((self.orders(), os.path.isfile(there)), (self.before(), True))
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_the_old_one_does_not_come_back(self):
        def names():
            self.api.library()
            return sorted(r['name'] for r in self.api.status(0)['results'])
        self.flac()
        self.up()
        self.assertEqual(names(), ['Better.flac', 'Good.wav', 'Song.wav', 'gone.mp3'])
        self.change("INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, created_at, updated_at) VALUES ('again', '3', 'Fake.flac', 9, 'x', 'x')")
        self.assertIn('Fake.flac', names(), 'it is in a playlist again')
        self.change("DELETE FROM djmdSongPlaylist WHERE ID = 'again'", "DELETE FROM djmdContent WHERE FileNameL = 'Better.flac'")
        self.assertIn('Fake.flac', names(), 'the new one was deleted')

    def test_after_undo_nothing_is_remembered(self):
        self.flac()
        self.up()
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual(files.load(settings.beside('replaced.json')), {})

    def test_play_and_show_the_new_file(self):
        self.flac()
        self.up()
        there = os.path.join(self.music, 'Better.flac')
        self.assertEqual((there in self.api._list.paths, self.api._known(os.path.join(self.home, 'Better.flac'))), (True, False))
        self.assertEqual(self.api._list.rows[there]['size'], os.path.getsize(there))

    def test_a_gig_waits_for_it(self):
        said = []
        self.finder.meanwhile = lambda: said or said.append(self.api.get_ready('1', goal()))
        self.up()
        self.assertEqual(said, ['DJ Helper is upgrading tracks. Wait until it is finished, or stop it'])


if __name__ == '__main__':
    unittest.main()
