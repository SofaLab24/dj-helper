"""python -m unittest - an upgrade of single tracks."""
import os
import shutil
import subprocess
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import api
import files
import settings
from check import realquality as q
from gig import run
from library import replace
from tests.gig.test_one_playlist import CDJ, content
from tests.gig.world import NEW, Direct, Gig, goal


class Press(Gig):
    """One press: a better version is found, checked and put into every playlist that has the old one."""

    def up(self, *paths, place=None):
        self.assertEqual(self.api.upgrade(list(paths) or [self.fake], place), '')
        return self.api.getting_ready()

    def before(self):
        return [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'], ['Song.wav', 'Fake.flac'], ['Good.wav', 'Song.wav']]

    def flac(self):
        """The owner has a player that takes it."""
        settings.save(player=NEW)

    def good_mp3(self):
        """A good MP3 320 in Friday and Saturday."""
        self.flac()
        path = self.add('Small.mp3', 'libmp3lame', '1', '2', kbps=320)
        self.api.library()
        self.assertEqual(q.state(self.api._list.rows[path]), 'good')
        return path


class Upgrade(Press):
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

    def test_only_what_can_get_better(self):
        """Good.wav and Song.wav are lossless."""
        self.up(self.good, self.song, self.gone, self.fake, 'C:/Windows/notepad.exe')
        self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac'])

    def test_a_lossless_track_is_not_searched(self):
        for path in (self.good, self.song):
            self.assertEqual(self.api.upgrade([path], None), '')
        self.assertEqual((self.finder.asked, self.api.getting_ready()), ([], dict(state='idle')))

    def test_a_good_mp3_becomes_lossless(self):
        small = self.good_mp3()
        self.somebody('Small.mp3', 'Another.mp3', 'libmp3lame', kbps=320)
        self.somebody('Small.mp3', 'Large.flac', 'flac')
        before, music = self.orders(), content(small)
        self.assertEqual(self.up(small)['state'], 'done')
        self.assertEqual((self.finder.asked, self.finder.picky), (['Small.mp3'], {small}))
        self.assertEqual(self.orders(), [[*before[0][:-1], 'Large.flac'], [*before[1][:-1], 'Large.flac'], before[2]])
        self.assertEqual(content(small), music)
        there = os.path.join(self.music, 'Large.flac')
        new = self.api._list.rows[there]
        self.assertEqual((new['became'], new['undo'], new['was']), ('Replaced', [['1', '2']], dict(name='Small.mp3', state='good', path=small)))
        self.right()
        self.assertIsInstance(self.api.undo(there, None), list)
        self.assertEqual(self.orders(), before)
        self.right()

    def test_nobody_has_a_good_mp3_lossless(self):
        small = self.good_mp3()
        self.somebody('Small.mp3', 'Another.mp3', 'libmp3lame', kbps=320)
        before = self.orders()
        self.assertEqual(self.up(small)['state'], 'done')
        self.assertEqual((self.orders(), self.row(small)['text']), (before, 'Nobody has it lossless. 1 not good enough'))

    def test_a_good_mp3_with_cues(self):
        small = self.good_mp3()
        self.somebody('Small.mp3', 'Large.flac', 'flac')
        self.cues('Small.mp3', 2)
        before = self.orders()
        self.assertEqual((self.up(small)['state'], self.waits(), self.orders()), ('almost', {'Small.mp3': 'new'}, before))
        self.api.answer(small, 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.orders()), ('done', before))

    def test_what_was_found_before_needs_no_login(self):
        """An MP3 is no use for a good MP3, so that one has to be searched."""
        small = self.good_mp3()
        self.login = None
        os.makedirs(self.home, exist_ok=True)

        def before(track, name, codec, **more):
            new = shutil.copy(self.somebody('x', name, codec, **more), self.home)
            self.api._memory().keep(track, 'found', new)
        before(small, 'Another.mp3', 'libmp3lame', kbps=320)
        self.assertEqual((self.api.upgrade([small], None), self.finder.asked), ('login', []))
        before(self.fake, 'Honest.mp3', 'libmp3lame', kbps=320)
        self.assertEqual(self.api.upgrade([self.fake], None), '', 'it is good enough for a fake')
        self.assertEqual(self.api.upgrade([self.fake, small], None), 'login', 'one of them has to be searched')
        before(small, 'Large.flac', 'flac')
        self.assertEqual(self.api.upgrade([small], None), '')
        self.assertEqual((self.order('2'), self.finder.asked), (['Song.wav', 'Honest.mp3', 'Large.flac'], []))

    def test_a_flac_from_before_that_the_player_refuses(self):
        """An older version of the app kept it. In a playlist it has to play as it is."""
        settings.save(player=CDJ)
        self.up()
        self.assertEqual((self.orders(), self.row(self.fake)['state']), (self.before(), 'ready'))
        self.assertIn('Nobody has a better one', self.row(self.fake)['text'])
        self.finder.files.clear()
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

    def test_only_a_gig_goes_on_without_soulseek(self):
        self.api.skip_soulseek()                # nothing to skip yet
        self.flac()
        self.finder.meanwhile = self.api.skip_soulseek
        self.up(self.gone, self.fake)           # the skip comes before the second one is looked for
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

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
        self.assertIn('May be another version', self.row(self.fake)['text'])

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


class Remembers(Press):
    """What an upgrade leaves out the next day."""

    def setUp(self):
        super().setUp()
        self.flac()

    def tried(self, path=None, days=0):
        """What the list says after the app was closed for some days."""
        with mock.patch.object(run, 'time', SimpleNamespace(time=lambda: time.time() + days * 86400)):
            self.reopened()
            return next(r['tried'] for r in self.api.status(0)['results'] if r['path'] == (path or self.fake))

    def nobody(self):
        self.finder.files.clear()
        self.up()

    def test_nobody_has_a_better_one(self):
        self.nobody()
        self.assertEqual([self.tried(days=d) for d in (0, 6.99, 7.01)], ['Nobody has a better one'] * 2 + [''])
        self.assertEqual(self.tried(self.good), '')

    def test_only_fakes(self):
        self.finder.files['Fake.flac'] = [self.fake]
        self.up()
        self.assertEqual(self.row(self.fake)['text'], 'Nobody has a better one. 1 not good enough')
        self.assertEqual(self.tried(), 'Nobody has a better one')

    def test_nobody_has_a_good_mp3_lossless_the_next_day(self):
        small = self.good_mp3()
        self.up(small)
        self.assertEqual(self.tried(small), 'Nobody has it lossless')

    def test_a_found_file_that_is_no_use(self):
        with mock.patch.object(run.Run, '_helps', lambda *_: False):
            self.up()
        self.assertEqual((self.row(self.fake)['text'], self.tried()), ('Nobody has a better one', 'Nobody has a better one'))

    def test_a_kept_one(self):
        self.other = True
        self.up()
        self.assertEqual(self.tried(), '', 'a question is no answer')
        self.up()
        self.api.answer(self.fake, 'keep')
        self.assertEqual(self.tried(days=365), 'You kept the old one')

    def test_one_that_was_kept_for_its_cues(self):
        self.cues('Fake.flac')
        self.up()
        self.api.answer(self.fake, 'keep')
        self.assertEqual(self.tried(), 'You kept the old one')

    def test_one_that_was_kept_in_a_gig(self):
        self.other = True
        self.ready()
        self.api.answer(self.fake, 'keep')
        self.assertEqual(self.tried(), 'You kept the old one')

    def test_a_gig_that_only_keeps_a_file_as_it_is(self):
        """Song.wav has cues, and would lose them as an AIFF."""
        self.cues('11')
        self.ready(into='here', player=CDJ)
        self.assertIn('Song.wav', self.waits())
        self.api.answer(self.song, 'keep')
        self.assertEqual(self.tried(self.song), '')

    def test_one_that_goes_in(self):
        self.up()
        self.reopened()
        self.assertEqual({r['tried'] for r in self.api.status(0)['results']}, {''})

    def test_undo(self):
        self.up()
        self.reopened()
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual(self.tried(days=365), 'You kept the old one')

    def test_undo_all_of_a_gig(self):
        self.ready(into='here', player=NEW)
        old = self.api.undo(os.path.join(self.music, 'Better.flac'), None, True)[1]
        self.assertEqual((old['path'], old['tried'], self.tried()), (self.fake, '', ''))

    def test_undo_says_it_right_away(self):
        self.up()
        gone, old = self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual((gone['tried'], old['path'], old['tried']), ('', self.fake, 'You kept the old one'))

    def test_the_list_can_ask_after_a_gig(self):
        self.finder.files.clear()
        self.assertEqual(self.api.tried(), {})
        self.ready()
        self.assertEqual(self.api.tried(), {self.fake: 'Nobody has a better one', self.gone: 'Nobody has a better one'})

    def test_undo_and_another_check(self):
        """The upgrade is still there, and doesn't say anything else."""
        self.up()
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual(self.row(self.fake)['text'], 'You kept the old one')

    def test_undo_of_a_converted_one(self):
        self.finder.files.clear()
        self.ready(into='here', player=CDJ)
        self.assertIsInstance(self.api.undo(os.path.join(self.music, 'Song.aiff'), None), list)
        self.assertEqual(self.tried(self.song), '')

    def test_a_gig_that_nobody_can_help(self):
        self.finder.files.clear()
        self.ready()
        self.assertEqual(self.tried(), 'Nobody has a better one')

    def test_a_gig_that_only_needs_another_format(self):
        """It looks for any good MP3 in place of one that won't play, so nobody knows if there is a lossless one."""
        small = self.good_mp3()
        with mock.patch.object(run.plan, 'what', lambda r, *_, **__: 'find' if r['path'] == small else ''):
            self.ready()
        self.assertIn(os.path.basename(small), self.finder.asked)
        self.assertEqual(self.tried(small), '')

    def test_a_skipped_search(self):
        self.api.get_ready('1', goal(), True)
        self.assertEqual(self.finder.asked, [])
        self.assertIn('Not searched', self.row(self.fake)['text'])
        self.assertEqual(self.tried(), '')

    def test_a_skip_while_it_searches(self):
        self.finder.files.clear()
        self.finder.meanwhile = self.api.skip_soulseek
        self.ready()
        self.assertEqual(self.tried(), '')

    def test_a_search_that_did_not_work(self):
        for state in ('login', 'problem', 'stopped'):
            self.finder.meanwhile = lambda: setattr(self.finder, 'state', state)
            self.up()
            self.assertEqual(self.tried(), '', state)

    def test_a_changed_file(self):
        self.nobody()
        os.utime(self.fake, (1, 1))
        self.assertEqual(self.tried(), '')

    def test_good_or_fake(self):
        for what in ('good', 'fake'):
            self.nobody()
            self.assertEqual(self.tried(), 'Nobody has a better one')
            self.api.answer(self.fake, what)
            self.assertEqual(self.tried(), '', what)
            self.api.answer(self.fake, '')

    def test_good_or_fake_right_after_the_upgrade(self):
        self.nobody()
        self.api.answer(self.fake, 'fake')
        self.assertEqual((self.row(self.fake)['state'], self.row(self.fake)['text']), ('ready', ''))

    def test_an_answer_leaves_the_other_tracks_of_an_upgrade_alone(self):
        self.other = True
        self.up()
        self.api.answer(self.good, 'fake')
        asks = self.row(self.fake)['text']
        self.api.answer(self.fake, 'good')
        self.assertEqual((asks, self.row(self.fake)['text'], self.waits()), ('May be another version. Listen before you use it', asks, {'Fake.flac': 'new'}))

    def test_an_answer_that_does_not_count(self):
        self.nobody()
        self.assertEqual(self.api.answer(self.fake, 'great'), [])
        self.assertEqual(self.tried(), 'Nobody has a better one')

    def test_upgrade_in_its_row_searches_again(self):
        self.nobody()
        self.assertEqual(self.tried(), 'Nobody has a better one')
        self.finder.files['Fake.flac'] = [self.better]
        self.finder.asked.clear()
        self.up()
        self.assertEqual((self.finder.asked, self.order('2')), (['Fake.flac'], ['Song.wav', 'Better.flac']))

    def test_it_can_not_be_written_down(self):
        self.finder.files.clear()
        with mock.patch.object(run.Memory, 'rest', side_effect=OSError):
            self.assertEqual(self.up()['state'], 'done')
            self.assertEqual(len(self.api.answer(self.fake, 'good')), 1)


class Joining(Direct):
    """More tracks for an upgrade that is there already."""

    def test_while_it_works(self):
        ready, busy, more = self.fake('Ready.mp3'), self.fake('Busy.mp3'), self.fake('More.mp3')
        r = self.upgrade(ready, busy)
        r._tracks[os.path.normcase(ready['path'])].state = 'ready'
        r._tracks[os.path.normcase(busy['path'])].state = 'downloading'
        self.assertEqual(r.join([ready, busy, more]), 'working')
        self.assertEqual(self.rows(r, 'state'), {'Ready.mp3': 'waiting', 'Busy.mp3': 'downloading', 'More.mp3': 'waiting'},
                         'one that is ready begins again, and the busy one goes on')
        r.state = 'rekordbox'
        self.assertEqual((r.join([more]), r.state), ('rekordbox', 'rekordbox'))

    def test_while_only_the_owner_is_left(self):
        asks, ready, more = self.fake('Asks.mp3'), self.fake('Ready.mp3'), self.fake('More.mp3')
        r = self.upgrade(asks, ready)
        r._ask(r._tracks[os.path.normcase(asks['path'])], 'Has 1 cue')
        r._tracks[os.path.normcase(ready['path'])].state = 'ready'
        r.state = 'almost'
        self.assertEqual((r.join([asks, more]), r.state), ('almost', 'working'))
        self.assertEqual(self.rows(r, 'state', 'ask'), {'Asks.mp3': ('ask', 'new'), 'More.mp3': ('waiting', '')})

    def test_after_it_is_over(self):
        r = self.upgrade(self.fake())
        r.state = 'done'
        self.assertEqual((r.join([self.fake('More.mp3')]), r.state, list(self.rows(r, 'state'))), ('done', 'done', ['Old.mp3']))

    def test_while_it_waits_for_rekordbox(self):
        """The new one is looked for right away."""
        old, new, more = self.fake(), self.track('New.mp3'), self.fake('More.mp3')
        self.found(old, new)
        self.api.found[more['path']] = dict(state='not found', text='', new='')
        self.api.over()
        self.closed = False
        seen = []

        def look_again():
            seen.extend(self.api.done)
            self.closed = True
        r = self.upgrade(old, steps=[lambda: r.join([more]), look_again])
        r.work()
        self.assertEqual((r.state, seen[-1]), ('done', ('search', 'More.mp3')), 'rekordbox was still open then')
        self.assertEqual(self.api.done[-1], ('Replaced', 'Old.mp3', 'New.mp3', None))

    def test_at_the_very_end(self):
        old, new, more = self.fake(), self.track('New.mp3'), self.fake('More.mp3')
        self.found(old, new)
        self.found(more, self.track('New 2.mp3'))
        self.api.over()
        r = self.upgrade(old)
        self.api.before_swap = lambda: r.join([more]) if len(r._tracks) == 1 else None
        r.work()
        self.assertEqual([d[:3] for d in self.api.done if d[0] == 'Replaced'], [('Replaced', 'Old.mp3', 'New.mp3'), ('Replaced', 'More.mp3', 'New 2.mp3')])
        self.assertEqual((r.state, self.rows(r, 'state')), ('done', {'Old.mp3': 'ready', 'More.mp3': 'ready'}))


class Looking(Direct):
    """What becomes of a search."""

    def test_whether_it_has_to_search(self):
        old, new = self.fake(), self.track('New.mp3')
        self.assertIs(self.begin(old).searches(), True)
        self.assertIs(self.begin(self.track('Good.mp3'), self.wav()).searches(), False)
        self.api.memory.keep(old['path'], 'found', new['path'])
        self.assertIs(self.begin(old).searches(), False, 'it was found before')
        os.remove(new['path'])
        self.assertIs(self.begin(old).searches(), True, 'and it is gone again')

    def test_what_was_found_is_remembered(self):
        old = self.fake()
        self.found(old, self.track('New.mp3'))
        self.api.over()
        self.upgrade(old).work()
        self.assertEqual(self.api.done, [('search', 'Old.mp3'), ('compare', 'New.mp3'), ('Replaced', 'Old.mp3', 'New.mp3', None)])
        self.api.opened()
        self.api.done.clear()
        self.upgrade(old).work()
        self.assertEqual(self.api.done, [('Replaced', 'Old.mp3', 'New.mp3', None)], 'neither searched nor compared again')

    def test_found_at_the_moment_of_a_stop(self):
        old = self.fake()
        r = self.upgrade(old, steps=[lambda: (self.found(old, self.track('New.mp3')), r.stop())])
        r.work()
        self.assertEqual((r.state, self.api.done), ('stopped', [('search', 'Old.mp3'), ('stop the search',)]))
        self.api.opened()
        self.assertIs(self.upgrade(old).searches(), False)

    def text(self, state, text, *ended):
        """-> what the row says after a search that ended like this"""
        old = self.fake()
        self.api.found[old['path']] = dict(state=state, text=text, new='')
        self.api.over(*ended)
        r = self.upgrade(old)
        r.work()
        self.assertEqual((r.state, self.rows(r, 'state')), ('done', {'Old.mp3': 'ready'}))
        return self.rows(r, 'text')['Old.mp3']

    def test_why_there_is_no_better_one(self):
        for state, said, wanted in (('only fakes', '2 not good enough', 'Nobody has a better one. 2 not good enough'),
                                    ('not found', 'Nobody has a file that fits', 'Nobody has a better one'),
                                    ('not found', '', 'Nobody has a better one'),
                                    ('waiting', 'Something else was in the way', 'Something else was in the way')):
            self.assertEqual(self.text(state, said), wanted, (state, said))

    def test_everything_was_done_already(self):
        """Whatever Soulseek does after that, also when it goes on with new tracks."""
        for state in ('stopped', 'problem', 'login', 'working'):
            self.assertEqual(self.text('not found', '', state, 'No connection'), 'Nobody has a better one', state)

    def test_somebody_else_stopped_the_search(self):
        """Like logging out."""
        for begin in (self.upgrade, self.begin):
            self.api.over('stopped', done=0)
            self.api.found.clear()
            r = begin(self.fake())
            r.work()
            self.assertEqual((r.state, self.rows(r, 'text'), self.api.plans), ('stopped', {'Old.mp3': ''}, []))


class OneByOne(Direct):
    """The first track goes into the playlists while the second one is still looked for."""

    def setUp(self):
        super().setUp()
        self.old, self.more, self.seen = self.fake(), self.fake('More.mp3'), []
        self.found(self.old, self.track('New.mp3'))
        self.api.found[self.more['path']] = dict(state='looking', text='', new='')

    def go(self, *steps):
        """steps: what happens each time that it waits. Then the second one isn't found. -> how it was at each of those moments"""
        def step(do):
            in_there = [d[1] for d in self.api.done if d[0] == 'Replaced']
            self.seen.append((self.r.state, self.r.text, in_there))
            do()

        def end():
            self.api.found[self.more['path']].update(state='not found')
            self.api.over()
        self.r = self.upgrade(self.old, self.more, steps=[lambda do=do: step(do) for do in (*steps, end)])
        self.r.work()
        self.assertEqual((self.r.state, self.r.text, self.rows(self.r, 'state')), ('done', '', {'Old.mp3': 'ready', 'More.mp3': 'ready'}))
        self.assertEqual([d for d in self.api.done if d[0] in ('Replaced', 'stop the search')], [('Replaced', 'Old.mp3', 'New.mp3', None)])
        return self.seen

    def test_it_goes_in(self):
        self.assertEqual(self.go(), [('working', '', ['Old.mp3'])])
        self.assertEqual(self.r._stop.waits, [.5])

    def test_with_rekordbox_open(self):
        self.closed = False
        self.assertEqual(self.go(lambda: setattr(self, 'closed', True)), [('rekordbox', replace.OPEN, []), ('working', '', ['Old.mp3'])])

    def test_the_library_can_not_be_changed(self):
        self.api.before_swap = mock.Mock(side_effect=[replace.Stop('Your library is newer'), None])
        self.assertEqual(self.go(lambda: None), [('working', 'Your library is newer', []), ('working', '', ['Old.mp3'])])

    def test_while_a_check_runs(self):
        self.api._list.state = 'scanning'
        self.assertEqual(self.go(lambda: setattr(self.api._list, 'state', 'done')), [('working', '', []), ('working', '', ['Old.mp3'])])


if __name__ == '__main__':
    unittest.main()
