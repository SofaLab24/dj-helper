"""python -m unittest - a playlist gets ready in the rekordbox library itself: one step after the other."""
import os
import unittest
from unittest import mock

from check import players
from gig import convert
from library import replace
from tests.pretend.gig import Direct


class ChangingIt(Direct):
    """One step after the other."""

    def setUp(self):
        super().setUp()
        self.why = {}                               # path -> why it can't be converted

        def many(sources, home, stop, heard):
            self.api.done.append(('convert', {os.path.basename(p): small for p, small in sources.items()}))
            for path in sources:
                new = self.track(os.path.splitext(os.path.basename(path))[0] + '.aiff', 'AIFF lossless', bits=16)
                self.api.converted[path] = None if path in self.why else new
                heard(path, new['path'], self.why.get(path, ''))
        patch = mock.patch.object(convert, 'many', many)
        patch.start()
        self.addCleanup(patch.stop)

    def nobody_has(self, *tracks):
        self.api.found.update({r['path']: dict(state='not found', text='', new='') for r in tracks})
        self.api.over()

    def test_the_space_is_checked_before_it_converts(self):
        ogg = self.track('Odd.ogg', 'OGG 320', problems=players.problems('OGG', 'ogg', 44100))
        self.nobody_has(ogg)
        with mock.patch.object(convert, 'check_space', lambda need, folder: self.api.done.append(('space', need, folder))):
            self.begin(self.wav(), ogg, into='here').work()
        # 100 s of 48,000 x 3 bytes x 2 channels as AIFF, and of 40,000 bytes as MP3
        self.assertEqual(self.api.done[1:3], [('space', 28_800_000 + 4_000_000, os.path.join(self.tmp, 'new')), ('convert', {'High.wav': False, 'Odd.ogg': True})])

    def test_why_it_was_not_looked_for_stays(self):
        ogg, why = self.track('Odd.ogg', 'OGG 320', problems=players.problems('OGG', 'ogg', 44100)), 'Something else was in the way'
        self.api.found[ogg['path']] = dict(state='waiting', text=why, new='')
        self.api.over()
        r = self.begin(ogg, into='here')
        r.work()
        self.assertEqual((r.state, self.api.done[-1][0], self.rows(r, 'text')), ('done', 'Converted', {'Odd.ogg': why}))

    def test_not_enough_space(self):
        r = self.begin(self.wav(seconds=4000), into='here')
        with mock.patch.object(convert.shutil, 'disk_usage', return_value=mock.Mock(free=345_000_000)):
            r.work()
        # 4000 s x 288,000 bytes, 2% more, and 20 MB
        self.assertEqual((r.state, r.text, self.api.done), ('failed', 'There is not enough space on the disk. It needs 1.2 GB, and 0.3 GB are free', []))

    def test_the_disk_is_full_in_the_middle(self):
        wav = self.wav()
        self.why[wav['path']] = 'full'
        r = self.begin(wav, into='here')
        r.work()
        self.assertEqual((r.state, r.text), ('failed', 'The disk is full. Make some space, then start again.'))

    def test_what_was_converted_before(self):
        """The disk isn't asked for space that nobody needs."""
        wav = self.wav()
        self.api.converted[wav['path']] = self.track('Before.aiff', 'AIFF lossless', bits=16)
        r = self.begin(wav, into='here')
        with mock.patch.object(convert, 'check_space', side_effect=AssertionError('nothing to convert')):
            r.work()
        self.assertEqual((r.state, self.api.done), ('done', [('Converted', 'High.wav', 'Before.aiff', None)]))
        self.assertEqual(self.rows(r, 'state', 'new'), {'High.wav': ('ready', os.path.join(self.tmp, 'Before.aiff'))}, 'what took its place')

    def test_stopped_just_before_it_converts(self):
        r = self.begin(self.wav(), into='here')
        self.api._converted_before = lambda *_: r.stop()
        r.work()
        self.assertEqual((r.state, self.api.done), ('stopped', []))

    def test_rekordbox_is_open(self):
        """It looks again every 3 seconds."""
        self.closed, seen = False, []
        r = self.begin(self.wav(), into='here', steps=[lambda: seen.append((r.state, r.text)), lambda: setattr(self, 'closed', True)])
        r.work()
        self.assertEqual((r._stop.waits, seen, r.state), ([3, 3], [('rekordbox', replace.OPEN)], 'done'))

    def test_a_check_begins_right_then(self):
        """Between the last look and the change. The track isn't lost, it goes in after the check."""
        def begins():
            self.api.entering = lambda: None
            self.api._list.state = 'scanning'
        self.api.entering = begins
        r = self.begin(self.wav(), into='here', steps=[lambda: setattr(self.api._list, 'state', 'done')])
        r.work()
        self.assertEqual((r.state, r._stop.waits, self.api.done[-1]), ('done', [.3], ('Converted', 'High.wav', 'High.aiff', None)))

    def test_rekordbox_is_opened_right_then(self):
        def opened():
            self.api.before_swap = lambda: None
            self.closed = False
            raise replace.Stop('rekordbox is open')
        self.api.before_swap = opened
        r = self.begin(self.wav(), into='here', steps=[lambda: setattr(self, 'closed', True)])
        r.work()
        self.assertEqual((r.state, r._stop.waits, self.api.done[-1]), ('done', [3], ('Converted', 'High.wav', 'High.aiff', None)))

    def test_a_better_one_that_has_to_be_converted(self):
        """The better one goes into every playlist, and its AIFF too."""
        old = self.fake()
        self.found(old, self.flac())
        self.api.over()
        r = self.begin(old, into='here')
        r.work()
        self.assertEqual(self.api.done, [('search', 'Old.mp3'), ('compare', 'Better.flac'), ('convert', {'Better.flac': False}),
                                         ('Replaced', 'Old.mp3', 'Better.flac', None), ('Converted', 'Better.flac', 'Better.aiff', None)])
        self.assertEqual(self.rows(r, 'state', 'text', 'new'), {'Old.mp3': ('ready', '', os.path.join(self.tmp, 'Better.aiff'))})

    def test_nothing_to_change_needs_no_closed_rekordbox(self):
        self.closed, old = False, self.fake()
        self.nobody_has(old)
        r = self.begin(old, into='here')
        r.work()
        self.assertEqual((r.state, r._stop.waits, self.rows(r, 'state', 'text')), ('done', [], {'Old.mp3': ('ready', 'Nobody has a better one')}))


if __name__ == '__main__':
    unittest.main()
