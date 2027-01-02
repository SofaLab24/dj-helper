"""python -m unittest - a playlist gets ready for a gig as a copy, with a pretend finder and once with the real one."""
import asyncio
import os
import shutil
import unittest
from unittest import mock

import numpy as np

import files
import settings
import soulseek
from check import players
from check import realquality as q
from gig import convert, copies
from tests.pretend.gig import CDJ, DULL, NEW, NOISE, Gig, encode, goal
from tests.pretend.soulseek import PretendNetwork, World, file
from tests.sounds import content, mark, read

FINDER = soulseek.Finder                            # the tests put a pretend one in its place


class Copy(Gig):
    def test_everything_that_is_needed(self):
        before, music = content(self.library), {p: content(os.path.join(self.music, p)) for p in os.listdir(self.music)}
        s = self.ready()
        self.assertEqual((s['state'], s['done'], s['total'], s['text']), ('done', 3, 3, ''))
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Better.aiff'], 'the order of Friday')
        self.assertEqual(self.listed()[0], r'Music\Good.wav')
        self.assertEqual(s['folder'], f'Friday ({CDJ})')
        self.assertEqual((content(self.library), {p: content(os.path.join(self.music, p)) for p in os.listdir(self.music)}), (before, music))
        for path in self.listed():
            r = q.analyze(os.path.join(self.tmp, path))
            self.assertEqual((r['verdict'], players.refused(r, CDJ, False)), (q.OK, False), path)
        self.assertIn("isn't in the copy", self.row(self.gone)['text'])
        self.assertEqual(self.row(self.fake)['new'], os.path.join(self.home, 'Better.flac'))
        self.assertTrue(self.api._known(self.row(self.fake)['new']), 'to listen to it')
        self.assertEqual(self.finder.small, False)

    def test_mp3(self):
        self.somebody('gone.mp3', 'There.mp3', 'libmp3lame', kbps=320)
        s = self.ready(sound='MP3 320')
        self.assertEqual((s['state'], self.waits()), ('almost', {'gone.mp3': 'new'}), 'nothing to compare')
        self.api.answer(self.gone, 'use')
        self.assertEqual(self.names(of='Friday (MP3 320)'), ['Good.mp3', 'Song.mp3', 'There.mp3', 'Better.mp3'])
        self.assertEqual(self.finder.small, True)

    def test_the_tracks_of_the_copy(self):
        name = self.api.plan('1', goal('MP3 320'))['copy']
        s = self.ready(sound='MP3 320')
        self.assertEqual((name, s['folder'], [(c['folder'], c['playlist']) for c in self.api.copies()]), ('Friday (MP3 320)', name, [(name, '1')]))
        with mock.patch.object(q, 'scan', side_effect=AssertionError('it read a file')):
            tracks = self.api.copy_tracks(name)
        self.assertEqual([(t['name'], t['state'], t['bars'], t['kbps'], t['size'] > 0) for t in tracks],
                         [(n, 'good', '2', 320, True) for n in ('Good.mp3', 'Song.mp3', 'Better.mp3')])
        self.assertNotIn('undo', tracks[0])
        real = list(q.scan([t['path'] for t in tracks]))
        for t in tracks:
            r = next(r for r in real if r['path'] == t['path'])
            self.assertEqual([t[k] for k in ('claims', 'verdict', 'rate', 'bits', 'channels')], [r[k] for k in ('claims', 'verdict', 'rate', 'bits', 'channels')], t['name'])
        self.assertTrue(self.api._known(tracks[0]['path']), 'so it can be played')
        self.api.delete_copy(name)
        self.assertEqual(self.api.copy_tracks(name), [])

    def test_a_converted_fake_is_still_a_fake(self):
        self.finder.files.clear()
        self.ready()
        fake = self.api.copy_tracks(f'Friday ({CDJ})')[-1]
        self.assertEqual((fake['name'], fake['state'], fake['claims'], fake['kbps']), ('Fake.aiff', 'fake', 'AIFF lossless', 1411))

    def test_a_player_that_takes_flac(self):
        self.ready(player=NEW)
        self.assertEqual(self.names(of=f'Friday ({NEW})'), ['Good.wav', 'Song.aiff', 'Better.flac'])

    def test_nobody_has_a_better_one(self):
        self.finder.files.clear()
        s = self.ready()
        self.assertEqual((s['state'], s['done']), ('done', 3))
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Fake.aiff'], 'it plays at least')
        self.assertIn('Nobody has a better one', self.row(self.fake)['text'])
        self.ready(player=NEW)
        self.assertEqual(self.names(of=f'Friday ({NEW})'), ['Good.wav', 'Song.aiff', 'Fake.flac'])

    def test_a_lossy_file_that_does_not_play(self):
        self.add('Old.ogg', 'vorbis', '3')
        self.api.library()
        self.ready('3')
        self.assertEqual(self.names(of=f'Sunday ({CDJ})'), ['Good.wav', 'Song.aiff', 'Old.mp3'], 'and never as an AIFF')
        self.assertEqual(self.api.delete_copy(f'Sunday ({CDJ})'), {})

    def test_another_version_waits(self):
        self.other = True
        s = self.ready()
        self.assertEqual((s['state'], self.waits(), s['done'], s['total']), ('almost', {'Fake.flac': 'new'}, 2, 3))
        self.assertIn('another version', self.row(self.fake)['text'])
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Fake.flac'], 'everything else is finished')
        self.assertEqual([r['state'] for r in self.api.answer(self.fake, 'good')['rows']], ['good'], 'it counts in the list')
        self.assertEqual(self.waits(), {'Fake.flac': 'new'}, 'not an answer to that')
        self.assertEqual(self.api.answer(self.fake, 'use'), dict(rows=[], gig=True, login=False))
        self.assertEqual((self.api.getting_ready()['state'], self.names()), ('done', ['Good.wav', 'Song.aiff', 'Better.aiff']))

    def test_use_new_is_still_known_after_closing_the_app(self):
        self.other = True
        self.ready()
        self.api.answer(self.fake, 'use')
        self.reopened()
        self.assertEqual((self.ready()['state'], self.waits(), self.names()), ('done', {}, ['Good.wav', 'Song.aiff', 'Better.aiff']))

    def test_keep_the_old_one(self):
        self.other = True
        self.ready()
        self.api.answer(self.fake, 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.names()), ('done', ['Good.wav', 'Song.aiff', 'Fake.aiff']))
        self.assertTrue(os.path.isfile(os.path.join(self.home, 'Better.flac')))

    def test_cues_are_no_reason_to_ask(self):
        self.cues('Fake.flac')
        self.cues('11')
        self.assertEqual(self.ready()['state'], 'done')

    def test_not_sure(self):
        path, of = self.unsure(), f'Sunday ({CDJ})'
        self.assertEqual((self.ready('3')['state'], self.waits(), self.names(of=of)), ('almost', {'Unsure.wav': 'sound'}, ['Good.wav', 'Song.aiff', 'Unsure.wav']))
        self.api.answer(path, 'good')
        self.assertEqual((self.api.getting_ready()['state'], self.names(of=of), self.finder.asked), ('done', ['Good.wav', 'Song.aiff', 'Unsure.aiff'], []))

    def test_fake_is_looked_for_right_away(self):
        path = self.unsure()
        self.somebody('Unsure.wav', 'Sure.wav', 'pcm_s16le')
        self.ready('3')
        self.login = None
        self.assertEqual((self.api.answer(path, 'fake')['login'], self.waits()), (True, {'Unsure.wav': 'sound'}))
        self.login = ('me', 'x')
        self.assertEqual([r['state'] for r in self.api.answer(path, 'fake')['rows']], ['fake'])
        self.assertEqual((self.finder.asked, self.names(of=f'Sunday ({CDJ})')), (['Unsure.wav'], ['Good.wav', 'Song.aiff', 'Sure.wav']))

    def test_fake_without_a_login(self):
        path = self.unsure()
        self.login = None
        self.ready('3')
        self.assertEqual((self.api.answer(path, 'fake')['login'], self.waits()), (True, {'Unsure.wav': 'sound'}))
        self.assertEqual([r['state'] for r in self.api.answer(path, 'fake', True)['rows']], ['fake'])
        self.assertEqual((self.api.getting_ready()['state'], self.finder.asked), ('done', []))
        self.assertEqual(self.row(path)['text'], 'Not searched, because you pressed Skip')

    def test_fake_after_skipping_the_login(self):
        self.add('Dull.flac', 'flac', '3', sound=DULL)
        path = self.unsure()
        self.login = None
        self.assertEqual(self.api.get_ready('3', goal(), True), '')
        self.assertEqual((self.api.answer(path, 'fake')['login'], self.api.getting_ready()['state']), (False, 'done'))

    def test_an_answer_while_it_works(self):
        path = self.unsure()
        self.change("UPDATE djmdSongPlaylist SET ContentID = 'Fake.flac' WHERE ID = '3-1'")
        self.api.library()
        self.finder.meanwhile = lambda: self.api.answer(path, 'good')
        self.assertEqual((self.ready('3')['state'], self.names(of=f'Sunday ({CDJ})')), ('done', ['Better.aiff', 'Song.aiff', 'Unsure.aiff']))

    def test_an_answer_while_it_makes_the_copy(self):
        self.other, real = True, convert.one

        def one(*job):
            self.api.answer(self.fake, 'use')
            return real(*job)
        with mock.patch.object(convert, 'one', one):
            self.assertEqual(self.ready()['state'], 'done')
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Better.aiff'])

    def test_twice_in_the_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = 'Fake.flac' WHERE ID = '1-3'")
        self.api.library()
        self.ready()
        self.assertEqual((self.names(), self.finder.asked), (['Good.wav', 'Song.aiff', 'Better.aiff', 'Better.aiff'], ['Fake.flac']))

    def test_nothing_to_do(self):
        self.change("DELETE FROM djmdSongPlaylist WHERE ID = '3-2'")
        self.api.library()
        s = self.ready('3')
        self.assertEqual((s['state'], s['total'], self.names(of=f'Sunday ({CDJ})')), ('done', 0, ['Good.wav']))
        self.assertEqual([c['state'] for c in self.api.copies()], [''])
        work = copies.Run.work
        with mock.patch.object(copies.Run, 'work', lambda run: (run.stop(), work(run))):
            self.ready('3')
        self.assertEqual(self.names(of=f'Sunday ({CDJ})'), ['Good.wav'], 'stopping leaves it as it was')
        self.assertEqual(self.api.delete_copy(f'Sunday ({CDJ})'), {})
        self.assertEqual((self.api.copies(), os.path.isfile(self.good)), ([], True))

    def test_a_better_version_is_never_deleted(self):
        self.ready()
        self.assertEqual(self.api.delete_copy(f'Friday ({CDJ})'), {})
        self.assertEqual(os.listdir(self.home), ['Better.flac'])

    def test_what_stays_after_deleting(self):
        self.ready()
        of = f'Friday ({CDJ})'
        self.assertIsNone(self.api.delete_copy('Saturday'), 'there is no such copy')
        with open(os.path.join(self.home, of, 'Song.aiff'), 'rb'):
            self.assertEqual(self.api.delete_copy(of), dict(used=['Song.aiff']))
        self.assertEqual((self.api.delete_copy(of), self.api.delete_copy(of)), ({}, None))

    def test_again_only_does_what_is_new(self):
        self.ready()
        with mock.patch.object(convert, 'one', side_effect=AssertionError):
            self.assertEqual(self.ready()['state'], 'done')
            self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac', 'gone.mp3'], 'only what nobody had')
        os.utime(self.fake)
        self.ready()
        self.assertEqual(self.finder.asked[3:], ['gone.mp3', 'Fake.flac'], 'the old one was changed')

    def test_a_converted_file_that_was_overwritten(self):
        """Both ways to get ready convert the track anew, and leave the other recording alone. With other tags it's used again."""
        self.ready()
        folder = os.path.join(self.home, f'Friday ({CDJ})')
        song = os.path.join(folder, 'Song.aiff')
        self.compared.clear()
        os.utime(song, ns=(10 ** 18, 10 ** 18))             # as if only its tags were changed
        with mock.patch.object(convert, 'one', side_effect=AssertionError('converted twice')):
            self.ready()
            self.assertEqual(len([pair for pair in self.compared if song in pair]), 1)
            self.ready()
            self.assertEqual(len([pair for pair in self.compared if song in pair]), 1, 'compared again for nothing')
        self.other, wrong = True, encode(song, 'pcm_s16be', NOISE[:, ::-1].copy()) and mark(song)
        self.ready()
        self.assertEqual((mark(song), 'Song.aiff' in self.names(), 'Song (2).aiff' in self.names()), (wrong, False, True))
        self.assertEqual(self.api.getting_ready()['stays'], 1)
        self.assertEqual(self.api.delete_copy(f'Friday ({CDJ})'), {})
        self.assertEqual(os.listdir(folder), ['Song.aiff'], 'it belongs to the owner now')

    def test_deleting_a_copy_with_changed_files(self):
        """One with other tags goes, and another recording stays."""
        for self.other, stays, when in ((False, {}, 10 ** 18), (True, dict(changed=['Song.aiff']), 2 * 10 ** 18)):
            self.ready()
            os.utime(os.path.join(self.home, f'Friday ({CDJ})', 'Song.aiff'), ns=(when, when))
            self.assertEqual(self.api.delete_copy(f'Friday ({CDJ})'), stays)
            self.assertEqual(self.api.copies(), [])

    def test_deleting_a_copy_that_is_being_made(self):
        self.ready()
        os.utime(self.song)                                 # so that it's converted again
        said, several = [], convert.several

        def meanwhile(*args, **more):
            said.append(self.api.delete_copy(f'Friday ({CDJ})'))
            return several(*args, **more)
        with mock.patch.object(convert, 'several', meanwhile):
            self.ready()
        self.assertEqual(said, ['DJ Helper is making this copy. Stop it first, or wait until it is ready.'])
        self.assertIn('Song.aiff', self.names())

    def test_a_converted_file_that_was_overwritten_in_the_playlist(self):
        self.ready(into='here')
        self.api.undo(self.aiff, None)
        back = os.path.join(self.home, 'Song.aiff')
        files.save(settings.beside('replaced.json'), **{os.path.normcase(self.song): back})
        encode(back, 'pcm_s16be', NOISE[:, ::-1].copy())
        self.other, wrong = True, mark(back)
        self.ready(into='here')
        new, = [n for n in self.order('1') if n.startswith('Song')]
        self.assertEqual((mark(back), mark(os.path.join(self.music, new)) == wrong, new.endswith('.aiff')), (wrong, False, True))

    def test_a_broken_file_is_looked_for(self):
        self.somebody('Song.wav', 'Song from somebody.wav', 'pcm_s16le')
        real = convert.one

        def one(source, *more):
            return 'broken' if source == self.song else real(source, *more)
        with mock.patch.object(convert, 'one', one):
            s = self.ready()
        self.assertEqual((s['state'], self.names()), ('done', ['Good.wav', 'Song from somebody.wav', 'Better.aiff']))
        self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac', 'Song.wav'])

    def test_a_broken_file_that_nobody_has(self):
        with mock.patch.object(convert, 'one', return_value='broken'):
            s = self.ready()
        self.assertEqual((s['state'], s['done'], self.names()), ('done', 3, ['Good.wav', 'Song.wav', 'Better.flac']))
        self.assertIn("can't be converted", self.row(self.fake)['text'])

    def test_track_added_while_the_copy_is_being_made(self):
        extra = self.somebody('extra', 'Extra.flac', 'flac')
        real, added = convert.one, []

        def one(*job):
            if not added:
                added.append(True)
                self.api._put_in(extra, '1', self.music)
            return real(*job)
        with mock.patch.object(convert, 'one', one):
            self.assertEqual(self.ready()['state'], 'done')
        c = self.api.copies()[0]
        self.assertEqual((c['state'], c['added'], c['removed']), ('changed', 1, 0))
        self.converted.clear()
        self.assertEqual(self.ready()['state'], 'done')
        self.assertEqual(self.api.copies()[0]['state'], '')
        self.assertEqual([os.path.basename(j[0]) for j in self.converted], ['Extra.flac'])

    def test_upgrade_change_it_and_undo_keep_the_copy_ready(self):
        self.ready(player='CDJ-3000')
        self.assertEqual(self.api.copies()[0]['state'], '')
        # Upgrade fake track in Friday
        self.assertEqual(self.api.upgrade([self.fake], '1'), '')
        self.assertEqual(self.api.getting_ready()['state'], 'done')
        self.assertEqual(self.api.copies()[0]['state'], '', 'upgrade keeps copy gig-ready')
        upgraded = self.api.changed(0)[-1]['rows'][-1]['path']
        # Undo the upgrade
        self.assertIsInstance(self.api.undo(upgraded, ['1']), list)
        self.assertEqual(self.api.copies()[0]['state'], '', 'undo of upgrade keeps copy gig-ready')
        # Change it on Friday (converts Song.wav and replaces Fake.flac)
        self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.api.copies()[0]['state'], '', 'Change it keeps copy gig-ready')
        # Add a new track -> copy changes, Undo of Add -> copy is gig-ready again
        extra = self.somebody('extra', 'Extra.flac', 'flac')
        self.api._put_in(extra, '1', self.music)
        c = self.api.copies()[0]
        self.assertEqual((c['state'], c['added'], c['removed']), ('changed', 1, 0))
        new_path = self.api.changed(0)[-1]['rows'][-1]['path']
        self.assertIsInstance(self.api.undo(new_path, ['1']), list)
        self.assertEqual(self.api.copies()[0]['state'], '', 'undo of Add brings copy back to gig-ready')

    def test_swap_and_undo_when_playlist_already_has_both_files(self):
        # Put both Fake.flac and Better.flac in Friday before making a copy
        both = self.somebody('both', 'Already.flac', 'flac')
        self.api._put_in(both, '1', self.music)
        already = self.api.changed(0)[-1]['rows'][-1]['path']
        self.ready(player='CDJ-3000')
        before = f'Friday (CDJ-3000)'
        self.assertEqual(self.api.copies()[0]['state'], '')
        # Swap Fake.flac -> Already.flac: taken=False, so Fake.flac is removed (1 gone)
        self.api._swap(self.fake, self.api._list.rows[already], 'Replaced')
        c = next(c for c in self.api.copies() if c['folder'] == before)
        self.assertEqual((c['state'], c['added'], c['removed']), ('changed', 0, 1))
        # Make a second copy (MP3 320) after the swap, while Friday only has Already.flac
        self.assertEqual(self.ready(sound='MP3 320')['state'], 'done')
        after = 'Friday (MP3 320)'
        self.assertEqual(next(c for c in self.api.copies() if c['folder'] == after)['state'], '')
        # Undo the swap: Fake.flac returns alongside Already.flac
        self.assertIsInstance(self.api.undo(already, ['1']), list)
        by_folder = {c['folder']: (c['state'], c.get('added'), c.get('removed')) for c in self.api.copies()}
        self.assertEqual(by_folder[before], ('', None, None), 'copy from before swap is gig-ready again')
        self.assertEqual(by_folder[after], ('changed', 1, 0), 'copy from after swap sees 1 new and keeps Already.flac in of')

    def test_copy_remembers_reasons_after_restart_and_reset(self):
        mp3 = self.add('Good320.mp3', 'libmp3lame', '1', kbps=320)
        self.finder.files.clear()
        self.api.library()
        # Keep Good320.mp3 and skip Soulseek for Fake.flac and gone.mp3 in a Lossless copy
        self.api._memory().rest(mp3, 'You kept the old one')
        self.assertEqual(self.api.get_ready('1', goal(sound='Lossless'), alone=True), '')
        self.assertEqual(self.api.getting_ready()['state'], 'done')
        expected = [
            dict(path=self.gone, new='', text="Your file is gone, so it isn't in the copy", mark='broken'),
            dict(path=self.fake, new='', text='Not searched, because you pressed Skip', mark='fake'),
            dict(path=mp3, new='', text='You kept the old one', mark='good'),
        ]
        # Reopen app: reasons are still there, and copy_tracks reports original for converted and unconverted tracks
        self.reopened()
        c = self.api.copies()[0]
        self.assertEqual(c['left'], expected)
        tracks = self.api.copy_tracks(c['folder'])
        by_name = {os.path.basename(t['path']): t['original'] for t in tracks}
        self.assertEqual(by_name['Good.wav'], self.good)
        self.assertEqual(by_name['Song.aiff'], self.song)
        self.assertEqual(by_name['Fake.aiff'], self.fake)

        # Another gig leaves the first copy's reasons untouched
        self.ready('3')
        self.assertEqual(next(x['left'] for x in self.api.copies() if x['folder'] == c['folder']), expected)

        # Stopping the next Start for the same copy preserves the old reasons
        work = copies.Run.work
        with mock.patch.object(copies.Run, 'work', lambda run: (run.stop(), work(run))):
            self.assertEqual(self.api.get_ready('1', goal(sound='Lossless'), alone=False), '')
        self.assertEqual(next(x['left'] for x in self.api.copies() if x['folder'] == c['folder']), expected)

        # Finishing the next Start replaces old reasons with only the new ones
        self.somebody('Fake.flac', 'Better.flac', 'flac')
        self.assertEqual(self.ready(sound='Lossless')['state'], 'done')
        self.assertEqual(next(x['left'] for x in self.api.copies() if x['folder'] == c['folder']), [
            dict(path=self.gone, new='', text="Your file is gone, so it isn't in the copy", mark='broken'),
            dict(path=mp3, new='', text='You kept the old one', mark='good'),
        ])


class RealFinder(Gig):
    """With the real finder and the real converter, a pretend Soulseek and its clock."""

    def people(self):
        world = self.world = World()
        real = {'flac': self.better, 'fake': self.fake, 'mp3': self.somebody('x', 'x.mp3', 'libmp3lame', kbps=320),
                'high': self.somebody('x', 'High.wav', 'pcm_s24le', sr=96000, sound=np.tile(NOISE, 3))}

        class Network(PretendNetwork):
            def progress(self, t):
                state, got = super().progress(t)
                if state == 'done':
                    shutil.copyfile(real[t['file'].user], t['path'])
                return state, got
        self.network = lambda: Network(world)

    def real_finder(self, name):
        """The app was never open before."""
        self.api._finder = finder = FINDER(os.path.join(self.tmp, name, 'soulseek.json'), lambda: ('me', 'x'), self.network, self.world,
                                           into=convert.into, convert=convert.alone)
        self.addCleanup(finder.stop)
        self.api._kept = None
        if os.path.exists(settings.beside('gig.json')):
            os.remove(settings.beside('gig.json'))
        self.world.log.clear()

    def test_an_upgrade_becomes_an_aiff_for_every_player(self):
        self.people()
        for player, who, name in ((CDJ, 'flac', 'Fake.flac'), (NEW, 'flac', 'Fake.flac'), (CDJ, 'high', 'Fake.wav')):
            settings.save(player=player)
            self.world.answers['fake'] = [file(name, who, seconds=0)]
            self.real_finder(player + who)
            with mock.patch.object(asyncio, 'to_thread', self.world.to_thread):
                self.assertEqual(self.api.upgrade([self.fake], None), '')
            new, = [p for p in self.api._list.rows if os.path.basename(p).startswith('Fake') and p.endswith('.aiff')]
            r = q.analyze(new)
            self.assertEqual((r['claims'], r['problems'], self.names_with('.flac', '.wav')), ('AIFF lossless', [], []), player)
            if who == 'flac':
                np.testing.assert_array_equal(read(new), read(self.better))
            self.api.undo(new, None)
            self.api._list.rows.pop(new, None)

    def names_with(self, *endings):
        """The new files with these endings, also the unfinished ones."""
        return [f for _, _, found in os.walk(self.home) for f in found if f.endswith(endings)]

    def test_from_the_search_to_the_copy(self):
        self.people()
        world = self.world
        world.answers['fake'] = [file('Fake.mp3', 'mp3', seconds=5), file('Fake.flac', 'fake', seconds=5, speed=9), file('Fake.flac', 'flac', seconds=5)]
        with mock.patch.object(asyncio, 'to_thread', world.to_thread):
            for sound, first, ending in (('320+', ['fake', 'flac'], '.aiff'), ('Lossless', ['fake', 'flac'], '.aiff'), ('MP3 320', ['mp3'], '.mp3'),
                                         ('MP3 320', ['flac'], '.mp3')):
                if first == ['flac']:               # nobody has an MP3
                    world.answers['fake'] = [file('Fake.flac', 'flac', seconds=5)]
                self.real_finder(sound + first[-1])
                s = self.ready(sound=sound)
                self.assertEqual((s['state'], world.what('download')), ('done', first))
                self.assertEqual(os.path.splitext(self.row(self.fake)['new'])[1], ending)
                self.assertEqual(self.names_with('.flac'), [])


if __name__ == '__main__':
    unittest.main()
