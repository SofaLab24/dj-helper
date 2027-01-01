"""python -m unittest - a new track that takes the place of one that is there: from the button to rekordbox and back, with a pretend finder."""
import os
import time
from unittest import mock

import settings
from check import realquality as q
from gig import run
from library import adding, replace
from tests.pretend.gig import NEW, NOISE, Gig, goal
from tests.sounds import write


class Instead(Gig):
    """Small.mp3 is a good MP3 320 in Friday and Saturday, and Fake.flac is a fake in both. Somebody has the version Kolm lossless."""

    def setUp(self):
        super().setUp()
        for target, name, value in ((adding, 'LOOK', .01), (adding, 'ASK', .02)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        settings.save(player=NEW)
        self.small = self.add('Small.mp3', 'libmp3lame', '1', '2', kbps=320)
        self.api.library()
        self.version, self.downloaded = dict(path='Kolm', name='Kolm', state='', text='', new=''), []
        status = self.finder.status
        self.finder.status = lambda: {**status(), 'new': [dict(text='x', versions=[dict(self.version)])]}
        self.finder.download, self.finder.follow = self.download, self.follow
        self.api._soulseek()
        self.addCleanup(lambda: self.api._adding.stop())

    def download(self, paths, folder, share, refuse, small):
        self.downloaded.append((*paths, small))
        self.version.update(state='waiting', new='', into='mp3' if small else 'aiff')

    def follow(self, before, now):
        if self.version['new'] == before:
            self.version['new'] = now

    def arrives(self, name='Kolm.aiff', codec='pcm_s16be', **more):
        os.makedirs(self.home, exist_ok=True)
        path = os.path.join(self.home, name)
        write(path, codec, NOISE, **more)
        self.version.update(state='found', new=path)
        return path

    def press(self, old, playlist='1', small=False):
        self.assertEqual(self.api.add('Kolm', playlist, old, small), '')

    def until(self, what):
        end = time.monotonic() + 10
        while not what():
            self.assertLess(time.monotonic(), end, f'still {self.api._adding.status()}')
            time.sleep(.005)

    def over(self):
        self.until(lambda: self.api._adding._thread is None)

    def waits_for(self, text):
        self.until(lambda: self.api._adding.status().get('Kolm', {}).get('text') == text)
        self.assertEqual(self.orders(), self.before())

    def swap(self, *args, **more):
        self.press(*args, **more)
        self.arrives()
        self.over()

    def before(self):
        return [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac', 'Small.mp3'], ['Song.wav', 'Fake.flac', 'Small.mp3'], ['Good.wav', 'Song.wav']]


class Swapping(Instead):
    def test_into_every_playlist(self):
        self.swap(self.small)
        self.assertEqual(self.orders(), [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac', 'Kolm.aiff'], ['Song.wav', 'Fake.flac', 'Kolm.aiff'], ['Good.wav', 'Song.wav']])
        self.assertEqual((self.downloaded, self.finder.asked, os.path.isfile(self.small)), ([('Kolm', False)], [], True), 'nobody searches for it')
        self.assertEqual([(e['what'], e['was'], e['now'], e['place']) for e in self.api.activity()], [('upgrade', '2', '3', '1')])
        self.right()

    def test_one_from_another_playlist_and_back(self):
        """One Undo brings the old one back into its playlists and takes the new one out of this playlist."""
        self.swap(self.small, '3')
        new = os.path.join(self.music, 'Kolm.aiff')
        self.assertEqual(self.orders(), [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac', 'Kolm.aiff'], ['Song.wav', 'Fake.flac', 'Kolm.aiff'], ['Good.wav', 'Song.wav', 'Kolm.aiff']])
        self.assertEqual([(e['what'], e['path']) for e in self.api.activity()], [('upgrade', new)])
        self.right()
        self.reopened()
        self.api.undo(new, ['3'])
        self.assertEqual((self.orders(), self.api.activity()), (self.before(), []))
        self.right()

    def test_only_in_the_collection(self):
        self.swap(self.small, None)
        self.assertEqual(self.order('2'), ['Song.wav', 'Fake.flac', 'Kolm.aiff'])
        self.assertEqual(self.order('3'), ['Good.wav', 'Song.wav'])

    def test_an_mp3_320_for_a_fake(self):
        with mock.patch.dict(self.api._list.rows[self.fake], level=128):
            self.press(self.fake, small=True)
            self.arrives('Kolm.mp3', 'libmp3lame', kbps=320)
            self.over()
        self.assertEqual((self.downloaded, self.order('2')), ([('Kolm', True)], ['Song.wav', 'Kolm.mp3', 'Small.mp3']))

    def test_what_is_downloaded_already(self):
        self.arrives()
        self.version['state'] = 'only fakes'        # the other format didn't work out
        self.login = None
        self.press(self.small)
        self.over()
        self.assertEqual((self.downloaded, self.order('2')), ([], ['Song.wav', 'Fake.flac', 'Kolm.aiff']))

    def test_never_the_other_format(self):
        """The row still has the first file when nobody has a good one."""
        self.press(self.small)
        path = self.arrives('Kolm.mp3', 'libmp3lame', kbps=320)
        self.version.update(state='only fakes', text='2 not good enough')
        self.over()
        self.assertEqual((self.orders(), os.path.isfile(path)), (self.before(), True))
        self.assertEqual([(e['what'], e['text']) for e in self.api.activity()], [('new', 'Nobody has a good one. 2 not good enough')])

    def test_the_old_one_left_the_library(self):
        self.press(self.small)
        self.change("DELETE FROM djmdContent WHERE ID = 'Small.mp3'", "DELETE FROM djmdSongPlaylist WHERE ContentID = 'Small.mp3'")
        self.api.library()
        self.arrives()
        self.over()
        self.assertEqual(self.api._adding.status()['Kolm']['text'], "It isn't in your rekordbox library")


class Asking(Instead):
    def test_another_version(self):
        """The owner chose it, so it goes in without a question, and it says so next to Undo. That isn't written down as the same sound."""
        self.other = True
        self.swap(self.small, '3')
        new = os.path.join(self.music, 'Kolm.aiff')
        self.assertEqual((self.waits(), [self.order(p)[-1] for p in '123']), ({}, ['Kolm.aiff'] * 3))
        self.assertEqual([(e['what'], e['text']) for e in self.api.activity()], [('upgrade', run.OTHER)])
        self.assertEqual([self.api._memory().get(self.small, how) for how in ('chosen', 'same')], [new, None])
        self.reopened()
        self.assertEqual(self.api._list.rows[new]['doubt'], run.OTHER)
        self.api.undo(new, ['3'])
        self.assertEqual((self.orders(), self.api._list.rows[self.small]['doubt']), (self.before(), ''))

    def test_the_same_sound(self):
        self.swap(self.small)
        new = os.path.join(self.music, 'Kolm.aiff')
        self.assertEqual((self.api._list.rows[new]['doubt'], self.api._memory().get(self.small, 'same')), ('', new))

    def test_the_old_file_is_gone(self):
        self.press(self.small)
        os.remove(self.small)
        self.arrives()
        self.over()
        self.assertEqual((self.waits(), self.compared, self.order('2')[-1], self.api.activity()[0]['text']), ({}, [], 'Kolm.aiff', run.OTHER))

    def test_the_app_still_asks_about_a_file_that_it_chose(self):
        self.other = True
        self.somebody('Small.mp3', 'Better.flac', 'flac')
        self.api.upgrade([self.small], '1')
        self.assertEqual((self.waits(), self.orders()), ({'Small.mp3': 'new'}, self.before()))
        self.api.answer(self.small, 'use')
        self.assertEqual([bool(self.api._memory().get(self.small, how)) for how in ('chosen', 'same')], [True, False])
        self.assertEqual(self.api.activity()[0]['text'], '', 'the owner knows it already')

    def test_a_gig_does_not_ask_but_says_it_too(self):
        self.other = True
        self.arrives()
        self.api._found_for(self.fake, self.version['new'])
        self.ready('2', into='here')
        self.assertEqual((len(self.compared), self.waits(), self.api._list.rows[os.path.join(self.music, 'Kolm.aiff')]['doubt']), (1, {}, run.OTHER))

    def test_a_gig_also_says_it_when_it_gets_converted(self):
        self.other = True
        self.arrives('Kolm.flac', 'flac')
        self.api._found_for(self.fake, self.version['new'])
        self.ready('2', into='here')
        r, = (r for r in self.api._list.results if r['name'] == 'Kolm.aiff')
        self.assertEqual((r['became'], r['doubt']), ('Converted', run.OTHER))

    def test_after_undo_nothing_puts_the_wrong_one_in_again(self):
        """Only the owner does, with AIFF in the search."""
        self.other = True
        self.swap(self.small)
        self.api.undo(os.path.join(self.music, 'Kolm.aiff'), None)
        self.reopened()
        self.assertEqual([self.api._memory().get(self.small, how) for how in ('chosen', 'found')], [None, None])
        self.api.upgrade([self.small], '1')
        self.assertEqual((len(self.finder.asked), self.orders()), (1, self.before()), 'it searches instead')
        self.press(self.small)                      # the file is there already, so nothing arrives
        self.over()
        self.assertEqual((len(self.downloaded), self.order('2')[-1]), (1, 'Kolm.aiff'))

    def test_one_half_can_not_be_written_down(self):
        """Then it still knows the file, and asks about it."""
        self.other, keep = True, run.Memory.keep
        def fails(memory, old, how, new):
            if how == 'chosen':
                raise OSError
            keep(memory, old, how, new)
        with mock.patch.object(run.Memory, 'keep', fails):
            self.swap(self.small)
        self.assertEqual((self.finder.asked, self.waits(), self.orders()), ([], {'Small.mp3': 'new'}, self.before()))

    def test_cues(self):
        self.cues('Small.mp3', 2)
        self.swap(self.small)
        self.assertEqual((self.waits(), self.orders()), ({'Small.mp3': 'new'}, self.before()))
        self.assertIn('Has 2 cues', self.row(self.small)['text'])
        self.api.answer(self.small, 'use')
        self.assertEqual(self.order('2'), ['Song.wav', 'Fake.flac', 'Kolm.aiff'])

    def test_cues_keep_old_leaves_nothing_in_the_other_playlist(self):
        self.cues('Small.mp3', 2)
        self.swap(self.small, '3')
        self.assertEqual((self.waits(), self.orders()), ({'Small.mp3': 'new'}, self.before()))
        self.api.answer(self.small, 'keep')
        self.assertEqual((self.orders(), self.api.activity()), (self.before(), []))


class Later(Instead):
    def test_a_gig_is_getting_ready(self):
        """Also while the gig waits for an answer, because something else would end it."""
        self.api._gig = gig = run.Run(self.api, dict(id='1', name='Friday'), [], goal())
        self.press(self.small, '3')
        self.arrives()
        for gig.state in ('working', 'rekordbox', 'almost'):
            looks = []
            with mock.patch.object(self.api, '_found_for', lambda *args, real=self.api._found_for: (looks.append(1), real(*args))[1]):
                self.until(lambda: len(looks) > 2 or not self.api._adding._thread)
            self.waits_for('Waits until Friday is ready for the gig')
            self.assertEqual((self.api._adding.status()['Kolm']['state'], self.api._gig), ('waiting', gig))
        gig.state = 'done'
        self.over()
        self.assertEqual(self.order('3'), ['Good.wav', 'Song.wav', 'Kolm.aiff'])

    def test_a_folder_is_open_meanwhile(self):
        self.press(self.small)
        self.api.scan(self.music)
        self.arrives()
        self.waits_for('Waits until you open your rekordbox library again')
        self.api.library()
        self.over()
        self.assertEqual(self.order('2'), ['Song.wav', 'Fake.flac', 'Kolm.aiff'])

    def test_the_app_closes_while_rekordbox_is_open(self):
        """After reopening, it replaces the old track in every playlist and adds to this one, without a search or login."""
        self.running.add('rekordbox.exe')
        self.press(self.small, '3')
        self.arrives()
        self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        self.running.discard('rekordbox.exe')
        self.login = None
        self.reopened()
        self.over()
        self.assertEqual((self.api._finder, self.finder.asked, self.order('2'), self.order('3')[-1]),
                         (None, [], ['Song.wav', 'Fake.flac', 'Kolm.aiff'], 'Kolm.aiff'))
        self.right()

    def test_the_app_closes_with_cues(self):
        """After reopening, a track with cues still asks Use new / Keep old."""
        self.cues('Small.mp3', 2)
        self.running.add('rekordbox.exe')
        self.press(self.small, '3')
        self.arrives()
        self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        self.running.discard('rekordbox.exe')
        self.login = None
        self.reopened()
        self.over()
        self.assertEqual((self.api._finder, self.waits(), self.orders()), (None, {'Small.mp3': 'new'}, self.before()))
        self.api.answer(self.small, 'use')
        self.assertEqual(self.order('3')[-1], 'Kolm.aiff')

    def test_waited_for_a_gig_and_app_closed(self):
        """A track that waited for a gig goes in once the app opens again and rekordbox is closed."""
        self.api._gig = run.Run(self.api, dict(id='1', name='Friday'), [], goal())
        self.api._gig.state = 'working'
        self.press(self.small, '3')
        self.arrives()
        self.waits_for('Waits until Friday is ready for the gig')
        self.api._adding.stop(forget=False)
        self.login = None
        self.reopened()
        self.over()
        self.assertEqual((self.api._finder, self.order('2')[-1], self.order('3')[-1]), (None, 'Kolm.aiff', 'Kolm.aiff'))

    def test_old_track_removed_from_collection_only_fails_cleanly(self):
        """Finding 5: playlist=None still checks that the old track is in the library."""
        self.running.add('rekordbox.exe')
        self.press(self.small, None)
        self.arrives()
        self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        self.change("DELETE FROM djmdContent WHERE ID = 'Small.mp3'", "DELETE FROM djmdSongPlaylist WHERE ContentID = 'Small.mp3'")
        self.running.discard('rekordbox.exe')
        self.login = None
        self.reopened()
        self.over()
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertEqual((self.api._finder, len(failed), failed[0]['text']), (None, 1, "It isn't in your rekordbox library"))

    def test_old_track_marked_good_with_mp3_does_not_loop_or_search(self):
        """Finding 5: a waiting MP3 320 for a fake later marked good fails cleanly without looping or starting Soulseek."""
        self.running.add('rekordbox.exe')
        with mock.patch.dict(self.api._list.rows[self.fake], level=128):
            self.press(self.fake, '1', small=True)
            self.arrives('Kolm.mp3', 'libmp3lame', kbps=320)
            self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        self.api._checked.say(self.fake, 'good')
        self.running.discard('rekordbox.exe')
        self.login = None
        self.reopened()
        self.over()
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertEqual((self.api._finder, self.finder.asked, len(failed)), (None, [], 1))

    def test_upgrade_returning_login_fails_instead_of_looping(self):
        """Finding 5: if upgrade() returns 'login', _goes_on() fails cleanly instead of spinning forever."""
        self.running.add('rekordbox.exe')
        self.press(self.small, '3')
        self.arrives()
        self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        self.running.discard('rekordbox.exe')
        self.reopened()
        with mock.patch.object(self.api, 'upgrade', return_value='login'):
            self.over()
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertEqual((len(failed), failed[0]['text']), (1, 'Log in to Soulseek first'))

    def test_old_track_playlist_deleted_and_file_outside_new_files(self):
        """Finding 3 & 5: deleted playlist or tampered file outside new_files() fails cleanly for e['old']."""
        outside = os.path.join(self.tmp, 'Outside.aiff')
        write(outside, 'pcm_s16be', NOISE)
        self.running.add('rekordbox.exe')
        self.press(self.small, '3')
        self.arrives()
        self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        import json
        import files as files_
        saved = files_.load(settings.beside('waiting.json'))
        next(iter(saved.values())).update(file=outside, stamp=files_.stamp(outside))
        files_.write(settings.beside('waiting.json'), json.dumps(saved))
        self.running.discard('rekordbox.exe')
        self.login = None
        self.reopened()
        self.over()
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertEqual((os.path.isfile(outside), len(failed), failed[0]['text']), (True, 1, "The file isn't in DJ Helper's folder anymore"))

        self.api._soulseek()
        self.running.add('rekordbox.exe')
        self.press(self.small, '3')
        self.waits_for(replace.OPEN)
        self.api._adding.stop(forget=False)
        self.change("DELETE FROM djmdPlaylist WHERE ID = '3'")
        self.running.discard('rekordbox.exe')
        self.login = None
        self.reopened()
        self.over()
        failed = [e for e in self.api.activity() if e['state'] == 'failed']
        self.assertIn('playlist is not in your rekordbox library', failed[0]['text'])

    def test_something_else_starts_just_before(self):
        real, busy = self.api.upgrade, ['DJ Helper is getting Friday ready', '']
        with mock.patch.object(self.api, 'upgrade', lambda *args: busy.pop(0) or real(*args)):
            self.swap(self.small, '3')
        self.assertEqual((busy, self.order('3')), ([], ['Good.wav', 'Song.wav', 'Kolm.aiff']))
        self.right()

    def test_the_gig_takes_it_first(self):
        """The owner pressed Skip, and takes that back while AIFF waits. Then the gig looks again, and finds what AIFF brought."""
        skipped, bad, other = (self.add(name, 'mp3', '3', kbps=192) for name in ('Skipped.mp3', 'Bad.mp3', 'Other.mp3'))
        self.api.library()
        for path in (skipped, bad, other):
            self.api._list.rows[path].update(verdict=q.CHECK, state='unsure')
        self.ready('3', into='here')
        self.api.answer(skipped, 'fake', True)
        self.api.answer(bad, 'fake')
        self.press(bad, '1')
        self.arrives()
        self.until(lambda: self.api._adding.status()['Kolm']['text'] == 'Waits until Sunday is ready for the gig')
        self.api.answer(skipped, '')
        self.until(lambda: 'Kolm.aiff' in self.order('3'))
        for path in (skipped, other):
            self.api.answer(path, 'good')
        self.over()
        self.assertEqual((self.api._adding.status(), [self.order(p).count('Kolm.aiff') for p in '13']), ({}, [1, 1]))
        self.right()
