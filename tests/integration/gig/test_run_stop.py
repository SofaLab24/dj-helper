"""python -m unittest - getting a playlist ready is stopped or something goes wrong, and other things happen at the same time."""
import asyncio
import os
import shutil
import unittest
from unittest import mock

import settings
import soulseek
from api import Api
from check import realquality as q
from gig import convert, copies, run
from library import replace
from tests.pretend.gig import CDJ, DULL, NEW, Gig, goal, write
from tests.pretend.soulseek import PretendNetwork, World, file
from tests.sounds import busy, content

FINDER = soulseek.Finder                            # the tests put a pretend one in its place


class Stopping(Gig):
    def test_while_it_looks(self):
        """What was found is used by the next one, also after closing the app."""
        self.somebody('gone.mp3', 'There.mp3', 'libmp3lame', kbps=320)

        def meanwhile():
            if any(t['state'] == 'found' for t in self.finder.tracks):
                self.finder.state = 'pausing'       # and doesn't find any more
                self.api.stop_getting_ready()
        self.finder.meanwhile = meanwhile
        self.assertEqual((self.ready()['state'], self.listed(), self.halves()), ('stopped', None, []))
        self.assertGreaterEqual(self.finder.stops, 1)
        self.finder.meanwhile = lambda: None
        self.finder.asked.clear()
        self.reopened()
        self.ready()
        self.assertEqual(self.finder.asked, ['Fake.flac'])
        self.api.answer(self.gone, 'use')
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'There.mp3', 'Better.aiff'])

    def test_while_it_converts(self):
        for into in ('copy', 'here'):
            with self.subTest(into):
                real, done = convert.one, []

                def one(source, *more):
                    why = real(source, *more)
                    done.append(source)
                    self.api.stop_getting_ready()
                    return why
                with mock.patch.object(convert, 'one', one), mock.patch.object(q, 'WORKERS', 1):
                    self.assertEqual(self.ready(into=into)['state'], 'stopped')
                self.assertEqual((self.listed(), self.halves()), (None, []))
                self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])
                self.reopened()
                again = []
                with mock.patch.object(convert, 'one', lambda source, *more: again.append(source) or real(source, *more)):
                    self.assertEqual(self.ready(into=into)['state'], 'done')
                self.assertFalse(set(again) & set(done[:1]), 'the first one is not converted again')
                self.assertEqual(self.names() if into == 'copy' else self.order('1'), ['Good.wav', 'Song.aiff', 'Better.aiff'] if into == 'copy' else
                                 ['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'])
                self.api.delete_copy(f'Friday ({CDJ})')

    def test_an_old_copy_stays_as_it_was(self):
        self.ready('3')
        of = f'Sunday ({CDJ})'
        before = self.listed(of=of), content(os.path.join(self.home, of, 'Song.aiff'))
        self.change("UPDATE djmdSongPlaylist SET ContentID = 'Fake.flac' WHERE ID = '3-1'")
        write(self.song, seconds=7)
        self.api.library()
        real = convert.one

        def one(*job):
            self.api.stop_getting_ready()
            return real(*job)
        with mock.patch.object(convert, 'one', one):
            self.assertEqual(self.ready('3')['state'], 'stopped')
        self.assertEqual((self.listed(of=of), content(os.path.join(self.home, of, 'Song.aiff')), self.halves()), (*before, []))
        self.ready('3')
        self.assertEqual(self.names(of=of), ['Better.aiff', 'Song.aiff'])
        self.assertNotEqual(content(os.path.join(self.home, of, 'Song.aiff')), before[1])

    def test_while_it_puts_them_in(self):
        real = replace.put

        def put(*args):
            self.api._gig._stop.set()
            return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.assertEqual(self.ready(into='here')['state'], 'stopped')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.flac'])
        self.right()
        self.ready(into='here')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'])

    def test_the_pc_goes_off(self):
        """In the middle of a copy: what has its name already is used."""
        real = convert.several

        def off(jobs, stop, heard):
            first, *others = jobs
            real({first: jobs[first]}, stop, heard)
            for name in others:
                with open(jobs[name][1] + '.part', 'wb') as f:
                    f.write(b'half')
            raise SystemExit
        with mock.patch.object(convert, 'several', off), self.assertRaises(SystemExit):
            self.ready()
        self.reopened()
        self.assertEqual((self.listed(), [c['state'] for c in self.api.copies()], self.halves()), (None, ['unfinished'], []))
        again = []
        one = convert.one
        with mock.patch.object(convert, 'one', lambda source, *more: again.append(source) or one(source, *more)):
            self.ready()
        self.assertEqual((len(again), self.names()), (1, ['Good.wav', 'Song.aiff', 'Better.aiff']))

    def test_a_track_that_was_just_finished(self):
        """Stopped before anybody heard of it: then it doesn't stay behind without a name."""
        def unheard(jobs, stop, heard, dropped=None):
            for job in jobs.values():
                self.assertEqual(convert.one(*job), '')
            self.api.stop_getting_ready()
        with mock.patch.object(convert, 'several', unheard):
            self.assertEqual([self.ready(into=into)['state'] for into in ('copy', 'here')], ['stopped'] * 2)
        self.assertEqual((self.halves(), os.listdir(self.home)), ([], ['Better.flac']))

    def test_almost(self):
        self.other = True
        self.ready()
        self.api.stop_getting_ready()
        self.assertEqual((self.api.getting_ready()['state'], self.names()), ('stopped', ['Good.wav', 'Song.aiff', 'Fake.flac']))
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.names()[-1], 'Fake.flac')

    def an_upgrade_that_asks(self):
        """Stopped while Fake waits for an answer and More is still looked for."""
        settings.save(player=NEW)
        more = self.add('More.flac', 'flac', '3', sound=DULL)
        self.api.library()
        self.cues('Fake.flac')
        self.finder.meanwhile = lambda: self.waits() and self.api.stop_getting_ready()
        self.assertEqual(self.api.upgrade([self.fake, more], '1'), '')
        self.finder.meanwhile = lambda: None
        self.finder.asked.clear()
        return more

    def tracks(self):
        s = self.api.getting_ready()
        return s['state'], [(os.path.basename(t['path']), t['ask'], t['place']) for t in s['tracks']]

    def test_an_upgrade_keeps_its_questions(self):
        self.an_upgrade_that_asks()
        self.assertEqual((self.tracks(), self.api._gig.stopping()), (('almost', [('Fake.flac', 'new', '1')]), False))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.finder.asked), ('done', []), 'the other one stays stopped')
        self.assertIn('Better.flac', self.order('1'))

    def test_stop_does_nothing_when_an_upgrade_only_waits_for_answers(self):
        more = self.an_upgrade_that_asks()
        before = self.api.getting_ready()
        self.api.stop_getting_ready()
        self.assertEqual((self.api.getting_ready(), self.api.activity()), (before, []))
        self.assertEqual(self.api.upgrade([more], '3'), '')
        self.assertEqual((self.finder.asked, self.tracks()), (['More.flac'], ('almost', [('Fake.flac', 'new', '1'), ('More.flac', '', '3')])))

    def test_a_gig_that_asks_is_stopped(self):
        self.other = True
        self.finder.meanwhile = lambda: self.waits() and self.api.stop_getting_ready()
        self.assertEqual(self.ready()['state'], 'stopped')

    def test_almost_is_never_ready(self):
        self.other = True
        state = lambda: [c['state'] for c in self.api.copies()]
        self.assertEqual((self.ready()['state'], state()), ('almost', ['unfinished']))
        self.reopened()
        self.assertEqual(state(), ['unfinished'], 'the app was closed')
        self.assertEqual((self.ready()['state'], self.waits()), ('almost', {'Fake.flac': 'new'}))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], state()), ('done', ['']))

    def test_stopped_after_an_answer_that_is_not_in_the_copy_yet(self):
        path, real = self.unsure(), convert.one

        def one(*job):
            self.api.answer(path, 'fake')
            return real(*job)
        self.finder.meanwhile = self.api.stop_getting_ready
        with mock.patch.object(convert, 'one', one):
            self.assertEqual(self.ready('3')['state'], 'stopped')
        self.assertEqual([c['state'] for c in self.api.copies()], ['unfinished'])

    def test_questions_that_can_not_be_written_down(self):
        with mock.patch.object(copies.Copies, 'asks', side_effect=OSError):
            self.assertEqual(self.ready()['state'], 'done')

    def test_a_full_disk(self):
        for into in ('copy', 'here'):
            with mock.patch.object(convert, '_tags', side_effect=OSError(28, 'No space')):
                s = self.ready(into=into)
            self.assertEqual((s['state'], 'disk is full' in s['text'], self.listed(), self.halves()), ('failed', True, None, []))
            with mock.patch.object(convert.shutil, 'disk_usage', return_value=mock.Mock(free=5)):
                s = self.ready(into=into)
            self.assertEqual((s['state'], 'not enough space' in s['text'], self.listed()), ('failed', True, None))
            self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])
        self.assertEqual(self.finder.asked.count('Fake.flac'), 1, 'what was found is still there')

    def test_a_problem_with_soulseek(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'login', 'Soulseek says that the password is wrong.'
        self.finder.meanwhile = meanwhile
        s = self.ready()
        self.assertEqual((s['state'], s['text'], self.listed()), ('failed', 'Soulseek says that the password is wrong.', None))
        self.assertEqual(self.api.get_ready('1', goal(), True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.names()[-1]), ('done', 'Fake.aiff'))

    def test_skip_while_soulseek_is_down(self):
        texts = []

        def meanwhile():
            self.finder.state, self.finder.text = 'pausing', 'It goes on at 21:40.'
            texts.append(self.api.getting_ready()['text'])
            if len(texts) > 4:
                self.api.skip_soulseek()
        self.finder.meanwhile = meanwhile
        s = self.ready()
        self.assertEqual((s['state'], s['text'], texts[4], self.finder.stops), ('done', '', 'It goes on at 21:40.', 1))
        self.assertEqual((self.row(self.fake)['text'], self.names()), ('Soulseek could not be reached', ['Good.wav', 'Song.aiff', 'Fake.aiff']))
        self.finder.meanwhile, self.finder.text = lambda: None, ''
        self.assertEqual((self.ready()['state'], self.names()[-1]), ('done', 'Better.aiff'))

    def test_soulseek_is_down(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'problem', 'No connection to Soulseek.'
        self.finder.meanwhile = meanwhile
        s = self.ready()
        self.assertEqual((s['state'], self.row(self.fake)['text'], self.names()), ('done', 'No connection to Soulseek.', ['Good.wav', 'Song.aiff', 'Fake.aiff']))
        self.finder.meanwhile, self.finder.text = lambda: None, ''
        self.assertEqual((self.ready()['state'], self.finder.asked.count('Fake.flac'), self.names()[-1]), ('done', 2, 'Better.aiff'))
        self.finder.meanwhile = meanwhile
        self.assertEqual((self.ready(into='here')['state'], self.order('1')[1]), ('done', 'Song.aiff'))


class Together(Gig):
    """With everything else that the window can do."""

    def test_one_at_a_time(self):
        said = []

        def meanwhile():
            if not said:
                said.extend((self.api.get_ready('2', goal()), self.api.undo(self.song, None), self.api.upgrade([self.fake], None), self.api.look('something'), self.api.download([])))
        self.finder.meanwhile = meanwhile
        self.ready()
        self.assertEqual(said, ['DJ Helper is getting Friday ready. Wait until it is finished, or stop it'] * 3 + [''] * 2, 'new tracks can be looked for meanwhile')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])

    def test_what_is_in_the_way(self):
        with self.api._replacing:
            self.assertIn('busy with your library', self.api.get_ready('1', goal()))
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))

    def test_first_a_copy_then_the_playlist(self):
        """The trap: the better version moves away from where the copy looks for it."""
        for player in (CDJ, NEW):
            self.ready(player=player)
        old, new = f'Friday ({CDJ})', f'Friday ({NEW})'
        self.finder.asked.clear()
        self.ready(into='here')
        there = os.path.join(self.music, 'Better.flac')
        self.assertEqual(self.finder.asked, ['gone.mp3'], 'nothing is downloaded twice')
        self.assertTrue(os.path.isfile(there))
        self.assertEqual((self.names(of=old), self.listed(of=new)[-1]), (['Good.wav', 'Song.aiff', 'Better.aiff'], r'Music\Better.flac'))
        for name in ('Better.aiff', 'Better.flac'):
            self.api.undo(os.path.join(self.music, name), None)
        self.assertFalse(os.path.isfile(there))
        self.assertEqual((len(self.names(of=old)), self.listed(of=new)[-1]), (3, r'DJ Helper\Better.flac'), 'and back')
        self.assertEqual([self.api.delete_copy(of) for of in (old, new)], [{}, {}], 'the converted files can still be deleted')
        self.assertEqual(sorted(os.listdir(self.home)), ['Better.aiff', 'Better.flac'])

    def test_a_copy_of_the_playlist_after_that(self):
        """The other way: the copy uses files that Undo moves back."""
        self.ready(into='here')
        self.ready(player=NEW)
        of = f'Friday ({NEW})'
        self.assertEqual(self.listed(of=of), [r'Music\Good.wav', r'Music\Song.aiff', r'Music\Better.aiff'])
        self.api.undo(os.path.join(self.music, 'Song.aiff'), None)
        self.assertEqual(self.listed(of=of), [r'Music\Good.wav', r'DJ Helper\Song.aiff', r'Music\Better.aiff'])

    def test_a_check_in_the_middle(self):
        """The list was read before the change, so the change waits for the end of the check."""
        def meanwhile():
            self.api._list.state = 'scanning'
        self.finder.meanwhile = meanwhile
        waits = []

        def wait(seconds):
            waits.append(self.order('1'))
            self.finder.meanwhile = lambda: None
            self.api._list.state = 'done'
        with mock.patch.object(run.Run, '_sleep', lambda _, s: wait(s) if s == .3 else None):
            self.ready(into='here')
        self.assertEqual(waits, [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac']])
        self.right()

    def test_a_virus_scanner_has_the_memory_of_the_copies_open(self):
        self.ready()
        with busy(settings.beside('copies.json')):
            s = self.ready()
            self.assertEqual((s['state'], s['text']), ('failed', 'It could not be finished: Permission denied'))
            self.assertEqual(self.api.delete_copy(f'Friday ({CDJ})'), "DJ Helper can't write down what it deleted: Permission denied")
        self.assertEqual([c['folder'] for c in self.api.copies()], [f'Friday ({CDJ})'])
        self.assertEqual(self.ready()['state'], 'done')

    def test_damaged_memory(self):
        for text in ('', '5', '[]', '{"found": 5}', '{"found": {"x": 5}}', '{"found": {"x": [1, 2, 3]}}'):
            os.makedirs(os.path.dirname(settings.beside('gig.json')), exist_ok=True)
            with open(settings.beside('gig.json'), 'w') as f:
                f.write(text)
            self.api = Api()
            self.api.library()
            self.assertEqual(self.ready()['state'], 'done', text)


class NextToNewTracks(Gig):
    """With the real finder: a new track from bob is downloading while somebody sends a better version of Fake.flac."""

    def setUp(self):
        super().setUp()
        self.world = world = World()
        real = dict(anna=self.better, bob=self.somebody('x', 'x.mp3', 'libmp3lame', kbps=320))

        class Network(PretendNetwork):
            def progress(self, t):
                state, got = super().progress(t)
                if state == 'done':
                    shutil.copyfile(real[t['file'].user], t['path'])
                return state, got
        world.answers = dict(fake=[file('Fake.flac', 'anna', seconds=5)], other=[file('Other.mp3', 'bob', seconds=5)])
        world.slow = dict(anna=100, bob=100)
        for target, name, value in ((asyncio, 'to_thread', world.to_thread), (run, 'ASK', .001)):       # with 0 the finder's thread hardly gets a turn
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        settings.save(player=NEW)
        self.api._finder = self.real = FINDER(os.path.join(self.tmp, 'app', 'soulseek.json'), lambda: ('me', 'x'), lambda: Network(world), world,
                                                      into=convert.into, convert=convert.alone)
        self.addCleanup(self.real.stop)
        self.api.look('Other')
        self.assertTrue(self.real._ended.wait(20))

    def new(self):
        return self.real.status()['new'][0]['versions'][0]

    def both(self, start, act):
        """act() while both are downloading. -> how the run ended"""
        self.world.freeze, self.world.freeze_after, look, find, acted = 'download', 1, self.real.status, self.api._find_better, []

        def status():
            if self.world.frozen.is_set() and not acted:
                acted.append(1)
                act()
                self.world.freeze = ''
                self.world.frozen.clear()
            return look()
        def find_better(*args):                     # until then the clock stands still, or the new track would be finished on a slow PC
            find(*args)
            self.world.freeze_after = 2
            self.world.frozen.clear()
            if len(self.world.what('download')) == 2:       # it began already, because the answers are still there
                self.world.frozen.set()
        self.assertEqual(self.api.download([self.new()['path']], small=True), '')
        self.assertTrue(self.world.frozen.wait(20))
        with mock.patch.object(self.real, 'status', status), mock.patch.object(self.api, '_find_better', find_better):
            self.assertEqual(start(), '')
        self.assertTrue(acted)
        self.assertTrue(self.real._ended.wait(20))
        return self.api.getting_ready()['state']

    def runs(self):
        return ('gig', lambda: self.api.get_ready('1', goal(player=NEW))), ('upgrade', lambda: self.api.upgrade([self.fake], '1'))

    def test_stopping_the_run_only_ends_the_run(self):
        for name, start in self.runs():
            with self.subTest(name):
                self.assertEqual((self.both(start, self.api.stop_getting_ready), self.new()['state']), ('stopped', 'found'))
                os.remove(self.new()['new'])
                self.world.log.clear()

    def test_stopping_the_new_tracks_does_not_end_the_run(self):
        for name, stop in (('gig', lambda: self.api.stop_finding()), ('upgrade', lambda: self.api.stop_finding([self.new()['path']]))):
            with self.subTest(name):
                self.setUp()
                self.assertEqual((self.both(dict(self.runs())[name], stop), self.new()['state']), ('done', ''))
                self.assertEqual({t['path']: t['state'] for t in self.real.status()['tracks']}[self.fake], 'found')

    def test_stopping_one_track_only_ends_its_upgrade(self):
        """Its unfinished download is thrown away, and the new track arrives."""
        state = self.both(lambda: self.api.upgrade([self.fake], '1'), lambda: self.api.stop_track(self.fake))
        self.assertEqual((state, self.new()['state'], self.order('1')[-1], self.api.activity()), ('done', 'found', 'Fake.flac', []))
        self.assertEqual(os.listdir(self.home), [os.path.basename(self.new()['new'])])

    def test_logging_out_ends_both(self):
        with mock.patch.object(soulseek, 'forget_login'):
            for name, start in self.runs():
                with self.subTest(name):
                    self.assertEqual((self.both(start, self.api.log_out), self.new()['state']), ('stopped', ''))
                    self.world.log.clear()


if __name__ == '__main__':
    unittest.main()
