"""python -m unittest - Undo of a Good or Fake that a gig asked for."""
import os
import unittest
from unittest import mock

from check import realquality as q
from gig import convert
from tests.pretend.gig import CDJ, DULL, Gig

SUNDAY = f'Sunday ({CDJ})'
ASKS = {'Unsure.wav': 'sound'}


class TakeBack(Gig):
    """Unsure.wav is in Sunday, behind Good.wav and Song.wav."""

    def setUp(self):
        super().setUp()
        self.path = self.unsure()

    def state(self):
        return self.api.getting_ready()['state']

    def gigs(self):
        return [e['state'] for e in self.api.activity() if e['what'] == 'gig']

    def test_after_the_gig_is_ready(self):
        self.ready('3')
        self.api.answer(self.path, 'good')
        self.assertEqual((self.state(), self.names(of=SUNDAY)[2], self.gigs()), ('done', 'Unsure.aiff', ['done']))
        self.assertEqual(self.api.answer(self.path, '')['gig'], True)
        self.assertEqual((self.state(), self.waits(), self.names(of=SUNDAY)[2]), ('almost', ASKS, 'Unsure.wav'))
        self.assertEqual((self.row(self.path)['text'], self.api._list.rows[self.path]['state']), (self.api._list.rows[self.path]['reason'], 'unsure'))
        self.assertEqual((self.gigs(), self.api.copies()[0]['state']), ([], 'unfinished'))
        self.api.answer(self.path, 'good')
        self.assertEqual((self.state(), self.names(of=SUNDAY)[2], self.gigs()), ('done', 'Unsure.aiff', ['done']), 'once in Activity')

    def test_after_a_better_one_was_found(self):
        self.somebody('Unsure.wav', 'Sure.wav', 'pcm_s16le')
        self.ready('3')
        self.api.answer(self.path, 'fake')
        self.assertEqual(self.names(of=SUNDAY)[2], 'Sure.wav')
        self.api.answer(self.path, '')
        self.assertEqual((self.state(), self.waits(), self.row(self.path)['new'], self.names(of=SUNDAY)[2]), ('almost', ASKS, '', 'Unsure.wav'))
        self.api.answer(self.path, 'good')
        self.assertEqual((self.state(), self.names(of=SUNDAY)[2]), ('done', 'Unsure.aiff'))

    def test_while_it_is_searched(self):
        self.ready('3')
        self.finder.meanwhile = lambda: self.waits() or self.api.answer(self.path, '')
        self.api.answer(self.path, 'fake')
        self.assertEqual((self.finder.asked, self.finder.stops), (['Unsure.wav'], 1), 'nothing else needs the search')
        self.assertEqual((self.state(), self.waits(), self.names(of=SUNDAY)[2]), ('almost', ASKS, 'Unsure.wav'))

    def test_a_search_for_others_goes_on(self):
        dull = self.add('Dull.flac', 'flac', '3', sound=DULL)
        self.somebody('Dull.flac', 'Shiny.flac', 'flac')
        self.api.library()
        self.api.answer(dull, 'good')
        self.ready('3')
        gig, back = self.api._gig, []
        gig._tracks[os.path.normcase(dull)].r['said'] = ''        # both are looked for at the same time
        gig._tracks[os.path.normcase(dull)].state = 'waiting'
        self.finder.meanwhile = lambda: back or back.append(self.api.answer(self.path, ''))
        self.api.answer(self.path, 'fake')
        self.assertEqual((sorted(self.finder.asked), self.finder.stops), (['Dull.flac', 'Unsure.wav'], 0))
        self.assertEqual((self.state(), self.waits(), self.names(of=SUNDAY)), ('almost', ASKS, ['Good.wav', 'Song.aiff', 'Unsure.wav', 'Shiny.aiff']))

    def test_while_it_is_converted(self):
        self.ready('3')
        real, back = convert.one, []

        def one(*job):
            back or back.append(self.api.answer(self.path, ''))
            return real(*job)
        with mock.patch.object(convert, 'one', one):
            self.api.answer(self.path, 'good')
        self.assertEqual((len(back), self.state(), self.waits(), self.names(of=SUNDAY)[2]), (1, 'almost', ASKS, 'Unsure.wav'))

    def test_when_the_new_one_is_in_the_playlist(self):
        self.ready('3', into='here')
        self.api.answer(self.path, 'good')
        self.api._list.rows[self.path] = dict(self.api._list.results[0], path=self.path)        # like when another playlist has the old one
        self.assertEqual(self.api.answer(self.path, ''), 'The new one is in the playlist already. Undo is in its row')
        self.assertEqual((self.state(), self.order('3')[2], self.api._checked.said(self.path)), ('done', 'Unsure.aiff', 'good'))

    def test_when_the_gig_was_undone_or_its_copy_deleted(self):
        for into in ('copy', 'here'):
            self.ready('3', into=into)
            self.api.answer(self.path, 'good')
            if into == 'copy':
                self.assertEqual(self.api.delete_copy(SUNDAY), {})
            else:
                self.api.undo(os.path.join(self.music, 'Unsure.aiff'), None)
            now = self.api.answer(self.path, '')
            self.assertEqual((now['gig'], now['rows'][0]['said'], self.state(), self.listed(of=SUNDAY)), (False, '', 'done', None), into)

    def test_together_with_skip(self):
        self.ready('3')
        self.login = None
        self.api.answer(self.path, 'fake', True)
        self.assertEqual(self.state(), 'done')
        self.api.answer(self.path, '')
        self.assertEqual((self.state(), self.api.answer(self.path, 'fake')['login'], self.waits()), ('almost', True, ASKS), 'the login is needed again')

    def test_after_skip_is_taken_back_the_others_are_searched_too(self):
        other = self.add('Other.wav', 'pcm_s16le', '3', sr=22050)
        self.somebody('Other.wav', 'Sure.wav', 'pcm_s16le')
        self.api.library()
        self.ready('3')
        self.login = None
        self.api.answer(self.path, 'fake', True)
        self.api.answer(other, 'fake')
        self.assertEqual((self.state(), self.row(other)['text']), ('done', 'Not searched, because you pressed Skip'))
        self.api.answer(self.path, '')
        self.assertEqual(self.row(other)['text'], 'Log in to Soulseek to look for a better one')
        self.login = ('me', 'x')
        self.api.answer(self.path, 'fake')
        self.assertEqual((self.state(), sorted(self.finder.asked), self.row(other)['text']), ('done', ['Other.wav', 'Unsure.wav'], ''))
        self.assertEqual(self.names(of=SUNDAY), ['Good.wav', 'Song.aiff', 'Unsure.aiff', 'Sure.wav'])

    def test_after_skip_is_taken_back_one_that_was_converted_is_replaced(self):
        """With Change it, the fake is in the playlist as an AIFF by then."""
        small = self.add('Small.mp3', 'mp3', '3')
        self.somebody('Unsure.wav', 'Sure.wav', 'pcm_s16le')
        self.api.library()
        self.api._list.rows[small].update(verdict=q.CHECK, level=192, state='unsure')     # it plays, so it stays an MP3
        self.ready('3', into='here')
        self.assertEqual(self.waits(), {**ASKS, 'Small.mp3': 'sound'})
        self.login = None
        self.api.answer(small, 'fake', True)
        self.api.answer(self.path, 'fake')
        self.assertEqual((self.state(), self.order('3')[2]), ('done', 'Unsure.aiff'))
        self.assertEqual(self.api.answer(small, '')['gig'], True)
        self.login = ('me', 'x')
        self.api.answer(small, 'fake')
        self.assertEqual((self.state(), self.order('3')[2], self.row(self.path)['text']), ('done', 'Sure.wav', ''))

    def upgraded(self):
        """-> the file of a track in Sunday that was upgraded before the gig"""
        self.add('Dull.wav', 'pcm_s16le', '3', sound=DULL)
        self.somebody('Dull.wav', 'Shiny.wav', 'pcm_s16le')
        self.api.library()
        self.api.upgrade([os.path.join(self.music, 'Dull.wav')], '3')
        self.assertEqual(self.order('3')[3], 'Shiny.wav')
        return os.path.join(self.music, 'Shiny.wav')

    def test_after_another_track_went_back(self):
        """Its new file was moved, and the copy still needs it."""
        shiny, all_ = self.upgraded(), ['Good.wav', 'Song.aiff', 'Unsure.aiff', 'Shiny.wav']
        self.ready('3')
        self.api.answer(self.path, 'good')
        self.assertEqual(self.names(of=SUNDAY), all_)
        self.assertIsInstance(self.api.undo(shiny, None), list)
        self.assertFalse(os.path.exists(shiny))
        self.api.answer(self.path, '')
        self.api.answer(self.path, 'good')
        self.assertEqual((self.state(), self.names(of=SUNDAY)), ('done', all_))

    def test_an_answer_after_another_track_went_back(self):
        shiny = self.upgraded()
        self.ready('3')
        self.api.undo(shiny, None)
        self.api.answer(self.path, 'good')
        self.assertEqual((self.state(), self.names(of=SUNDAY)), ('done', ['Good.wav', 'Song.aiff', 'Unsure.aiff', 'Shiny.wav']))

    def test_a_file_that_is_gone_by_then(self):
        good = self.good
        self.ready('3')
        os.rename(good, good + '.x')
        self.api.answer(self.path, 'good')
        self.assertEqual((self.state(), self.names(of=SUNDAY), self.row(good)['text']), ('done', ['Song.aiff', 'Unsure.aiff'], "Your file is gone, so it isn't in the copy"))
        os.rename(good + '.x', good)
        self.api.answer(self.path, '')
        self.assertEqual((self.names(of=SUNDAY), [t['path'] for t in self.api.getting_ready()['tracks'] if t['path'] == good]), (['Good.wav', 'Song.aiff', 'Unsure.wav'], []), 'it is back')

    def test_skip_at_the_start_stays(self):
        self.login = None
        self.api.get_ready('3', dict(sound='320+', player=CDJ, into='copy'), True)
        self.api.answer(self.path, 'fake')
        self.api.answer(self.path, '')
        self.assertEqual((self.api.answer(self.path, 'fake')['login'], self.state()), (False, 'done'))

    def test_after_the_login_was_closed(self):
        """The gig still asks, so only the answer in the list goes away."""
        self.ready('3')
        self.login = None
        self.api.answer(self.path, 'fake')
        now = self.api.answer(self.path, '')
        self.assertEqual((now['gig'], now['rows'][0]['state'], self.state(), self.waits()), (False, 'unsure', 'almost', ASKS))


if __name__ == '__main__':
    unittest.main()
