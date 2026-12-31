"""python -m unittest - an upgrade of single tracks: more tracks join it, and it looks for them one by one."""
import os
import unittest
from unittest import mock

from library import replace
from tests.pretend.gig import Direct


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

    def go(self, *steps, more=()):
        """steps: what happens each time that it waits. Then the second one isn't found. more: what else was replaced -> how it was at each of those moments"""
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
        self.assertEqual([d for d in self.api.done if d[0] in ('Replaced', 'stop the search')], [('Replaced', 'Old.mp3', 'New.mp3', None), *more])
        return self.seen

    def test_it_goes_in(self):
        self.assertEqual(self.go(), [('working', '', ['Old.mp3'])])
        self.assertEqual(self.r._stop.waits, [.5])

    def test_one_that_was_downloaded_as_a_new_track_meanwhile(self):
        """It takes that one, doesn't wait until everything is looked for, and leaves alone what is found after that."""
        typed = self.track('Typed.mp3')['path']
        seen = self.go(lambda: self.api.memory.keep(self.more['path'], 'found', typed), lambda: self.found(self.more, self.track('Late.mp3')), more=[('Replaced', 'More.mp3', 'Typed.mp3', None)])
        self.assertEqual([names for _, _, names in seen], [['Old.mp3'], *[['Old.mp3', 'More.mp3']] * 2])
        self.assertEqual(self.rows(self.r, 'text'), {'Old.mp3': '', 'More.mp3': ''})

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
