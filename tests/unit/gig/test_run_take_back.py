"""python -m unittest - Undo of a Good or Fake while a run is just doing something with the track."""
import os
import unittest

from check import realquality as q
from tests.pretend.gig import Direct


class TakeBack(Direct):
    def answered(self, what, steps=(), **more):
        """-> the run after the answer, before it goes on"""
        self.old = self.wav('Unsure.wav')
        self.old.update(verdict=q.CHECK, level=160)
        r = self.begin(self.old, steps=steps, into='here', **more)
        r.work()
        r.answer(self.old['path'], what)
        return r

    def asks_again(self, r):
        self.assertEqual((r.state, self.rows(r, 'state', 'ask', 'text', 'new')), ('almost', {'Unsure.wav': ('ask', 'sound', 'Hard to tell', '')}))
        self.assertEqual([d for d in self.api.done if d[0] in ('Replaced', 'Converted')], [])

    def test_while_the_new_one_is_compared(self):
        for same in (True, False):
            with self.subTest(same=same):
                r = self.answered('fake')
                self.found(self.old, self.track('Better.mp3'))
                self.api.over()
                self.api._same = lambda *_, r=r, same=same: r.take_back(self.old['path']) or same
                r.work()
                self.asks_again(r)
                self.api.opened()

    def test_right_before_it_goes_into_the_playlist(self):
        r = self.answered('good')
        self.api.converted[self.old['path']] = self.track('Unsure.aiff', 'AIFF lossless')
        self.api.entering = lambda: r.status()['tracks'][0]['ask'] or r.take_back(self.old['path'])
        r.work()
        self.asks_again(r)

    def test_while_it_waits_for_rekordbox(self):
        r = self.answered('good', [lambda: r.take_back(self.old['path'])])
        self.api.converted[self.old['path']] = self.track('Unsure.aiff', 'AIFF lossless')
        self.closed = False
        r.work()
        self.asks_again(r)

    def test_a_moved_file(self):
        """As the track itself, as the better one, and as the one that is in the playlist now."""
        r = self.answered('good')
        t = r._all()[0]
        t.new = dict(t.r, path='C:/new.wav')
        r.follow('c:/NEW.wav', 'D:/new.wav')
        self.assertEqual((t.new['path'], t.r['path'], r.heard(self.old['path'])), ('D:/new.wav', self.old['path'], self.old['path']))
        r.follow(self.old['path'], 'D:/old.wav')
        self.assertEqual((r.heard(self.old['path']), r.heard('D:/old.wav'), t.path), (None, 'D:/old.wav', 'D:/old.wav'))
        t.r['path'] = 'D:/put in.wav'
        r.follow('D:/put in.wav', 'E:/back.wav')
        self.assertEqual((r.heard('D:/old.wav'), t.path), ('E:/back.wav', 'D:/old.wav'))

    def test_whether_work_has_to_start_again(self):
        for state, wanted in (('working', False), ('rekordbox', False), ('almost', True), ('done', True)):
            r = self.answered('good')
            r.state = state
            self.assertIs(r.take_back(self.old['path']), wanted, state)
            self.assertEqual(r.state, 'working' if wanted else state)

    def test_only_what_it_asked_and_while_it_is_there(self):
        r = self.answered('good')
        for state, wanted in (('working', self.old['path']), ('done', self.old['path']), ('stopped', None), ('failed', None)):
            r.state = state
            self.assertEqual(r.heard(self.old['path']), wanted, state)
        r.state, r.gone = 'done', True
        self.assertIsNone(r.heard(self.old['path']))
        r.state = 'almost'
        r.take_back(self.old['path'])
        self.assertIsNone(r.heard(self.old['path']), 'it asks already')


if __name__ == '__main__':
    unittest.main()
