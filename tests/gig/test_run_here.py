"""python -m unittest - a playlist gets ready for a gig in the rekordbox library itself."""
import os
import shutil
import unittest
from unittest import mock

import settings
from check import players
from gig import convert, run
from library import replace
from tests.gig.test_one_playlist import content
from tests.gig.world import DULL, NEW, Direct, Gig
from tests.library import world as library


class Here(Gig):
    def test_everything_that_is_needed(self):
        s = self.ready(into='here')
        self.assertEqual((s['state'], s['done'], s['total']), ('done', 3, 3))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['Song.aiff', 'Better.aiff'], ['Good.wav', 'Song.aiff']])
        self.assertEqual((os.listdir(self.home), self.api.copies()), ([], []), 'all of it is with the music now')
        self.right()

    def test_undo(self):
        before = self.orders()
        self.ready(into='here')
        for name in ('Better.aiff', 'Better.flac', 'Song.aiff'):
            self.assertIsInstance(self.api.undo(os.path.join(self.music, name), None), list, name)
        self.assertEqual(self.orders(), before)
        self.assertEqual(sorted(os.listdir(self.home)), ['Better.aiff', 'Better.flac', 'Song.aiff'])
        self.right()
        self.finder.asked.clear()
        with mock.patch.object(convert, 'one', side_effect=AssertionError):
            self.ready(into='here')
        self.assertEqual((self.order('1'), self.finder.asked), (['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['gone.mp3']), 'the same files again')

    def test_mp3(self):
        self.ready(into='here', sound='MP3 320')
        self.assertEqual(self.orders(), [['Good.mp3', 'Song.mp3', 'gone.mp3', 'Better.mp3'], ['Song.wav', 'Better.flac'], ['Good.wav', 'Song.wav']])
        self.right()

    def in_all_three(self):
        """A good FLAC, a good WAV with 32 bits and a fake that nobody has better. -> the orders"""
        self.finder.files.clear()
        self.add('Own.flac', 'flac', '1', '2', '3')
        self.add('Dull.flac', 'flac', '1', '2', '3', sound=DULL)
        self.api.library()
        return self.orders()

    def test_an_aiff_is_the_same_file_in_every_playlist(self):
        before = self.in_all_three()
        self.ready(into='here')
        for playlist in '123':
            there = [n for n in self.order(playlist) if n.startswith(('Song', 'Own', 'Dull'))]
            self.assertEqual(there, ['Song.aiff', 'Own.aiff', 'Dull.aiff'], playlist)
        paths = {p for p, in self.ask('SELECT DISTINCT FolderPath FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID = ContentID')}
        self.assertEqual(len(paths), len({os.path.splitext(p)[0] for p in paths}), f'no track is there in two formats: {paths}')
        self.right()
        for name in ('Song.aiff', 'Own.aiff', 'Dull.aiff', 'Fake.aiff'):
            self.assertIsInstance(self.api.undo(os.path.join(self.music, name), None), list, name)
        self.assertEqual(self.orders(), before, 'one Undo for each')
        self.right()

    def test_an_mp3_only_changes_this_playlist(self):
        before = self.in_all_three()
        self.ready(into='here', sound='MP3 320')
        self.assertEqual(self.order('1')[:2] + self.order('1')[4:5], ['Good.mp3', 'Song.mp3', 'Own.mp3'])
        self.assertEqual(self.orders()[1:], before[1:], 'the others keep the large ones')
        self.right()

    def test_a_converted_mp3_is_no_aiff(self):
        self.ready(into='here', sound='MP3 320')
        self.convert('2')
        self.assertEqual(self.order('2'), ['Song.aiff', 'Better.aiff'])

    def test_cues_wait(self):
        self.cues('11', 1)
        self.cues('Fake.flac', 3)
        s = self.ready(into='here')
        self.assertEqual((s['state'], self.waits()), ('almost', {'Song.wav': 'new', 'Fake.flac': 'new'}))
        self.assertIn('Has 3 cues, and they stay with the old track', self.row(self.fake)['text'])
        self.assertIn('Has 1 cue', self.row(self.song)['text'])
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])
        self.assertEqual(os.listdir(self.home), ['Better.flac'], 'nothing was converted in vain')
        self.api.answer(self.song, 'keep')
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.order('1')), ('done', ['Good.wav', 'Song.wav', 'gone.mp3', 'Better.aiff']))

    def test_keeping_a_fake_with_cues(self):
        self.cues('Fake.flac')
        self.ready(into='here')
        self.api.answer(self.fake, 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.orders()[:2]), ('done', [['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.flac'], ['Song.aiff', 'Fake.flac']]))

    def test_another_version_and_cues_are_one_question(self):
        self.other = True
        self.cues('Fake.flac', 2)
        self.ready(into='here')
        self.assertIn('Has 2 cues, and they stay with the old track. May be another version', self.row(self.fake)['text'])
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.order('2')), ('done', ['Song.aiff', 'Better.aiff']))

    def test_nobody_has_a_better_one(self):
        self.finder.files.clear()
        self.ready(into='here')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.aiff'], ['Song.aiff', 'Fake.aiff']], 'converted everywhere')

    def rekordbox(self, looks):
        """It's open for so many looks."""
        def programs():
            nonlocal looks
            looks -= 1
            if self.api._gig:
                states.append(self.api._gig.state)
            return {'rekordbox.exe'} if looks >= 0 else {'explorer.exe'}
        states = []
        patch = mock.patch.object(replace, '_programs', programs)
        patch.start()
        self.addCleanup(patch.stop)
        return states

    def test_rekordbox_is_open(self):
        states = self.rekordbox(8)
        self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertIn('rekordbox', states)
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'])

    def test_rekordbox_is_opened_halfway(self):
        """Also between the better version and its AIFF."""
        real, puts = replace.put, []

        def put(*args):
            puts.append(os.path.basename(args[2]))
            if len(puts) in (2, 3):
                self.rekordbox(3)
            return real(*args)
        with mock.patch.object(replace, 'put', put):
            s = self.ready(into='here')
        self.assertEqual(s['state'], 'done')
        self.assertGreater(len(puts), 3, 'some of them again')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['Song.aiff', 'Better.aiff']])
        self.right()

    def test_cues_when_rekordbox_was_open(self):
        self.other = True
        self.cues('Fake.flac')
        self.rekordbox(8)
        self.assertEqual((self.ready(into='here')['state'], self.waits()), ('almost', {'Fake.flac': 'new'}))
        self.assertNotIn('cue', self.row(self.fake)['text'])
        self.api.answer(self.fake, 'use')
        self.assertIn('Has 1 cue', self.row(self.fake)['text'], 'nobody could know that before')
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.order('2')), ('done', ['Song.aiff', 'Better.aiff']))

    def test_stop_while_it_waits_for_rekordbox(self):
        looks = []

        def programs():
            looks.append(1)
            if len(looks) > 9:
                self.api.stop_getting_ready()
            return {'rekordbox.exe'}
        with mock.patch.object(replace, '_programs', programs):
            self.assertEqual(self.ready(into='here')['state'], 'stopped')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])
        self.reopened()
        self.finder.asked.clear()
        with mock.patch.object(convert, 'one', side_effect=AssertionError):
            self.ready(into='here')
        self.assertEqual((self.order('1'), self.finder.asked), (['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['gone.mp3']))

    def test_two_spellings_in_the_library(self):
        db = library.connect(self.library)
        library.track(db, '13', os.path.join(self.music, 'SONG.WAV'), '1')
        db.commit()
        db.close()
        self.api.library()
        self.assertEqual(self.ready(into='here')['total'], 3)
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff', 'Song.aiff'])

    def test_a_file_that_is_in_use(self):
        path = os.path.join(self.home, 'Better.flac')
        real = replace.put

        def put(*args):
            if args[2] == path:
                with open(path):
                    return real(*args)
            return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertIn('Another program uses it', self.row(self.fake)['text'])
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.flac'])

    def test_a_broken_file_is_looked_for(self):
        self.somebody('Song.wav', 'Whole.wav', 'pcm_s16le')
        real = convert.one
        with mock.patch.object(convert, 'one', lambda source, *more: 'broken' if source == self.song else real(source, *more)):
            self.ready(into='here')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Whole.wav', 'gone.mp3', 'Better.aiff'], ['Whole.wav', 'Better.aiff']])

    def test_a_better_one_that_can_not_be_converted(self):
        with mock.patch.object(convert, 'one', return_value='broken'):
            self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Better.flac'])
        self.assertIn("can't be converted", self.row(self.fake)['text'])


class TwoLibraries(Gig):
    """Another window of DJ Helper chooses the other one. Both have the same tracks."""

    def setUp(self):
        super().setUp()
        settings.save(player=NEW)
        self.second = self.twin()

    def twin(self):
        path = os.path.join(self.tmp, 'other.db')
        shutil.copyfile(self.library, path)
        return path

    def up(self, path, meanwhile=lambda: None):
        """meanwhile: happens once, while it is looking"""
        todo = [meanwhile]
        self.finder.meanwhile = lambda: todo and todo.pop()()
        self.assertEqual(self.api.upgrade([path], None), '')
        self.assertEqual(todo, [])
        return self.api.getting_ready()['state']

    def test_an_upgrade_stays_in_its_library(self):
        was = content(self.second)
        self.assertEqual(self.up(self.fake, lambda: settings.save(library=self.second)), 'done')
        self.assertEqual((self.order('2'), content(self.second) == was), (['Song.wav', 'Better.flac'], True))
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual((self.order('2'), content(self.second) == was), (['Song.wav', 'Fake.flac'], True))

    def test_look_again_during_an_upgrade_stays_in_it_too(self):
        was = content(self.second)

        def meanwhile():
            settings.save(library=self.second)
            self.api.library()
        self.assertEqual(self.up(self.fake, meanwhile), 'done')
        self.assertEqual((self.order('2'), content(self.second) == was), (['Song.wav', 'Better.flac'], True))
        self.assertIn(os.path.join(self.music, 'Better.flac'), self.shown()[1]['2'])
        self.api.library()                          # now nothing is being changed anymore
        self.assertIn(self.fake, self.shown()[1]['2'])

    def test_a_folder_during_an_upgrade(self):
        was = content(self.second)

        def meanwhile():
            settings.save(library=self.second)
            self.api.scan(self.music)
        self.assertEqual(self.up(self.fake, meanwhile), 'done')
        self.assertEqual((self.order('2'), content(self.second) == was), (['Song.wav', 'Better.flac'], True))

    def test_the_library_disappears(self):
        """Its drive was unplugged."""
        settings.save(library=self.second)
        self.api.library()
        was = content(self.library)
        self.assertEqual(self.up(self.fake, lambda: os.remove(self.second)), 'failed')
        self.assertEqual(content(self.library), was)
        self.assertIn("Your rekordbox library isn't there anymore", self.api.getting_ready()['text'])

    def test_a_gig_is_not_ready_without_its_library(self):
        settings.save(library=self.second)
        self.api.library()
        was = content(self.library)
        self.finder.meanwhile = lambda: os.path.exists(self.second) and os.remove(self.second)
        s = self.ready(into='here')
        self.assertEqual((s['state'], content(self.library) == was), ('failed', True))
        self.assertIn("Your rekordbox library isn't there anymore", s['text'])

    def test_questions_and_undo_belong_to_the_old_one(self):
        self.up(self.fake)
        there = os.path.join(self.music, 'Better.flac')
        self.second = self.twin()                   # it has the new file too
        self.somebody('gone.mp3', 'Found.flac', 'flac')
        self.assertEqual(self.up(self.gone), 'almost')
        self.api.library()
        self.assertEqual((self.waits(), self.api._list.rows[there]['undo']), ({'gone.mp3': 'new'}, [['1', '2']]), 'the same library')
        settings.save(library=self.second)
        self.api.library()
        self.assertEqual((self.api.getting_ready(), self.api._list.rows[there]['undo'], self.api.undo(there, None)), (dict(state='idle'), [], []))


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
