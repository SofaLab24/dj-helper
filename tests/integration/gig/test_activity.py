"""python -m unittest - what upgrades and gigs leave behind in Activity, with everything from the button to rekordbox and Undo."""
import os
import time
import unittest
from unittest import mock

import activity
import files
import settings
from gig import convert
from library import replace
from tests.pretend import library
from tests.pretend.gig import CDJ, DULL, NEW, Gig, goal


class Written(Gig):
    def setUp(self):
        super().setUp()
        settings.save(player=NEW)
        self.there = os.path.join(self.music, 'Better.flac')

    def seen(self, *what):
        """-> the entries, the newest first"""
        return [tuple(e[w] for w in what) if len(what) > 1 else e[what[0]] for e in self.api.activity()]

    def files_of(self, e):
        return [os.path.basename(p) for p in e['paths']]


class Upgrades(Written):
    def test_one_that_went_in(self):
        self.api.upgrade([self.fake], '2')
        e, = self.api.activity()
        self.assertEqual({k: v for k, v in e.items() if k not in ('id', 'when')},
                         dict(what='upgrade', state='done', name='Fake', place='2', was='1', now='3', path=self.there, paths=[], text='', into=''))
        self.reopened()
        self.assertEqual(self.api.activity(), [e])
        self.assertIsInstance(self.api.undo(self.there, None), list)
        self.assertEqual(self.api.activity(), [])

    def test_three_with_one_that_nobody_has(self):
        self.add('Second.flac', 'flac', '3', sound=DULL)
        self.somebody('Second.flac', 'Second better.flac', 'flac')
        self.api.library()
        nobody = self.add('Nobody.flac', 'flac', '3', sound=DULL)
        self.api.library()
        self.api.upgrade([r['path'] for r in self.api._list.results if r['name'] in ('Fake.flac', 'Second.flac', 'Nobody.flac')], '3')
        self.assertCountEqual(self.seen('name', 'state', 'text'), [('Fake', 'done', ''), ('Second', 'done', ''), ('Nobody', 'failed', 'Nobody has a better one')])
        self.assertEqual([(e['path'], e['was'], e['now'], e['place'], e['what']) for e in self.api.activity() if e['state'] == 'failed'], [(nobody, '1', '', '3', 'upgrade')])

    def test_it_is_there_before_the_page_knows_that_it_is_over(self):
        seen, real = [], self.api._activity.add
        with mock.patch.object(self.api._activity, 'add', side_effect=lambda *a: (seen.append((self.api.getting_ready()['state'], len(self.api._list.news))), real(*a))):
            self.api.upgrade([self.fake, self.gone], None)
        self.assertEqual([s for s, _ in seen], ['working', 'working'])
        self.assertEqual(seen[0][1], 0, 'the list changes after it')

    def test_stopped(self):
        self.finder.meanwhile = lambda: self.finder.looks > 2 and self.api.stop_getting_ready()
        self.api.upgrade([self.gone, self.fake], None)
        self.assertEqual((self.api.getting_ready()['state'], self.seen('name', 'text')), ('stopped', [('gone', 'Nobody has a better one')]), 'only what was finished')

    def test_an_answer_later(self):
        self.cues('Fake.flac')
        self.api.upgrade([self.fake, self.gone], '1')
        self.assertEqual((self.api.getting_ready()['state'], self.seen('name', 'state')), ('almost', [('gone', 'failed')]))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.seen('name', 'state')), ('done', [('Fake', 'done'), ('gone', 'failed')]), 'each of them once')

    def keep(self):
        self.api.upgrade([self.fake], '1')
        self.assertEqual(self.api.getting_ready()['state'], 'almost')
        self.api.answer(self.fake, 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('done', []))

    def test_keep_old_because_of_the_cues(self):
        self.cues('Fake.flac')
        self.keep()

    def test_keep_old_because_it_is_another_version(self):
        self.other = True
        self.keep()

    def test_more_from_another_playlist(self):
        def more():
            self.finder.meanwhile = lambda: None
            self.api.upgrade([self.fake], '2')
        self.finder.meanwhile = more
        self.api.upgrade([self.gone], '1')
        self.assertCountEqual(self.seen('name', 'place'), [('Fake', '2'), ('gone', '1')])

    def test_soulseek_fails(self):
        def fails():
            self.finder.state, self.finder.text = 'problem', 'No connection'
        self.finder.meanwhile = fails
        self.api.upgrade([self.fake, self.gone], None)
        self.assertEqual(self.api.getting_ready()['state'], 'failed')
        self.assertCountEqual(self.seen('name', 'state', 'text'), [('Fake', 'failed', 'No connection'), ('gone', 'failed', 'No connection')])

    def test_soulseek_fails_while_one_waits_for_an_answer(self):
        """Nobody can answer that anymore, so it stays as it was too."""
        self.cues('Fake.flac')

        def fails():
            if any(t['state'] == 'found' for t in self.finder.tracks) and self.waits():
                self.finder.state, self.finder.text = 'problem', 'No connection'
        self.finder.meanwhile = fails
        more = self.add('More.flac', 'flac', '3', sound=DULL)
        self.api.library()
        self.api.upgrade([self.fake, more], None)
        self.assertEqual(self.api.getting_ready()['state'], 'failed')
        self.assertCountEqual(self.seen('name', 'text'), [('Fake', 'No connection'), ('More', 'No connection')])

    def test_two_weeks_later(self):
        """What can be undone is still there."""
        self.api.upgrade([self.fake, self.gone], None)
        self.assertCountEqual(self.seen('name'), ['Fake', 'gone'])
        self.reopened()
        later = time.time() + 2 * activity.WEEK
        with mock.patch.object(activity.time, 'time', lambda: later):
            self.ready('3')
        self.assertEqual(self.seen('name'), ['Sunday', 'Fake'])

    def test_the_library_does_not_take_it(self):
        with mock.patch.object(replace, 'put', side_effect=replace.NotThere('')):
            self.api.upgrade([self.fake], None)
        self.assertEqual(self.seen('state', 'path', 'text'), [('failed', self.fake, "It isn't in your rekordbox library")])

    def test_in_a_folder(self):
        """There it only goes to the new files, so there is nothing to undo."""
        self.api.scan(self.music)
        self.api.upgrade([self.fake, self.gone], None)
        self.assertEqual(self.seen('name', 'state', 'was', 'now', 'path', 'place'), [('Fake', 'done', '1', '3', '', None)])
        self.api.library()
        self.assertEqual(self.seen('name'), ['Fake'])

    def test_a_folder_that_was_opened_first(self):
        self.api.upgrade([self.fake], None)
        self.api = type(self.api)()
        self.api.scan(self.music)
        self.assertEqual((self.api._list.library, self.seen('name')), (None, ['Fake']))

    def good_mp3(self, *playlists):
        path = self.add('Small.mp3', 'libmp3lame', *playlists, kbps=320)
        self.api.library()
        return path

    def test_a_good_mp3_that_became_lossless(self):
        small = self.good_mp3('3')
        self.somebody('Small.mp3', 'Large.flac', 'flac')
        self.api.upgrade([small], '3')
        self.assertEqual(self.seen('name', 'state', 'was', 'now', 'path'), [('Small', 'done', '2', '3', os.path.join(self.music, 'Large.flac'))])

    def test_a_good_mp3_in_a_folder(self):
        small = self.good_mp3('3')
        self.somebody('Small.mp3', 'Large.flac', 'flac')
        self.api.scan(self.music)
        self.api.upgrade([small], None)
        self.assertEqual(self.seen('name', 'state', 'was', 'now'), [('Small', 'done', '2', '3')])

    def test_a_good_mp3_that_nobody_has_lossless(self):
        small = self.good_mp3('3')
        self.api.upgrade([small], None)
        self.assertEqual(self.seen('name', 'state', 'was', 'now', 'path', 'text'), [('Small', 'failed', '2', '', small, 'Nobody has it lossless')])

    def test_undo_in_one_of_two_playlists(self):
        """The same file was put into them one after the other."""
        self.api.upgrade([self.fake], '1')
        self.shrink('1')
        self.shrink('2')
        self.assertIsInstance(self.api.undo(os.path.join(self.music, 'Better.mp3'), ['1']), list)
        self.assertEqual([(e['name'], self.files_of(e)) for e in self.api.activity()][:2], [('Saturday', ['Better.mp3', 'Song.mp3']), ('Friday', ['Song.mp3', 'Good.mp3'])])
        self.assertEqual(self.seen('name')[2:], ['Fake'])

    def test_another_library(self):
        self.api.upgrade([self.fake], None)
        second = os.path.join(self.tmp, 'second.db')
        library.make(second).close()
        settings.save(library=second)
        self.api.library()
        self.assertEqual(self.api.activity(), [])
        settings.save(library=None)
        self.api.library()
        self.assertEqual(self.seen('name'), ['Fake'])

    def test_only_next_to_the_settings(self):
        real, written = files.write, []
        with mock.patch.object(files, 'write', side_effect=lambda path, text: (written.append(path), real(path, text))):
            self.api.upgrade([self.fake, self.gone], None)
            self.api.undo(self.there, None)
        self.assertIn(os.path.join(self.tmp, 'app', 'activity.json'), written)
        self.assertEqual([p for p in written if not p.startswith(self.tmp)], [])


class Gigs(Written):
    def test_a_copy(self):
        self.ready()
        e, = self.api.activity()
        self.assertEqual({k: v for k, v in e.items() if k not in ('id', 'when')},
                         dict(what='gig', state='done', name='Friday', place='1', was='', now='', path=f'Friday ({CDJ})', paths=[], text=CDJ, into='copy'))

    def test_what_it_was_for(self):
        self.ready(sound='MP3 320')
        self.assertEqual(self.seen('text'), ['MP3 320'])

    def test_undo_one_by_one(self):
        before = self.orders()
        self.ready(into='here')
        e, = self.api.activity()
        self.assertEqual((e['into'], sorted(self.files_of(e))), ('here', ['Better.aiff', 'Better.flac', 'Song.aiff']))
        self.assertLess(self.files_of(e).index('Better.aiff'), self.files_of(e).index('Better.flac'), 'the last one first')
        self.reopened()
        for path in e['paths']:
            self.assertIn(path, self.api.activity()[0]['paths'])
            self.assertIsInstance(self.api.undo(path, None), list)
            self.assertNotIn(path, [p for left in self.api.activity() for p in left['paths']])
        self.assertEqual((self.api.activity(), self.orders()), ([], before))

    def test_undo_all_for_an_mp3_gig_from_an_older_version(self):
        before = self.orders()
        self.shrink('1')
        self.reopened()
        e, = self.api.activity()
        self.assertEqual((e['into'], self.orders()[1:] != before[1:]), ('here', True), 'the better version went everywhere')
        for path in e['paths']:
            self.assertIsInstance(self.api.undo(path, [e['place']]), list)
        self.assertEqual((self.api.activity(), self.orders()), ([], before))

    def test_the_answer_comes_later(self):
        self.cues('11')
        self.ready(into='here')
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('almost', []))
        self.api.undo(os.path.join(self.music, 'Better.aiff'), None)
        self.api.answer(self.song, 'use')
        self.assertEqual(self.api.getting_ready()['state'], 'done')
        e, = self.api.activity()
        self.assertEqual(self.files_of(e), ['Song.aiff', 'Better.flac'], 'without the one that was taken back in between')

    def test_stopped(self):
        self.finder.meanwhile = self.api.stop_getting_ready
        self.ready()
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('stopped', []))

    def test_stopped_while_only_an_answer_is_left(self):
        self.cues('11')
        self.ready(into='here')
        self.api.stop_getting_ready()
        self.api.stop_getting_ready()
        self.assertEqual((self.api.getting_ready()['state'], self.seen('state', 'text')), ('stopped', [('failed', 'You stopped it')]), 'only once')
        self.assertEqual(self.files_of(self.api.activity()[0]), ['Better.aiff', 'Better.flac'], 'what is in the playlist already can be undone together')

    def test_stopped_halfway(self):
        real = replace.put

        def put(*args):
            self.api.stop_getting_ready()
            return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.ready(into='here')
        e, = self.api.activity()
        self.assertEqual((self.api.getting_ready()['state'], e['state'], e['text'], len(e['paths'])), ('stopped', 'failed', 'You stopped it', 1))

    def test_failed(self):
        with mock.patch.object(convert, 'check_space', side_effect=convert.NoSpace(2e9, 1e9)):
            self.api.get_ready('1', goal(into='here'))
        self.assertEqual(self.seen('state', 'name', 'into', 'text'), [('failed', 'Friday', 'here', self.api.getting_ready()['text'])])
        self.assertIn('not enough space', self.seen('text')[0])

    def test_an_error_after_a_stop(self):
        def fails(*_):
            self.api.stop_getting_ready()
            raise ValueError('x')
        with mock.patch.object(convert, 'check_space', fails):
            self.api.get_ready('1', goal(into='here'))
        self.assertEqual(self.api.activity(), [])


class NotAnswered(Written):
    """Something else starts, or the app closes, while only an answer is missing."""

    def setUp(self):
        super().setUp()
        self.more = self.add('More.flac', 'flac', '3', sound=DULL)
        self.api.library()

    def gig_waits(self):
        self.before = self.order('1')
        self.cues('11')
        self.ready(into='here')
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('almost', []))
        self.assertNotEqual(self.order('1'), self.before)

    def upgrade_waits(self):
        self.cues('Fake.flac')
        self.api.upgrade([self.fake], '2')
        self.assertEqual((self.waits(), self.api.activity()), ({'Fake.flac': 'new'}, []))

    def says_so_and_goes_back(self):
        e, = [e for e in self.api.activity() if e['text'] == 'Not answered']
        self.assertEqual((e['what'], e['state'], e['name'], e['place'], self.files_of(e)), ('gig', 'failed', 'Friday', '1', ['Better.aiff', 'Better.flac']))
        for path in e['paths']:
            self.assertIsInstance(self.api.undo(path, [e['place']]), list)
        self.assertEqual((self.order('1'), 'Not answered' in self.seen('text')), (self.before, False))

    def test_a_gig_and_then_an_upgrade(self):
        self.gig_waits()
        self.assertEqual(self.api.upgrade([self.more], '3'), '')
        self.says_so_and_goes_back()

    def test_a_gig_and_then_another_gig(self):
        self.gig_waits()
        self.ready('3')
        self.says_so_and_goes_back()

    def test_a_gig_and_then_the_app_closes(self):
        self.gig_waits()
        self.api._leave()
        self.api._leave()
        self.assertEqual(self.api.getting_ready()['state'], 'stopped')
        self.reopened()
        self.says_so_and_goes_back()

    def test_a_gig_and_then_another_library(self):
        self.gig_waits()
        second = os.path.join(self.tmp, 'second.db')
        library.make(second).close()
        settings.save(library=second)
        self.api.library()
        self.assertEqual((self.api.activity(), self.api.getting_ready()['state']), ([], 'idle'), 'the line belongs to the old one')
        settings.save(library=None)
        self.api.library()
        self.says_so_and_goes_back()

    def test_the_same_library_again_ends_nothing(self):
        self.gig_waits()
        self.api.library()
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('almost', []))

    def test_an_upgrade_and_then_a_gig(self):
        self.upgrade_waits()
        self.ready('3', player=NEW)
        self.assertEqual([(e['what'], e['state'], e['name'], e['place'], e['path']) for e in self.api.activity() if e['text'] == 'Not answered'], [('upgrade', 'failed', 'Fake', '2', self.fake)])
        self.finder.asked.clear()
        self.api.upgrade([self.fake], '2')
        self.assertEqual((self.waits(), self.finder.asked), ({'Fake.flac': 'new'}, []), 'it asks at once')

    def test_what_does_not_start_ends_nothing(self):
        self.gig_waits()
        self.login = None
        self.assertEqual((self.api.upgrade([self.more], '3'), self.api.get_ready('3', goal())), ('login', 'login'))
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('almost', []))

    def test_the_app_closes_while_an_upgrade_works(self):
        """It is stopped, and what it asked until then is written down when it is over."""
        self.cues('Fake.flac')
        self.finder.meanwhile = lambda: self.waits() and self.api._leave()
        self.api.upgrade([self.fake, self.more], None)
        self.assertEqual((self.api.getting_ready()['state'], self.api.activity()), ('almost', []))
        self.api._leave()
        self.assertEqual(self.seen('name', 'text'), [('Fake', 'Not answered')])

    def test_one_that_is_over_is_not_written_down_again(self):
        self.api.upgrade([self.fake], None)
        self.api._leave()
        self.assertEqual((self.api.getting_ready()['state'], self.seen('state')), ('done', ['done']))


if __name__ == '__main__':
    unittest.main()
