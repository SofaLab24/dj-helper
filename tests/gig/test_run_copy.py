"""python -m unittest - a playlist gets ready for a gig as a copy, with a pretend finder and once with the real one."""
import asyncio
import os
import shutil
import unittest
from unittest import mock

import numpy as np

import settings
import soulseek
from check import players
from check import realquality as q
from gig import convert, copies
from tests.gig.test_one_playlist import CDJ, content
from tests.gig.world import DULL, NEW, NOISE, Direct, Gig, goal
from tests.sounds import read
from tests.soulseek.world import PretendNetwork, World, file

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
        self.assertEqual([r['state'] for r in self.api.answer(self.fake, 'good')], ['good'], 'it counts in the list')
        self.assertEqual(self.waits(), {'Fake.flac': 'new'}, 'not an answer to that')
        self.assertEqual(self.api.answer(self.fake, 'use'), [])
        self.assertEqual((self.api.getting_ready()['state'], self.names()), ('done', ['Good.wav', 'Song.aiff', 'Better.aiff']))
        self.reopened()
        self.assertEqual((self.ready()['state'], len(self.compared)), ('done', 1), 'the answer is still known')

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
        self.assertEqual((self.api.answer(path, 'fake'), self.waits()), ('login', {'Unsure.wav': 'sound'}))
        self.login = ('me', 'x')
        self.assertEqual([r['state'] for r in self.api.answer(path, 'fake')], ['fake'])
        self.assertEqual((self.finder.asked, self.names(of=f'Sunday ({CDJ})')), (['Unsure.wav'], ['Good.wav', 'Song.aiff', 'Sure.wav']))

    def test_fake_without_a_login(self):
        path = self.unsure()
        self.login = None
        self.ready('3')
        self.assertEqual((self.api.answer(path, 'fake'), self.waits()), ('login', {'Unsure.wav': 'sound'}))
        self.assertEqual([r['state'] for r in self.api.answer(path, 'fake', True)], ['fake'])
        self.assertEqual((self.api.getting_ready()['state'], self.finder.asked), ('done', []))
        self.assertEqual(self.row(path)['text'], 'Not searched, because you pressed Skip')

    def test_fake_after_skipping_the_login(self):
        self.add('Dull.flac', 'flac', '3', sound=DULL)
        path = self.unsure()
        self.login = None
        self.assertEqual(self.api.get_ready('3', goal(), True), '')
        self.assertEqual((len(self.api.answer(path, 'fake')), self.api.getting_ready()['state']), (1, 'done'))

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

    def test_the_copy_can_not_be_made(self):
        self.api.before_copy = mock.Mock(side_effect=copies.Problem('There is a folder with this name'))
        r = self.begin(self.wav())
        r.work()
        self.assertEqual((r.state, r.text), ('failed', 'There is a folder with this name'))

    def test_only_a_copy_has_a_name(self):
        r = self.begin(self.wav())
        self.assertEqual((r.status()['folder'], r.status()['login']), (f'Friday ({CDJ})', False), 'from the start')
        self.assertEqual(self.begin(self.wav(), into='here').status()['folder'], '')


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
