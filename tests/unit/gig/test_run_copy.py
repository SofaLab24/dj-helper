"""python -m unittest - a playlist gets ready as a copy: one step after the other, and what the owner answers."""
import os
import unittest
from unittest import mock

from check import realquality as q
from gig import copies
from tests.pretend.gig import CDJ, Direct


class MakingIt(Direct):
    def test_a_track_is_ready_as_soon_as_its_file_is(self):
        one, two, unsure = self.wav('One.wav'), self.wav('Two.wav'), self.track('Unsure.mp3', verdict=q.CHECK, level=160)
        r, seen = self.begin(self.track('Good.mp3'), one, two, unsure), []

        def meanwhile():
            seen.append((self.rows(r, 'state'), r.status()['done'], r.status()['total']))
            self.api.copy.ready.add(one['path'])
            seen.append((self.rows(r, 'state'), r.status()['done'], r.status()['total']))
        self.api.copy.meanwhile = meanwhile
        r.work()
        rows = {'One.wav': 'converting', 'Two.wav': 'converting', 'Unsure.mp3': 'ask'}
        self.assertEqual(seen, [(rows, 0, 3), ({**rows, 'One.wav': 'ready'}, 1, 3)])
        self.assertEqual((r.state, self.rows(r, 'state')), ('almost', {'One.wav': 'ready', 'Two.wav': 'ready', 'Unsure.mp3': 'ask'}))
        self.api.copy.ready.clear()
        self.api.copy.meanwhile = lambda: seen.append(self.rows(r, 'state'))
        self.assertTrue(r.answer(unsure['path'], 'good'))
        r.work()
        self.assertEqual((seen[-1]['One.wav'], r.state), ('ready', 'done'), 'the second time it is not converted again')

    def test_a_better_one_that_can_not_be_converted(self):
        """It goes along as it is, also when the copy is made again after an answer."""
        old, unsure, better = self.fake(), self.track('Unsure.mp3', verdict=q.CHECK, level=160), self.flac()
        self.found(old, better)
        self.api.over()
        self.api.copy.why = {better['path']: 'broken'}
        r = self.begin(old, unsure)
        r.work()
        self.assertEqual(self.rows(r, 'state', 'text', 'new')['Old.mp3'], ('ready', "It can't be converted, so it goes along as it is", better['path']))
        r.answer(unsure['path'], 'good')
        r.work()
        self.assertEqual(self.api.plans, [{'Better.flac': '.aiff', 'Unsure.mp3': ''}, {'Better.flac': '', 'Unsure.mp3': ''}])

    def test_a_better_one_that_plays_as_it_is(self):
        old = self.fake()
        self.found(old, self.track('New.mp3'))
        self.api.over()
        self.begin(old).work()
        self.assertEqual(self.api.plans, [{'New.mp3': ''}])
        self.assertEqual(self.api.of, [os.path.normcase(old['path'])], 'the path in the playlist, not the found file')

    def test_the_copy_can_not_be_made(self):
        self.api.before_copy = mock.Mock(side_effect=copies.Problem('There is a folder with this name'))
        r = self.begin(self.wav())
        r.work()
        self.assertEqual((r.state, r.text), ('failed', 'There is a folder with this name'))

    def test_only_a_copy_has_a_name(self):
        r = self.begin(self.wav())
        self.assertEqual((r.status()['folder'], r.status()['login']), (f'Friday ({CDJ})', False), 'from the start')
        self.assertEqual(self.begin(self.wav(), into='here').status()['folder'], '')

    def test_saved_reasons_for_a_copy(self):
        kept, nobody, mp3, missing, unsure = (self.fake('Kept.mp3'), self.fake('Nobody.mp3'), self.track('Good.mp3'),
                                              self.track('Gone.wav', 'WAV lossless', bits=16), self.track('Unsure.flac', 'FLAC lossless', verdict=q.CHECK, level=160))
        self.api.memory.rest(kept['path'], 'You kept the old one')
        self.api.memory.rest(mp3['path'], 'You kept the old one')
        spare = self.track('Spare.mp3')
        self.found(nobody, spare)
        self.api.over()
        self.api.copy.why = {missing['path']: 'missing'}
        r = self.begin(kept, nobody, mp3, missing, unsure, sound='Lossless')
        r.work()
        self.assertEqual(self.api.left, [
            dict(path=kept['path'], new='', text='You kept the old one', mark='fake'),
            dict(path=nobody['path'], new=spare['path'], text="Nobody has it lossless, so it's an MP3 320 now", mark='good'),
            dict(path=mp3['path'], new='', text='You kept the old one', mark='good'),
            dict(path=missing['path'], new='', text="Your file is gone, so it isn't in the copy", mark='broken'),
        ], 'in the order of the run, without open questions')


class Answers(Direct):
    CUES = 'Has 2 cues, and they stay with the old track'

    def asked(self, new=True, cues='', none='', state='almost'):
        r = self.begin(old := self.fake())
        t = r._tracks[os.path.normcase(old['path'])]
        t.new, t.cues, t.none = self.track('New.mp3') if new else None, cues, none
        r._ask(t, cues or 'May be another version')
        r.state = state
        return r, old['path']

    def test_what_the_row_says_after_an_answer(self):
        for answer, more, wanted in (('keep', dict(cues=self.CUES), ('ready', 'You kept the old one', '')),
                                     ('keep', {}, ('waiting', 'You kept the old one', '')),
                                     ('keep', dict(new=False, cues=self.CUES, none='Nobody has a better one'), ('ready', 'Nobody has a better one', '')),
                                     ('use', dict(cues=self.CUES), ('waiting', '', 'New.mp3')),
                                     ('use', dict(new=False, none='Nobody has a better one'), ('waiting', 'Nobody has a better one', ''))):
            r, path = self.asked(**more)
            r.answer(path, answer)
            row, = r.status()['tracks']
            self.assertEqual((row['state'], row['text'], os.path.basename(row['new']), row['ask']), (*wanted, ''), (answer, more))

    def test_use_new_forgets_that_the_old_one_was_kept(self):
        for new, wanted in ((True, False), (False, True)):          # without a new one, it was only about converting
            r, path = self.asked(new=new)
            self.api.memory.rest(path, 'You kept the old one')
            r.answer(path, 'use')
            self.assertIs(self.api.memory.kept(path), wanted, new)

    def test_what_it_says_after_good_or_fake(self):
        for answer in ('good', 'fake'):
            unsure = self.track('Unsure.mp3', verdict=q.CHECK, level=160)
            r = self.begin(unsure)
            self.assertEqual(self.rows(r, 'state', 'text', 'ask'), {'Unsure.mp3': ('ask', 'Hard to tell', 'sound')})
            r.answer(unsure['path'], answer)
            self.assertEqual(self.rows(r, 'state', 'text', 'ask'), {'Unsure.mp3': ('waiting', '', '')}, answer)

    def test_whether_the_work_has_to_start_again(self):
        for state, wanted, then in (('almost', True, 'working'), ('working', False, 'working'), ('rekordbox', False, 'rekordbox'), ('stopped', False, 'stopped')):
            r, path = self.asked(state=state)
            self.assertIs(r.answer(path, 'use'), wanted, state)
            self.assertEqual(r.state, then)

    def test_only_answers_to_a_question(self):
        r, path = self.asked()
        self.assertEqual([r.asks(path, answer) for answer in ('use', 'keep', 'good')], [True, True, False])
        self.assertIs(r.asks(None, 'use'), False)
        r.answer(path, 'use')
        self.assertIs(r.asks(path, 'use'), False, 'it was answered already')


if __name__ == '__main__':
    unittest.main()
