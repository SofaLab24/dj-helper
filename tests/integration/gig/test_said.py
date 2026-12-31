"""python -m unittest - what the owner says about a track: in the list, for a gig, and in the next one."""
import os
import unittest
from unittest import mock

import settings
from gig import convert
from tests.pretend.gig import CDJ, DULL, Gig, goal
from tests.sounds import write as encode

SUNDAY = f'Sunday ({CDJ})'


class Said(Gig):
    """Unsure.wav is in Sunday, behind Good.wav and Song.wav."""

    def setUp(self):
        super().setUp()
        self.path = self.unsure()

    def marks(self, path=None):
        r = self.api._list.rows[path or self.path]
        return r['said'], r['state'], r['bars']

    def plan(self):
        return next(t['do'] for t in self.api.plan('3', goal())['tracks'] if t['path'] == self.path)

    # in the list

    def test_the_list_knows_it_at_once_and_after_another_check(self):
        for what, bars in (('good', '3'), ('fake', self.marks()[2][1:])):
            self.assertEqual(self.api.answer(self.path, what)['rows'], [dict(path=self.path, said=what, state=what, bars=bars)])
            self.assertEqual(self.marks(), (what, what, bars))
            self.api.library()
            self.assertEqual(self.marks(), (what, what, bars), 'another check')
            self.reopened()
            self.assertEqual(self.marks(), (what, what, bars), 'the app was closed')

    def test_taking_it_back(self):
        was = self.marks()
        self.api.answer(self.path, 'good')
        self.assertEqual(self.api.answer(self.path, '')['rows'], [dict(path=self.path, said='', state='unsure', bars=was[2])])
        self.reopened()
        self.assertEqual(self.marks(), was)

    def test_a_changed_file_is_asked_about_again(self):
        self.api.answer(self.path, 'good')
        encode(self.path, 'pcm_s16le', DULL, sr=22050)
        self.api.library()
        self.assertEqual(self.marks()[0], '')

    def test_only_a_track_of_the_list_that_can_be_heard(self):
        cut = self.add('Cut.wav', 'pcm_s16le', '3')
        self.api.library()
        self.api._list.rows[cut]['stops'] = 3
        for path in (cut, self.gone, self.better, 'C:/Windows/notepad.exe', '', None):
            for what in ('good', 'fake', ''):
                self.assertEqual(self.api.answer(path, what)['rows'], [], path)
        self.assertEqual(self.api.answer(self.path, 'great')['rows'], [])
        self.assertFalse(os.path.exists(settings.beside('said.json')))

    def test_a_fake_that_is_good_is_not_upgraded(self):
        self.api.answer(self.fake, 'good')
        self.api.upgrade([self.fake], None)
        self.assertEqual((self.finder.asked, self.api.getting_ready()['state']), ([], 'idle'))

    def test_one_that_is_fake_is_upgraded(self):
        self.api.upgrade([self.path], None)
        self.assertEqual(self.finder.asked, [])
        self.api.answer(self.path, 'fake')
        self.api.upgrade([self.path], None)
        self.assertEqual(self.finder.asked, ['Unsure.wav'])

    # for a gig

    def test_the_gig_does_not_ask_again(self):
        self.assertEqual(self.plan(), 'ask')
        self.api.answer(self.path, 'good')
        self.assertEqual(self.plan(), 'aiff')
        self.assertEqual((self.ready('3')['state'], self.names(of=SUNDAY), self.finder.asked), ('done', ['Good.wav', 'Song.aiff', 'Unsure.aiff'], []))

    def test_the_list_and_the_next_gig_know_the_answer(self):
        self.ready('3')
        self.assertEqual(self.waits(), {'Unsure.wav': 'sound'})
        self.assertEqual([r['state'] for r in self.api.answer(self.path, 'good')['rows']], ['good'])
        self.assertEqual((self.marks()[:2], self.api.getting_ready()['state']), (('good', 'good'), 'done'))
        self.reopened()
        self.assertEqual((self.marks()[:2], self.ready('3', sound='MP3 320')['state']), (('good', 'good'), 'done'))

    def test_it_is_remembered_before_the_login(self):
        self.ready('3')
        self.login = None
        self.assertEqual((self.api.answer(self.path, 'fake')['login'], self.marks()[0], self.waits()), (True, 'fake', {'Unsure.wav': 'sound'}))
        self.reopened()
        self.assertEqual(self.marks()[0], 'fake')

    def test_no_login_for_the_list_alone(self):
        self.login = None
        self.assertEqual([r['state'] for r in self.api.answer(self.path, 'fake')['rows']], ['fake'])

    def test_taking_it_back_is_only_for_the_list(self):
        self.ready('3')
        self.api.answer(self.path, '')
        self.assertEqual((self.waits(), self.api.getting_ready()['state']), ({'Unsure.wav': 'sound'}, 'almost'))

    def test_taking_it_back_has_to_wait_when_the_gig_never_asked(self):
        self.api.answer(self.path, 'fake')
        said = []
        self.finder.meanwhile = lambda: said.append((self.api.answer(self.path, ''), self.marks()[0]))
        self.ready('3')
        self.assertEqual(set(said), {('DJ Helper is getting Sunday ready. Wait until it is finished, or stop it', 'fake')})
        self.assertEqual([r['said'] for r in self.api.answer(self.path, '')['rows']], [''], 'it is finished')
        self.assertEqual(self.api.getting_ready()['state'], 'done')

    def test_why_it_was_not_searched(self):
        for alone, why in ((True, 'Not searched, because you pressed Skip'), (False, 'Log in to Soulseek to look for a better one')):
            self.api.answer(self.path, '')
            self.login = ('me', 'x')
            self.ready('3')
            if not alone:       # logged out after the answer
                with mock.patch.object(self.api, '_logged_in', side_effect=[True, False]):
                    self.api.answer(self.path, 'fake')
            else:
                self.api.answer(self.path, 'fake', True)
            self.assertEqual((self.api.getting_ready()['state'], self.row(self.path)['text'], self.finder.asked), ('done', why, []))

    def test_the_copy_shows_the_answer(self):
        self.api.answer(self.path, 'good')
        self.ready('3')
        self.reopened()
        r = self.api.copy_tracks(SUNDAY)[2]
        self.assertEqual((r['name'], r['said'], r['state'], r['bars']), ('Unsure.aiff', 'good', 'good', '3'))

    def test_a_converted_track_has_the_answer_of_its_original(self):
        self.ready('3', into='here')
        self.api.answer(self.path, 'good')
        self.assertEqual(self.order('3'), ['Good.wav', 'Song.aiff', 'Unsure.aiff'])
        new = os.path.join(self.music, 'Unsure.aiff')
        self.assertEqual(self.marks(new), ('good', 'good', '3'))
        self.reopened()
        self.assertEqual((self.marks(new)[0], self.ready('3', into='here')['state']), ('good', 'done'), 'it is not asked about again')

    def test_undo_of_a_converted_track_keeps_the_answer(self):
        self.api.answer(self.path, 'good')
        self.ready('3', into='here')
        self.api.undo(os.path.join(self.music, 'Unsure.aiff'), None)
        self.assertEqual((self.order('3')[2], self.marks()[0]), ('Unsure.wav', 'good'))
        self.assertEqual(self.api._checked.said(os.path.join(self.home, 'Unsure.aiff')), 'good', 'it went back to the new files')

    def test_a_better_one_has_no_answer(self):
        self.somebody('Unsure.wav', 'Sure.wav', 'pcm_s16le')
        self.api.answer(self.path, 'fake')
        self.ready('3', into='here')
        self.assertEqual((self.order('3')[2], self.marks(os.path.join(self.music, 'Sure.wav'))[:2]), ('Sure.wav', ('', 'good')))

    def test_a_better_one_that_is_fake_for_the_owner_is_not_used_again(self):
        self.api.answer(self.path, 'fake')
        self.somebody('Unsure.wav', 'Sure.wav', 'pcm_s16le')
        self.ready('3')
        new = self.api._memory().get(self.path, 'found')
        self.assertEqual(self.api._found_before(self.path)['said'], '')
        self.api._checked.say(new, 'fake')
        self.assertEqual(self.api._found_before(self.path)['said'], 'fake')
        self.finder.asked.clear()
        self.ready('3')
        self.assertEqual(self.finder.asked, ['Unsure.wav'])

    def test_an_answer_in_the_list_does_not_disturb_the_work(self):
        self.finder.meanwhile = lambda: self.marks(self.fake)[0] or self.api.answer(self.fake, 'good')
        self.assertEqual((self.ready()['state'], self.names()), ('done', ['Good.wav', 'Song.aiff', 'Better.aiff']))
        self.assertEqual(self.marks(self.fake)[0], 'good')

    def test_an_answer_while_the_track_is_converted(self):
        real = convert.one

        def one(*job):
            self.api.answer(self.song, 'fake')
            return real(*job)
        with mock.patch.object(convert, 'one', one):
            self.assertEqual((self.ready('2')['state'], self.names(of=f'Saturday ({CDJ})')), ('done', ['Song.aiff', 'Better.aiff']))
        self.assertEqual((self.marks(self.song)[1], self.finder.asked), ('fake', ['Fake.flac']))


if __name__ == '__main__':
    unittest.main()
