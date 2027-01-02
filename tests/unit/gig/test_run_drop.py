"""python -m unittest - Stop for the last track of an upgrade: it ends right then, however long the run would sleep."""
import os
import threading
import unittest
from unittest import mock

from gig import plan, run
from library import replace
from tests.pretend.gig import Direct

LONG = 1000                                         # seconds. Nobody waits that long, so only Stop can end it


class TheLastOne(Direct):
    def setUp(self):
        super().setUp()
        for name in ('LOOK', 'ASK'):
            patch = mock.patch.object(run, name, LONG)
            patch.start()
            self.addCleanup(patch.stop)

    def asleep(self, r):
        """Works in a thread of its own, like in the app. -> the thread, which sleeps now or is just about to"""
        begun, real = threading.Event(), threading.Event()

        def wait(seconds, wait=real.wait):
            begun.set()
            return wait(seconds)
        real.wait, r._wake = wait, real
        thread = threading.Thread(target=r.work, daemon=True)
        thread.start()
        self.assertTrue(begun.wait(20))
        return thread

    def ends(self, thread, act):
        act()
        thread.join(20)
        self.assertFalse(thread.is_alive(), 'it sleeps on')

    def found_one(self):
        old, new = self.fake(), self.track('New.mp3')
        self.found(old, new)
        return old

    def everywhere(self):
        """Same file everywhere, which waits in another place than an upgrade."""
        old, new = self.fake(), self.track('New.mp3')
        return new, run.Run(self.api, dict(id='1', name=''), [(new, [old])], dict(sound=plan.SAME, player='', into='here'))

    def test_while_it_waits_for_rekordbox(self):
        self.closed, old = False, self.found_one()
        self.api.over()
        new, other = self.everywhere()
        for path, r in ((old['path'], self.upgrade(old)), (new['path'], other)):
            with self.subTest(os.path.basename(path)):
                thread = self.asleep(r)
                self.assertEqual((r.state, r.text), ('rekordbox', replace.OPEN))
                self.ends(thread, lambda: r.drop(path))
                self.assertEqual((r.state, r.text, r.status()['tracks']), ('done', '', []))

    def test_while_it_is_looked_for(self):
        old = self.fake()
        self.api.found[old['path']] = dict(state='downloading', text='', new='')
        r = self.upgrade(old)
        self.ends(self.asleep(r), lambda: r.drop(old['path']))
        self.assertEqual((r.state, self.api.done[-1]), ('done', ('stop the search',)))

    def test_stop_all_and_one_more_wake_it_too(self):
        self.closed, old = False, self.found_one()
        self.api.over()
        r = self.upgrade(old)
        self.ends(self.asleep(r), r.stop)
        self.assertEqual(r.state, 'stopped')
        second, r = self.fake('Second.mp3'), self.upgrade(old)
        self.api.found[second['path']] = dict(state='not found', text='', new='')
        thread = self.asleep(r)
        self.closed = True
        self.ends(thread, lambda: r.join([second]))
        self.assertEqual(self.rows(r, 'state'), {'Old.mp3': 'ready', 'Second.mp3': 'ready'})

    def test_an_answer_wakes_it_too(self):
        self.closed, self.api.same, old = False, False, self.found_one()
        new = self.track('Made.aiff', 'AIFF lossless', bits=16)
        wav = self.wav()
        self.api.converted[wav['path']] = new
        self.api.over()
        r = self.begin(old, wav, into='here')
        thread = self.asleep(r)
        self.assertEqual(self.rows(r, 'ask'), {'Old.mp3': 'new', 'High.wav': ''})
        self.closed = True
        self.ends(thread, lambda: r.answer(old['path'], 'keep'))
        self.assertEqual(r.state, 'done')

    def test_the_bar_does_not_come_back(self):
        """Stop comes right after the run saw that rekordbox is open, and before it says so."""
        new, other = self.everywhere()
        old = self.found_one()
        self.api.over()
        for path, r in ((new['path'], other), (old['path'], self.upgrade(old))):
            with self.subTest(os.path.basename(path)):
                r._wake, said = mock.Mock(wait=lambda _: said.append((r.state, r.text))), []

                def is_closed():
                    r.drop(path)
                    return False
                with mock.patch.object(replace, 'is_closed', is_closed):
                    r.work()
                self.assertNotIn(('rekordbox', replace.OPEN), said)
                self.assertEqual((r.state, r.text), ('done', ''))

    def test_it_says_so_while_it_still_cleans_up(self):
        """A check of the file can take some seconds to end, and until then the app can't start anything else."""
        old, seen = self.fake(), []
        self.api.found[old['path']] = dict(state='checking', text='', new='')
        over = self.fake('Over.mp3')
        self.api.found[over['path']] = dict(state='not found', text='', new='')
        r = self.upgrade(old, over)
        self.api.stop_better = lambda path=None: seen.append((r.working(), self.rows(r, 'state')))
        self.ends(self.asleep(r), lambda: r.drop(old['path']))
        self.assertEqual((seen, self.rows(r, 'state')), ([(True, {'Over.mp3': 'ready', 'Old.mp3': 'stopping'})], {'Over.mp3': 'ready'}))

    def test_it_sleeps_again_after_it_woke(self):
        r = self.upgrade(self.fake())
        r._wake = threading.Event()
        r._wake.set()
        r._sleep(LONG)
        self.assertFalse(r._wake.is_set(), 'or it would never rest')

    def test_the_others_are_enough_to_see(self):
        old, second = self.fake(), self.fake('Second.mp3')
        for r in (old, second):
            self.api.found[r['path']] = dict(state='looking', text='', new='')
        r = self.upgrade(old, second)
        thread = self.asleep(r)
        r.drop(old['path'])
        self.assertEqual(self.rows(r, 'state'), {'Second.mp3': 'looking'})
        self.ends(thread, lambda: r.drop(second['path']))


if __name__ == '__main__':
    unittest.main()
