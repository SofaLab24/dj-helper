"""python -m unittest - a playlist gets ready for a gig with a track where the owner kept the old one. Saturday has Song.wav and Fake.flac."""
import os
import unittest
from unittest import mock

import settings
from gig import convert
from tests.pretend.gig import CDJ, NEW, Gig, goal

KEPT = 'You kept the old one'


class Kept(Gig):
    def upgrade(self):
        settings.save(player=NEW)           # it takes the FLAC
        self.assertEqual(self.api.upgrade([self.fake], '2'), '')

    def keep_another_version(self):
        self.other = True
        self.upgrade()
        self.api.answer(self.fake, 'keep')

    def keep_the_cues(self):
        self.cues('Fake.flac')
        self.upgrade()
        self.api.answer(self.fake, 'keep')

    def keep_for_a_gig(self):
        self.other = True
        self.ready('2', player=NEW)
        self.api.answer(self.fake, 'keep')

    def undo_it(self):
        self.upgrade()
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)

    def goes_along(self, into):
        """The next gig on another day, without Soulseek."""
        self.reopened()
        self.finder.asked.clear()
        self.login = None
        s = self.ready('2', player=NEW, into=into)
        self.assertEqual((s['state'], self.finder.asked, self.row(self.fake)['text'], self.row(self.fake)['new']), ('done', [], KEPT, ''))
        there = self.order('2') if into == 'here' else self.names(of=f'Saturday ({NEW})')
        self.assertEqual(there, ['Song.aiff', 'Fake.flac'])

    def test_another_version(self):
        self.keep_another_version()
        for into in ('copy', 'here'):
            self.goes_along(into)

    def test_because_of_its_cues(self):
        self.keep_the_cues()
        for into in ('copy', 'here'):
            self.goes_along(into)

    def test_for_a_gig(self):
        self.keep_for_a_gig()
        for into in ('copy', 'here'):
            self.goes_along(into)

    def test_undo(self):
        self.undo_it()
        for into in ('copy', 'here'):
            self.goes_along(into)

    def test_the_plan_counts_the_old_file(self):
        self.undo_it()
        p, rows = self.api.plan('2', goal(player=NEW)), self.api._list.rows
        self.assertEqual(([t['do'] for t in p['tracks']], p['size'], p['seconds']), (['aiff', ''], convert.will_take(rows[self.song], False) + os.path.getsize(self.fake), 0))
        p = self.api.plan('2', goal())
        self.assertEqual(([t['do'] for t in p['tracks']], p['size']), (['aiff', 'aiff'], sum(convert.will_take(rows[f], False) for f in (self.song, self.fake))))

    def test_it_is_still_converted(self):
        self.undo_it()
        for more, wanted in ((dict(player=CDJ), ['Song.aiff', 'Fake.aiff']), (dict(player=CDJ, sound='MP3 320'), ['Song.mp3', 'Fake.mp3'])):
            s = self.ready('2', **more)
            self.assertEqual((s['state'], self.names(of=s['folder']), self.row(self.fake)['text']), ('done', wanted, KEPT))

    def test_what_was_made_from_it_is_kept_too(self):
        """After Change it, the fake is an AIFF."""
        self.undo_it()
        self.ready('2', into='here')
        self.finder.asked.clear()
        s = self.ready('2', into='here')
        self.assertEqual((s['state'], self.finder.asked, self.order('2')), ('done', [], ['Song.aiff', 'Fake.aiff']))
        self.assertEqual(self.row(os.path.join(self.music, 'Fake.aiff'))['text'], KEPT)

    def test_undo_twice(self):
        """The FLAC became an AIFF, and that was upgraded. The first Undo keeps the AIFF, and the second one brings back the FLAC."""
        aiff, self.finder.files = os.path.join(self.music, 'Fake.aiff'), {}
        self.ready('2', into='here')
        self.somebody('Fake.aiff', 'Best.aiff', 'pcm_s16be')
        self.assertEqual(self.api.upgrade([aiff], '2'), '')
        self.assertEqual(self.order('2'), ['Song.aiff', 'Best.aiff'])
        self.api.undo(os.path.join(self.music, 'Best.aiff'), None)
        self.assertEqual(self.order('2'), ['Song.aiff', 'Fake.aiff'])
        self.api.undo(aiff, None)
        self.assertEqual(self.order('2'), ['Song.aiff', 'Fake.flac'])
        self.goes_along('here')
        self.goes_along('copy')

    def test_nobody_has_a_better_one_of_what_was_made_from_it(self):
        """That is only about the AIFF, so after its Undo the FLAC is still one that the owner kept."""
        self.undo_it()
        self.ready('2', into='here')
        aiff, self.finder.files = os.path.join(self.music, 'Fake.aiff'), {}
        self.assertEqual(self.api.upgrade([aiff], '2'), '')
        self.assertEqual(self.row(aiff)['text'], 'Nobody has a better one')
        self.api.undo(aiff, None)
        self.goes_along('here')
        self.goes_along('copy')

    def test_one_that_can_not_be_converted(self):
        """The gig looked for another file because of that, and Undo took it out again. It may not play, so the last page says why."""
        self.somebody('Song.wav', 'Whole.wav', 'pcm_s16le')
        real = convert.one
        with mock.patch.object(convert, 'one', lambda source, *more: 'broken' if source == self.song else real(source, *more)):
            self.ready('2', player=NEW, into='here')
            whole = os.path.join(self.music, 'Whole.wav')
            self.assertIn('Whole.wav', self.order('2'))
            self.api.undo(whole, None)
            for into in ('here', 'copy'):
                self.reopened()
                self.finder.asked.clear()
                s = self.ready('2', player=NEW, into=into)
                there = self.order('2') if into == 'here' else self.names(of=s['folder'])
                self.assertEqual((s['state'], there[0], self.finder.asked, self.row(self.song)['text']),
                                 ('done', 'Song.wav', [], "It can't be converted, so it goes along as it is"))

    def test_cues_are_asked_about_with_the_reason(self):
        """That is another question: not about a better one, but because it has to be converted."""
        self.keep_the_cues()
        old = self.add('Old.ogg', 'vorbis', '2', cues=1)
        self.api.library()
        self.ready('2', into='here')
        self.assertEqual(self.waits(), {'Fake.flac': 'new', 'Old.ogg': 'new'})
        for path, into in ((self.fake, 'AIFF'), (old, 'MP3 320')):
            self.assertRegex(self.row(path)['text'], f'^Has to become an {into}. Has 1 cue')

    def test_fake_asks_again(self):
        self.keep_another_version()
        self.api.answer(self.fake, 'fake')
        self.ready('2')
        self.assertEqual(self.waits(), {'Fake.flac': 'new'})


if __name__ == '__main__':
    unittest.main()
