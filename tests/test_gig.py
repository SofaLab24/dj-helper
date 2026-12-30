"""python -m unittest - a playlist gets ready for a gig: what happens to each track, and whole runs with a pretend finder."""
import json
import os
import shutil
import subprocess
import threading
import unittest
from unittest import mock

import numpy as np

import api
import copies
import files
import gig
import players
import realquality as q
import replace
import settings
import soulseek
from api import Api
from tests import library
from tests.test_converting import CDJ, RATE, Case, content, write
from tests.test_copies import Threads
from tests.test_realquality import write as encode
from tests.test_soulseek import PretendNetwork, World, file

NOISE = (np.random.default_rng(5).standard_normal((2, RATE * 5)) * .08).astype('f4')
SPECTRUM = np.fft.rfft(NOISE)
SPECTRUM[:, np.fft.rfftfreq(NOISE.shape[1], 1 / RATE) > 16000] = 0
DULL = np.fft.irfft(SPECTRUM).astype('f4')          # like something that was a 128k once
NEW = 'CDJ-3000'
FINDER = soulseek.Finder                            # the tests put a pretend one in its place


def goal(sound='320+', player=CDJ, into='copy'):
    return dict(sound=sound, player=player, into=into)


class Rules(unittest.TestCase):
    """What happens to a track."""

    def result(self, kind='WAV', verdict=q.OK, level=320, bits=16, rate=RATE, **more):
        lossless = kind in ('WAV', 'AIFF', 'FLAC')
        problems = players.problems(kind, dict(OGG='ogg', AIFF='aiff').get(kind, kind.lower()), rate, bits if lossless else 0)
        return {**q.result('x', verdict), 'claims': f'{kind} lossless' if lossless else f'{kind} 320', 'level': level, 'problems': problems, **more}

    def test_the_table(self):
        small, good, old = goal('MP3 320'), goal(player=NEW), goal()
        for name, r, *wanted in (
                #                                                     MP3 320  CDJ-3000  CDJ-2000
                ('MP3', self.result('MP3'), '', '', ''),
                ('WAV', self.result(), 'mp3', '', ''),
                ('FLAC', self.result('FLAC'), 'mp3', '', 'aiff'),
                ('32-bit WAV', self.result(bits=32), 'mp3', 'aiff', 'aiff'),
                ('OGG', self.result('OGG'), 'find', 'find', 'find'),
                ('fake', self.result(verdict=q.FAKE, level=128), 'find', 'find', 'find'),
                ('fake FLAC', self.result('FLAC', q.FAKE, 128), 'find', 'find', 'find'),
                ('honest 192k', self.result('MP3', level=192), 'find', 'find', 'find'),
                ('cut off', self.result(stops=100), 'find', 'find', 'find'),
                ('gone', self.result(verdict=q.MISSING), 'find', 'find', 'find'),
                ('unreadable', self.result(verdict=q.ERROR), 'find', 'find', 'find'),
                ('fake WAV worth 320', self.result(verdict=q.FAKE), 'mp3', '', ''),
                ('fake FLAC worth 320', self.result('FLAC', q.FAKE), 'mp3', '', 'aiff'),
                ('fake that nobody knows', self.result(verdict=q.FAKE, level=0), 'find', 'find', 'find'),
                ('not sure', self.result('MP3', q.CHECK, 160), 'ask', 'ask', 'ask'),
                ('not sure, but worth 320', self.result('MP3', q.CHECK), '', '', ''),
                ('not sure, but worth 320', self.result('FLAC', q.CHECK), 'mp3', '', 'aiff'),
                ('not sure, and refused', self.result('FLAC', q.CHECK, 0), 'ask', 'ask', 'ask'),
                ('not sure, and cut off', self.result(verdict=q.CHECK, stops=100), 'find', 'find', 'find'),
                ('could not be converted', self.result('FLAC', broken=True), 'find', '', 'find')):
            self.assertEqual([gig.what(r, g) for g in (small, good, old)], wanted, name)

    def test_the_mark_and_the_gig(self):
        """Two questions: a WAV that sounds like a 320 is a fake, and good enough."""
        for kind in ('WAV', 'FLAC', 'MP3'):
            for verdict, mark, bad in ((q.FAKE, 'fake', 'find'), (q.CHECK, 'unsure', 'ask')):
                for level, wanted in ((320, ''), (192, bad), (0, bad)):
                    r = self.result(kind, verdict, level)
                    self.assertEqual((q.state(r), gig.what(r, goal(player=NEW))), (mark, wanted), (kind, verdict, level))
                self.assertEqual(gig.what(self.result(kind, verdict, 320), goal(player=NEW), 'fake'), 'find', 'the owner heard it')

    def test_an_upgrade(self):
        up = gig.upgrade(dict(player=CDJ), True)
        self.assertEqual((up['into'], up['player'], gig.upgrade({}, False)['into']), ('here', CDJ, 'loose'))
        for wanted, r in (('find', self.result(verdict=q.FAKE)), ('find', self.result('MP3', level=192)), ('find', self.result(stops=9)), ('find', self.result(verdict=q.MISSING)),
                          ('', self.result(verdict=q.CHECK, level=128)), ('', self.result()), ('', self.result(bits=32)), ('', self.result('FLAC'))):
            self.assertEqual(gig.what(r, up), wanted, 'and nothing is converted')
        self.assertEqual(gig.what(self.result(verdict=q.FAKE), up, none=True), '')

    def test_it_might_not_play(self):
        r = {**self.result(), 'problems': players.problems('WAV', 'wav', RATE, 16, True)}
        self.assertEqual([gig.what(r, goal(sound)) for sound in ('320+', 'MP3 320')], ['aiff', 'mp3'])

    def test_every_player(self):
        self.assertEqual(gig.what(self.result('FLAC'), goal(player='')), 'aiff')

    def test_what_the_owner_said(self):
        unsure = self.result('FLAC', q.CHECK, 160)
        self.assertEqual([gig.what(unsure, g, 'good') for g in (goal('MP3 320'), goal(player=NEW), goal())], ['mp3', '', 'aiff'])
        self.assertEqual(gig.what(unsure, goal(), 'fake'), 'find')
        self.assertEqual(gig.what({**unsure, 'stops': 9}, goal(), 'good'), 'find')

    def test_nobody_has_a_better_one(self):
        for name, r, *wanted in (('fake FLAC', self.result('FLAC', q.FAKE, 128), '', 'mp3', 'aiff'),
                                 ('fake WAV', self.result(verdict=q.FAKE, level=128), '', 'mp3', ''),
                                 ('fake MP3', self.result('MP3', q.FAKE, 128), '', '', ''),
                                 ('OGG', self.result('OGG'), 'mp3', 'mp3', 'mp3'),
                                 ('gone', self.result(verdict=q.MISSING), '', '', ''),
                                 ('can not be converted', self.result('FLAC', q.FAKE, broken=True), '', '', '')):
            self.assertEqual([gig.what(r, g, none=True) for g in (goal(player=NEW), goal('MP3 320'), goal())], wanted, name)


class Goals(unittest.TestCase):
    def test_each_playlist_has_its_own(self):
        settings = dict(player=CDJ, goal=goal('MP3 320'), goals={'1': goal(player=NEW)})
        self.assertEqual(gig.goal(settings, '1'), goal(player=NEW))
        self.assertEqual(gig.goal(settings, '2'), goal('MP3 320'), 'the last one that was used')
        self.assertEqual(gig.goal(settings, '1', dict(into='here')), goal(player=NEW, into='here'))
        self.assertEqual(gig.goal(dict(player=CDJ), '1'), goal())

    def test_damaged_settings(self):
        self.assertEqual(gig.goal(dict(goal=5, goals=[], player='x'), '1', dict(sound='x', player=[], into=None)), goal(player=''))


class Finder:
    """Pretends to be the one in soulseek.py. files: name of the track -> the files that people have for it."""

    def __init__(self, home):
        self.home, self.files, self.asked, self.tracks, self.state, self.text = home, {}, [], [], 'idle', ''
        self.mp3_first, self.meanwhile, self.stops, self.looks = None, lambda: None, 0, 0

    def start(self, wanted, limit, folder, types, share, refuse, mp3_first):
        self.mp3_first, self.state = mp3_first, 'working'
        self.asked += [os.path.basename(w['path']) for w in wanted]
        self.refuse, self.types, self.picky = refuse, types, {w['path'] for w in wanted if w.get('lossless')}
        self.tracks = [dict(path=w['path'], state='waiting', text='', new='') for w in wanted]

    def status(self):
        """One more track every second time."""
        self.meanwhile()
        self.looks += 1
        t = next((t for t in self.tracks if t['state'] == 'waiting'), None)
        if t and self.looks % 2:
            t['text'] = 'Waiting for the next search'
        elif t and self.state == 'working':
            t.update(state='not found', text='Nobody has a file that fits')
            for f in self.files.get(os.path.basename(t['path']), []):
                if self.refuse(r := q.analyze(f)) or t['path'] in self.picky and q.bars(r) != '3':
                    t.update(state='only fakes', text='1 not good enough')
                    continue
                os.makedirs(self.home, exist_ok=True)
                new = replace.free_name(os.path.join(self.home, os.path.basename(f)))
                shutil.copyfile(f, new)
                t.update(state='found', text='', new=new)
                break
        elif self.state == 'working':
            self.state = 'done'
        return dict(state=self.state, text=self.text, better=self.state == 'working', new=[],
                    done=sum(t['state'] in ('found', 'only fakes', 'not found') for t in self.tracks), total=len(self.tracks), tracks=[dict(t) for t in self.tracks])

    def stop(self):
        self.state, self.stops = 'stopped', self.stops + 1

    def look(self, *_):
        """New tracks."""

    knows = good_enough = download = look


class Gig(Case):
    """Friday has Good.wav, Song.wav with 32 bits, gone.mp3 and Fake.flac, which is in Saturday too."""

    def setUp(self):
        super().setUp()
        self.finder = Finder(self.home)
        soulseek.Finder.return_value = self.finder
        self.login = ('me', 'x')
        self.other, self.compared = False, []
        for target, name, value in ((copies, 'ProcessPoolExecutor', Threads), (soulseek, 'load_login', lambda: self.login), (gig, 'LOOK', 0), (gig, 'ASK', 0)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.fake = self.add('Fake.flac', 'flac', '1', '2', sound=DULL)
        self.shelf = os.path.join(self.tmp, 'Somebody else')
        os.makedirs(self.shelf)
        self.better = self.somebody('Fake.flac', 'Better.flac', 'flac')
        self.api.library()

    def apart(self, work, *args):
        if work is replace.compare:
            self.compared.append(args)
            return None if self.other else 0.0
        return super().apart(work, *args)

    def add(self, name, codec, *playlists, sound=NOISE, cues=0, **more):
        path = os.path.join(self.music, name)
        encode(path, codec, sound, **more)
        db = library.connect(self.library)
        library.track(db, name, path, *playlists)
        for n in range(cues):
            library.add(db, 'djmdCue', ID=f'{name}{n}', ContentID=name)
        db.commit()
        db.close()
        return path

    def somebody(self, track, name, codec, sound=NOISE, **more):
        """has this file for a track."""
        path = os.path.join(self.shelf, name)
        encode(path, codec, sound, **more)
        self.finder.files.setdefault(track, []).append(path)
        return path

    def cues(self, track, n=1):
        db = library.connect(self.library)
        for i in range(n):
            library.add(db, 'djmdCue', ID=f'{track}-{i}', ContentID=track)
        db.commit()
        db.close()

    def ready(self, playlist='1', **more):
        """What Start does. -> how far it is after that"""
        self.assertEqual(self.api.get_ready(playlist, goal(**more)), '')
        return self.api.getting_ready()

    def row(self, path):
        return next(t for t in self.api.getting_ready()['tracks'] if t['path'] == path)

    def waits(self):
        return {os.path.basename(t['path']): t['ask'] for t in self.api.getting_ready()['tracks'] if t['ask']}

    def listed(self, of=f'Friday ({CDJ})'):
        """The files in the playlist file of the copy, and all of them have to be there."""
        path = os.path.join(self.home, of, of + '.m3u8')
        if not os.path.isfile(path):
            return None
        files = [line for line in content(path).decode('utf-8').split('\r\n') if line and line[0] != '#']
        self.assertEqual([f for f in files if not os.path.isfile(f)], [])
        return [os.path.relpath(f, self.tmp) for f in files]

    def names(self, **more):
        return [os.path.basename(p) for p in self.listed(**more)]

    def reopened(self):
        """The app was closed in the meantime."""
        self.api = Api()
        self.api.library()

    def unsure(self):
        """A file with a rate that is too low to judge it."""
        path = self.add('Unsure.wav', 'pcm_s16le', '3', sr=22050)
        self.api.library()
        self.assertEqual(self.api._list.rows[path]['verdict'], q.CHECK)
        return path

    def halves(self):
        return [f for _, _, files in os.walk(self.tmp) for f in files if f.endswith(('.part', '.new'))]


class Planning(Gig):
    def test_each_track_and_the_size(self):
        p = self.api.plan('1', goal())
        self.assertEqual({os.path.basename(t['path']): t['do'] for t in p['tracks']}, {'Good.wav': '', 'Song.wav': 'aiff', 'gone.mp3': 'find', 'Fake.flac': 'find'})
        rows = self.api._list.rows
        self.assertEqual(p['size'], os.path.getsize(self.good) + int(rows[self.song]['seconds'] * RATE * 3) + 360 * 176400 + int(rows[self.fake]['seconds'] * 176400))
        self.assertEqual((self.finder.asked, self.converted, os.path.exists(self.home)), ([], [], False))
        self.assertGreater(p['seconds'], 2 * soulseek.SEARCH_GAP)

    def test_mp3(self):
        p = self.api.plan('1', goal('MP3 320'))
        rows = self.api._list.rows
        self.assertEqual(p['size'], sum(int((rows[f]['seconds'] or 360) * 40000) for f in (self.good, self.song, self.gone, self.fake)))
        self.assertEqual([t['do'] for t in p['tracks']], ['mp3', 'mp3', 'find', 'find'])

    def test_twice_in_the_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = '11' WHERE ID = '1-3'")
        self.api.library()
        self.assertEqual([os.path.basename(t['path']) for t in self.api.plan('1', goal())['tracks']], ['Good.wav', 'Song.wav', 'Fake.flac'])

    def test_what_was_found_already(self):
        before = self.api.plan('1', goal())
        self.ready()
        p = self.api.plan('1', goal())
        self.assertEqual(before['seconds'] - p['seconds'], soulseek.SEARCH_GAP)
        with mock.patch.object(q, 'scan', side_effect=AssertionError('it read a file')):
            self.assertEqual(self.api.plan('1', goal()), p)

    def test_the_goal_is_remembered_when_it_starts(self):
        self.api.plan('1', goal('MP3 320'))
        self.assertEqual(self.api.plan('1')['goal'], goal(player=''), 'only looked at')
        self.ready(sound='MP3 320')
        self.ready('3', player=NEW)
        self.reopened()
        self.assertEqual([self.api.plan(p)['goal'] for p in '123'], [goal('MP3 320'), goal(player=NEW), goal(player=NEW)])

    def test_a_goal_that_can_not_be_remembered_does_not_stop_it(self):
        with mock.patch.object(settings, 'save', side_effect=OSError('in use')):
            self.assertEqual(self.ready('3')['state'], 'done')

    def test_without_a_login(self):
        self.login = None
        self.assertEqual(len(self.api.plan('1', goal())['tracks']), 4)
        self.assertEqual(self.api.get_ready('1', goal()), 'login')
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))
        self.assertEqual(self.ready('3')['state'], 'done', 'nothing has to be found')

    def test_skip_the_login(self):
        self.login = None
        self.assertEqual(self.api.get_ready('1', goal(), True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.names(), self.finder.asked), ('done', ['Good.wav', 'Song.aiff', 'Fake.aiff'], []))
        self.assertIn('Log in to Soulseek', self.row(self.fake)['text'])

    def test_a_check_that_was_stopped(self):
        del self.api._list.rows[self.good]
        for answer in (self.api.plan('1', goal()), self.api.get_ready('1', goal())):
            self.assertIn('only checked in part', answer)


class Copy(Gig):
    def test_everything_that_is_needed(self):
        before, music = content(self.library), {p: content(os.path.join(self.music, p)) for p in os.listdir(self.music)}
        s = self.ready()
        self.assertEqual((s['state'], s['done'], s['total'], s['text']), ('done', 3, 3, ''))
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'Better.aiff'], 'the order of Friday')
        self.assertEqual(self.listed()[0], r'Music\Good.wav')
        self.assertEqual((s['folder'], os.path.basename(s['file'])), (f'Friday ({CDJ})', f'Friday ({CDJ}).m3u8'))
        self.assertEqual((content(self.library), {p: content(os.path.join(self.music, p)) for p in os.listdir(self.music)}), (before, music))
        for path in self.listed():
            r = q.analyze(os.path.join(self.tmp, path))
            self.assertEqual((r['verdict'], players.refused(r, CDJ, False)), (q.OK, False), path)
        self.assertIn("isn't in the copy", self.row(self.gone)['text'])
        self.assertEqual(self.row(self.fake)['new'], os.path.join(self.home, 'Better.flac'))
        self.assertTrue(self.api._known(self.row(self.fake)['new']), 'to listen to it')
        self.assertFalse(self.finder.mp3_first)

    def test_mp3(self):
        self.somebody('gone.mp3', 'There.mp3', 'libmp3lame', kbps=320)
        s = self.ready(sound='MP3 320')
        self.assertEqual((s['state'], self.waits()), ('almost', {'gone.mp3': 'new'}), 'nothing to compare')
        self.api.answer(self.gone, 'use')
        self.assertEqual(self.names(of='Friday (MP3 320)'), ['Good.mp3', 'Song.mp3', 'There.mp3', 'Better.mp3'])
        self.assertTrue(self.finder.mp3_first)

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
        self.assertEqual(self.api.answer(self.fake, 'good'), '')
        self.assertEqual(self.waits(), {'Fake.flac': 'new'}, 'not an answer to that')
        self.assertEqual(self.api.answer(self.fake, 'use'), '')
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
        self.assertEqual(self.api.answer(path, 'fake'), '')
        self.assertEqual((self.finder.asked, self.names(of=f'Sunday ({CDJ})')), (['Unsure.wav'], ['Good.wav', 'Song.aiff', 'Sure.wav']))

    def test_fake_without_a_login(self):
        path = self.unsure()
        self.login = None
        self.ready('3')
        self.assertEqual((self.api.answer(path, 'fake'), self.waits()), ('login', {'Unsure.wav': 'sound'}))
        self.assertEqual(self.api.answer(path, 'fake', True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.finder.asked), ('done', []))
        self.assertIn('Log in to Soulseek', self.row(path)['text'])

    def test_fake_after_skipping_the_login(self):
        self.add('Dull.flac', 'flac', '3', sound=DULL)
        path = self.unsure()
        self.login = None
        self.assertEqual(self.api.get_ready('3', goal(), True), '')
        self.assertEqual((self.api.answer(path, 'fake'), self.api.getting_ready()['state']), ('', 'done'))

    def test_an_answer_while_it_works(self):
        path = self.unsure()
        self.change("UPDATE djmdSongPlaylist SET ContentID = 'Fake.flac' WHERE ID = '3-1'")
        self.api.library()
        self.finder.meanwhile = lambda: self.api.answer(path, 'good')
        self.assertEqual((self.ready('3')['state'], self.names(of=f'Sunday ({CDJ})')), ('done', ['Better.aiff', 'Song.aiff', 'Unsure.aiff']))

    def test_an_answer_while_it_makes_the_copy(self):
        self.other, real = True, copies.convert

        def convert(*job):
            self.api.answer(self.fake, 'use')
            return real(*job)
        with mock.patch.object(copies, 'convert', convert):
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

    def test_again_only_does_what_is_new(self):
        self.ready()
        with mock.patch.object(copies, 'convert', side_effect=AssertionError):
            self.assertEqual(self.ready()['state'], 'done')
            self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac', 'gone.mp3'], 'only what nobody had')
        os.utime(self.fake)
        self.ready()
        self.assertEqual(self.finder.asked[3:], ['gone.mp3', 'Fake.flac'], 'the old one was changed')

    def test_a_broken_file_is_looked_for(self):
        self.somebody('Song.wav', 'Song from somebody.wav', 'pcm_s16le')
        real = copies.convert

        def convert(source, *more):
            return 'broken' if source == self.song else real(source, *more)
        with mock.patch.object(copies, 'convert', convert):
            s = self.ready()
        self.assertEqual((s['state'], self.names()), ('done', ['Good.wav', 'Song from somebody.wav', 'Better.aiff']))
        self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac', 'Song.wav'])

    def test_a_broken_file_that_nobody_has(self):
        with mock.patch.object(copies, 'convert', return_value='broken'):
            s = self.ready()
        self.assertEqual((s['state'], s['done'], self.names()), ('done', 3, ['Good.wav', 'Song.wav', 'Better.flac']))
        self.assertIn("can't be converted", self.row(self.fake)['text'])


class Here(Gig):
    def test_everything_that_is_needed(self):
        s = self.ready(into='here')
        self.assertEqual((s['state'], s['done'], s['total']), ('done', 3, 3))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['Song.wav', 'Better.flac'], ['Good.wav', 'Song.wav']])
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
        with mock.patch.object(copies, 'convert', side_effect=AssertionError):
            self.ready(into='here')
        self.assertEqual((self.order('1'), self.finder.asked), (['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['gone.mp3']), 'the same files again')

    def test_mp3(self):
        self.ready(into='here', sound='MP3 320')
        self.assertEqual(self.orders(), [['Good.mp3', 'Song.mp3', 'gone.mp3', 'Better.mp3'], ['Song.wav', 'Better.flac'], ['Good.wav', 'Song.wav']])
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
        self.assertEqual((self.api.getting_ready()['state'], self.orders()[:2]), ('done', [['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.flac'], ['Song.wav', 'Fake.flac']]))

    def test_another_version_and_cues_are_one_question(self):
        self.other = True
        self.cues('Fake.flac', 2)
        self.ready(into='here')
        self.assertIn('Has 2 cues, and they stay with the old track. May be another version', self.row(self.fake)['text'])
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], self.order('2')), ('done', ['Song.wav', 'Better.flac']))

    def test_nobody_has_a_better_one(self):
        self.finder.files.clear()
        self.ready(into='here')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.aiff'], ['Song.wav', 'Fake.flac']], 'converted only here')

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
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'], ['Song.wav', 'Better.flac']])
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
        self.assertEqual((self.api.getting_ready()['state'], self.order('2')), ('done', ['Song.wav', 'Better.flac']))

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
        with mock.patch.object(copies, 'convert', side_effect=AssertionError):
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
        real = copies.convert
        with mock.patch.object(copies, 'convert', lambda source, *more: 'broken' if source == self.song else real(source, *more)):
            self.ready(into='here')
        self.assertEqual(self.orders()[:2], [['Good.wav', 'Whole.wav', 'gone.mp3', 'Better.aiff'], ['Whole.wav', 'Better.flac']])

    def test_a_better_one_that_can_not_be_converted(self):
        with mock.patch.object(copies, 'convert', return_value='broken'):
            self.assertEqual(self.ready(into='here')['state'], 'done')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Better.flac'])
        self.assertIn("can't be converted", self.row(self.fake)['text'])


class Stopping(Gig):
    def test_while_it_looks(self):
        """What was found is used by the next one, also after closing the app."""
        self.somebody('gone.mp3', 'There.mp3', 'libmp3lame', kbps=320)

        def meanwhile():
            if any(t['state'] == 'found' for t in self.finder.tracks):
                self.finder.state = 'pausing'       # and doesn't find any more
                self.api.stop_getting_ready()
        self.finder.meanwhile = meanwhile
        self.assertEqual((self.ready()['state'], self.listed(), self.halves()), ('stopped', None, []))
        self.assertGreaterEqual(self.finder.stops, 1)
        self.finder.meanwhile = lambda: None
        self.finder.asked.clear()
        self.reopened()
        self.ready()
        self.assertEqual(self.finder.asked, ['Fake.flac'])
        self.api.answer(self.gone, 'use')
        self.assertEqual(self.names(), ['Good.wav', 'Song.aiff', 'There.mp3', 'Better.aiff'])

    def test_while_it_converts(self):
        for into in ('copy', 'here'):
            with self.subTest(into):
                real, done = copies.convert, []

                def convert(source, *more):
                    why = real(source, *more)
                    done.append(source)
                    self.api.stop_getting_ready()
                    return why
                with mock.patch.object(copies, 'convert', convert), mock.patch.object(q, 'WORKERS', 1):
                    self.assertEqual(self.ready(into=into)['state'], 'stopped')
                self.assertEqual((self.listed(), self.halves()), (None, []))
                self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])
                self.reopened()
                again = []
                with mock.patch.object(copies, 'convert', lambda source, *more: again.append(source) or real(source, *more)):
                    self.assertEqual(self.ready(into=into)['state'], 'done')
                self.assertFalse(set(again) & set(done[:1]), 'the first one is not converted again')
                self.assertEqual(self.names() if into == 'copy' else self.order('1'), ['Good.wav', 'Song.aiff', 'Better.aiff'] if into == 'copy' else
                                 ['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'])
                self.api.delete_copy(f'Friday ({CDJ})')

    def test_an_old_copy_stays_as_it_was(self):
        self.ready('3')
        of = f'Sunday ({CDJ})'
        before = self.listed(of=of), content(os.path.join(self.home, of, 'Song.aiff'))
        self.change("UPDATE djmdSongPlaylist SET ContentID = 'Fake.flac' WHERE ID = '3-1'")
        write(self.song, seconds=7)
        self.api.library()
        real = copies.convert

        def convert(*job):
            self.api.stop_getting_ready()
            return real(*job)
        with mock.patch.object(copies, 'convert', convert):
            self.assertEqual(self.ready('3')['state'], 'stopped')
        self.assertEqual((self.listed(of=of), content(os.path.join(self.home, of, 'Song.aiff')), self.halves()), (*before, []))
        self.ready('3')
        self.assertEqual(self.names(of=of), ['Better.aiff', 'Song.aiff'])
        self.assertNotEqual(content(os.path.join(self.home, of, 'Song.aiff')), before[1])

    def test_while_it_puts_them_in(self):
        real = replace.put

        def put(*args):
            self.api._gig._stop.set()
            return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.assertEqual(self.ready(into='here')['state'], 'stopped')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Fake.flac'])
        self.right()
        self.ready(into='here')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.aiff', 'gone.mp3', 'Better.aiff'])

    def test_the_pc_goes_off(self):
        """In the middle of a copy: what has its name already is used."""
        real = copies._several

        def off(jobs, stop, heard):
            first, *others = jobs
            real({first: jobs[first]}, stop, heard)
            for name in others:
                with open(jobs[name][1] + '.part', 'wb') as f:
                    f.write(b'half')
            raise SystemExit
        with mock.patch.object(copies, '_several', off), self.assertRaises(SystemExit):
            self.ready()
        self.reopened()
        self.assertEqual((self.listed(), [c['state'] for c in self.api.copies()], self.halves()), (None, ['unfinished'], []))
        again = []
        convert = copies.convert
        with mock.patch.object(copies, 'convert', lambda source, *more: again.append(source) or convert(source, *more)):
            self.ready()
        self.assertEqual((len(again), self.names()), (1, ['Good.wav', 'Song.aiff', 'Better.aiff']))

    def test_a_track_that_was_just_finished(self):
        """Stopped before anybody heard of it: then it doesn't stay behind without a name."""
        def unheard(jobs, stop, heard):
            for job in jobs.values():
                self.assertEqual(copies.convert(*job), '')
            self.api.stop_getting_ready()
        with mock.patch.object(copies, '_several', unheard):
            self.assertEqual([self.ready(into=into)['state'] for into in ('copy', 'here')], ['stopped'] * 2)
        self.assertEqual((self.halves(), os.listdir(self.home)), ([], ['Better.flac']))

    def test_almost(self):
        self.other = True
        self.ready()
        self.api.stop_getting_ready()
        self.assertEqual((self.api.getting_ready()['state'], self.names()), ('stopped', ['Good.wav', 'Song.aiff', 'Fake.flac']))
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.names()[-1], 'Fake.flac')

    def test_almost_is_never_ready(self):
        self.other = True
        state = lambda: [c['state'] for c in self.api.copies()]
        self.assertEqual((self.ready()['state'], state()), ('almost', ['unfinished']))
        self.reopened()
        self.assertEqual(state(), ['unfinished'], 'the app was closed')
        self.assertEqual((self.ready()['state'], self.waits()), ('almost', {'Fake.flac': 'new'}))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.api.getting_ready()['state'], state()), ('done', ['']))

    def test_stopped_after_an_answer_that_is_not_in_the_copy_yet(self):
        path, real = self.unsure(), copies.convert

        def convert(*job):
            self.api.answer(path, 'fake')
            return real(*job)
        self.finder.meanwhile = self.api.stop_getting_ready
        with mock.patch.object(copies, 'convert', convert):
            self.assertEqual(self.ready('3')['state'], 'stopped')
        self.assertEqual([c['state'] for c in self.api.copies()], ['unfinished'])

    def test_questions_that_can_not_be_written_down(self):
        with mock.patch.object(copies.Copies, 'asks', side_effect=OSError):
            self.assertEqual(self.ready()['state'], 'done')

    def test_a_full_disk(self):
        for into in ('copy', 'here'):
            with mock.patch.object(copies, '_tags', side_effect=OSError(28, 'No space')):
                s = self.ready(into=into)
            self.assertEqual((s['state'], 'disk is full' in s['text'], self.listed(), self.halves()), ('failed', True, None, []))
            with mock.patch.object(copies.shutil, 'disk_usage', return_value=mock.Mock(free=5)):
                s = self.ready(into=into)
            self.assertEqual((s['state'], 'not enough space' in s['text'], self.listed()), ('failed', True, None))
            self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])
        self.assertEqual(self.finder.asked.count('Fake.flac'), 1, 'what was found is still there')

    def test_a_problem_with_soulseek(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'login', 'Soulseek says that the password is wrong.'
        self.finder.meanwhile = meanwhile
        s = self.ready()
        self.assertEqual((s['state'], s['text'], self.listed()), ('failed', 'Soulseek says that the password is wrong.', None))
        self.assertEqual(self.api.get_ready('1', goal(), True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.names()[-1]), ('done', 'Fake.aiff'))

    def test_skip_while_soulseek_is_down(self):
        texts = []

        def meanwhile():
            self.finder.state, self.finder.text = 'pausing', 'It goes on at 21:40.'
            texts.append(self.api.getting_ready()['text'])
            if len(texts) > 4:
                self.api.skip_soulseek()
        self.finder.meanwhile = meanwhile
        s = self.ready()
        self.assertEqual((s['state'], s['text'], texts[4], self.finder.stops), ('done', '', 'It goes on at 21:40.', 1))
        self.assertEqual((self.row(self.fake)['text'], self.names()), ('Soulseek could not be reached', ['Good.wav', 'Song.aiff', 'Fake.aiff']))
        self.finder.meanwhile, self.finder.text = lambda: None, ''
        self.assertEqual((self.ready()['state'], self.names()[-1]), ('done', 'Better.aiff'))

    def test_soulseek_is_down(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'problem', 'No connection to Soulseek.'
        self.finder.meanwhile = meanwhile
        s = self.ready()
        self.assertEqual((s['state'], self.row(self.fake)['text'], self.names()), ('done', 'No connection to Soulseek.', ['Good.wav', 'Song.aiff', 'Fake.aiff']))
        self.finder.meanwhile, self.finder.text = lambda: None, ''
        self.assertEqual((self.ready()['state'], self.finder.asked.count('Fake.flac'), self.names()[-1]), ('done', 2, 'Better.aiff'))
        self.finder.meanwhile = meanwhile
        self.assertEqual((self.ready(into='here')['state'], self.order('1')[1]), ('done', 'Song.aiff'))


class Together(Gig):
    """With everything else that the window can do."""

    def test_one_at_a_time(self):
        said = []

        def meanwhile():
            if not said:
                said.extend((self.api.get_ready('2', goal()), self.api.undo(self.song, None), self.api.upgrade([self.fake], None), self.api.look('something'), self.api.download([])))
        self.finder.meanwhile = meanwhile
        self.ready()
        self.assertEqual(said, ['DJ Helper is getting Friday ready. Wait until it is finished, or stop it'] * 3 + [''] * 2, 'new tracks can be looked for meanwhile')
        self.assertEqual(self.order('1'), ['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'])

    def test_what_is_in_the_way(self):
        with self.api._replacing:
            self.assertIn('busy with your library', self.api.get_ready('1', goal()))
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))

    def test_first_a_copy_then_the_playlist(self):
        """The trap: the better version moves away from where the copy looks for it."""
        for player in (CDJ, NEW):
            self.ready(player=player)
        old, new = f'Friday ({CDJ})', f'Friday ({NEW})'
        self.finder.asked.clear()
        self.ready(into='here')
        there = os.path.join(self.music, 'Better.flac')
        self.assertEqual(self.finder.asked, ['gone.mp3'], 'nothing is downloaded twice')
        self.assertTrue(os.path.isfile(there))
        self.assertEqual((self.names(of=old), self.listed(of=new)[-1]), (['Good.wav', 'Song.aiff', 'Better.aiff'], r'Music\Better.flac'))
        for name in ('Better.aiff', 'Better.flac'):
            self.api.undo(os.path.join(self.music, name), None)
        self.assertFalse(os.path.isfile(there))
        self.assertEqual((len(self.names(of=old)), self.listed(of=new)[-1]), (3, r'DJ Helper\Better.flac'), 'and back')
        self.assertEqual([self.api.delete_copy(of) for of in (old, new)], [{}, {}], 'the converted files can still be deleted')
        self.assertEqual(sorted(os.listdir(self.home)), ['Better.aiff', 'Better.flac'])

    def test_a_copy_of_the_playlist_after_that(self):
        """The other way: the copy uses files that Undo moves back."""
        self.ready(into='here')
        self.ready(player=NEW)
        of = f'Friday ({NEW})'
        self.assertEqual(self.listed(of=of), [r'Music\Good.wav', r'Music\Song.aiff', r'Music\Better.aiff'])
        self.api.undo(os.path.join(self.music, 'Song.aiff'), None)
        self.assertEqual(self.listed(of=of), [r'Music\Good.wav', r'DJ Helper\Song.aiff', r'Music\Better.aiff'])

    def test_a_check_in_the_middle(self):
        """The list was read before the change, so the change waits for the end of the check."""
        def meanwhile():
            self.api._list.state = 'scanning'
        self.finder.meanwhile = meanwhile
        waits = []

        def wait(seconds):
            waits.append(self.order('1'))
            self.finder.meanwhile = lambda: None
            self.api._list.state = 'done'
        with mock.patch.object(gig.multiprocessing, 'Event') as event:
            event.return_value.is_set.return_value = False
            event.return_value.wait = lambda s: wait(s) if s == .3 else None
            self.ready(into='here')
        self.assertEqual(waits, [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac']])
        self.right()

    def test_damaged_memory(self):
        for text in ('', '5', '[]', '{"found": 5}', '{"found": {"x": 5}}', '{"found": {"x": [1, 2, 3]}}'):
            os.makedirs(os.path.dirname(settings.beside('gig.json')), exist_ok=True)
            with open(settings.beside('gig.json'), 'w') as f:
                f.write(text)
            self.api = Api()
            self.api.library()
            self.assertEqual(self.ready()['state'], 'done', text)


class Upgrade(Gig):
    """One press: a better version is found, checked and put into every playlist that has the old one."""

    def up(self, *paths, place=None):
        self.assertEqual(self.api.upgrade(list(paths) or [self.fake], place), '')
        return self.api.getting_ready()

    def before(self):
        return [['Good.wav', 'Song.wav', 'gone.mp3', 'Fake.flac'], ['Song.wav', 'Fake.flac'], ['Good.wav', 'Song.wav']]

    def flac(self):
        """The owner has a player that takes it."""
        settings.save(player=NEW)

    def test_one_track(self):
        self.flac()
        music = content(self.fake)
        s = self.up(place='1')
        self.assertEqual((s['state'], s['done'], s['total'], s['playlist'], s['text']), ('done', 1, 1, '1', ''))
        self.assertEqual(self.orders(), [['Good.wav', 'Song.wav', 'gone.mp3', 'Better.flac'], ['Song.wav', 'Better.flac'], ['Good.wav', 'Song.wav']])
        self.right()
        self.assertEqual((content(self.fake), self.converted, self.api.copies()), (music, [], []))
        change, = self.api.changed(0)
        old, new = change['rows']
        self.assertEqual((change['old'], old['away'], new['path'], new['became'], new['undo'], new['was']),
                         (self.fake, True, os.path.join(self.music, 'Better.flac'), 'Replaced', [['1', '2']], dict(name='Fake.flac', state='fake')))
        self.assertEqual((new['state'], new['bars'], self.api.changed(1)), ('good', '3', []))
        self.assertEqual(settings.load(), dict(player=NEW), 'the goal of the last gig stays')

    def test_undo(self):
        self.flac()
        self.up()
        gone, old = self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual((gone['away'], old['path'], old['back'], self.orders(), os.listdir(self.home)), (True, self.fake, True, self.before(), ['Better.flac']))
        self.right()
        self.finder.asked.clear()
        self.up()
        self.assertEqual((self.order('2'), self.finder.asked), (['Song.wav', 'Better.flac'], []), 'the same file again')

    def test_only_what_is_bad(self):
        self.up(self.good, self.song, self.gone, self.fake, 'C:/Windows/notepad.exe')
        self.assertEqual(self.finder.asked, ['gone.mp3', 'Fake.flac'])
        self.assertEqual(self.api.upgrade([self.good], None), '')

    def test_nothing_is_converted(self):
        """The player takes no FLAC, so the better FLAC is no better."""
        settings.save(player=CDJ)
        self.up()
        self.assertEqual((self.orders(), self.finder.types, self.row(self.fake)['state']), (self.before(), soulseek.TYPES, 'ready'))
        self.assertIn('Nobody has a better one', self.row(self.fake)['text'])
        self.somebody('Fake.flac', 'Plain.wav', 'pcm_s16le')
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Plain.wav'])

    def worth_320(self):
        self.api._list.rows[self.fake].update(verdict=q.FAKE, level=320, claims='WAV lossless')

    def test_a_fake_that_sounds_like_a_320_only_gets_a_lossless_one(self):
        self.finder.files.clear()
        self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320)
        self.worth_320()
        self.up()
        self.assertEqual((self.orders(), self.row(self.fake)['text'][:23]), (self.before(), 'Nobody has a better one'))
        self.somebody('Fake.flac', 'Real.wav', 'pcm_s16le')
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Real.wav'])

    def test_another_fake_takes_a_320(self):
        self.finder.files.clear()
        self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320)
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Honest.mp3'])

    def test_an_earlier_320_is_not_lossless_either(self):
        self.finder.files.clear()
        self.up()
        self.api._memory().keep(self.fake, 'found', self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320))
        self.worth_320()
        self.up()
        self.assertEqual(self.orders(), self.before())

    def test_more_can_join(self):
        self.flac()
        self.somebody('gone.mp3', 'There.mp3', 'libmp3lame', kbps=320)
        said = []

        def meanwhile():
            if not said:
                said.append(None)
                said.append(self.api.upgrade([self.gone], None))
                said.append(self.api.upgrade([self.fake], None))
                said.append([(os.path.basename(t['path']), t['state']) for t in self.api.getting_ready()['tracks']])
        self.finder.meanwhile = meanwhile
        s = self.up()
        self.assertEqual(said[1:], ['', '', [('Fake.flac', 'waiting'), ('gone.mp3', 'waiting')]], 'the same one twice is once')
        self.assertEqual((self.finder.asked, s['state'], self.waits()), (['Fake.flac', 'gone.mp3'], 'almost', {'gone.mp3': 'new'}))
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_a_question_stays_while_another_one_is_looked_for(self):
        self.flac()
        self.other = True
        self.up()
        self.up(self.gone)
        self.assertEqual((self.waits(), len(self.api.getting_ready()['tracks'])), ({'Fake.flac': 'new'}, 2))
        self.api.answer(self.fake, 'use')
        self.assertEqual((self.order('2'), self.api.getting_ready()['state']), (['Song.wav', 'Better.flac'], 'done'))

    def test_a_found_one_goes_in_while_the_others_are_looked_for(self):
        self.flac()
        orders = []
        self.finder.meanwhile = lambda: orders.append(self.order('2')[1])
        self.up(self.fake, self.gone)
        self.up(self.gone)
        self.assertIn('Fake.flac', orders)
        self.assertIn('Better.flac', orders)

    def test_another_version_and_cues_wait(self):
        self.flac()
        self.other = True
        self.cues('Fake.flac', 2)
        s = self.up()
        self.assertEqual((s['state'], self.waits(), self.orders()), ('almost', {'Fake.flac': 'new'}, self.before()))
        self.assertIn('Has 2 cues, and they stay with the old track. May be another version', self.row(self.fake)['text'])
        self.assertTrue(self.api._known(self.row(self.fake)['new']), 'to listen to it')
        self.api.answer(self.fake, 'keep')
        self.assertEqual((self.api.getting_ready()['state'], self.orders()), ('done', self.before()))

    def test_only_cues(self):
        self.flac()
        self.cues('Fake.flac')
        self.up()
        self.assertEqual((self.row(self.fake)['text'], self.orders()), ('Has 1 cue, and it stays with the old track', self.before()))
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_login_first(self):
        self.flac()
        self.login = None
        self.assertEqual((self.api.upgrade([self.fake], None), self.api.getting_ready()), ('login', dict(state='idle')))
        self.login = ('me', 'x')
        self.assertEqual(self.up()['state'], 'done')

    def test_a_refused_login(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'login', 'Soulseek says that the password is wrong.'
        self.finder.meanwhile = meanwhile
        s = self.up()
        self.assertEqual((s['state'], s['login'], s['text']), ('failed', True, 'Soulseek says that the password is wrong.'))

    def test_soulseek_is_down(self):
        def meanwhile():
            self.finder.state, self.finder.text = 'problem', 'No connection to Soulseek.'
        self.finder.meanwhile = meanwhile
        s = self.up()
        self.assertEqual((s['state'], s['login'], s['text']), ('failed', False, 'No connection to Soulseek.'))

    def test_rekordbox_is_open(self):
        self.flac()
        looks, seen = [], []

        def programs():
            looks.append(1)
            seen.append((self.api.getting_ready()['state'], self.api.getting_ready()['text']))
            return {'rekordbox.exe'} if len(looks) < 9 else {'explorer.exe'}
        with mock.patch.object(replace, '_programs', programs):
            self.assertEqual(self.up()['state'], 'done')
        self.assertIn(('rekordbox', 'Close rekordbox, then it goes on by itself'), seen)
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_stop(self):
        self.finder.meanwhile = lambda: self.api.stop_getting_ready()
        self.assertEqual((self.up()['state'], self.orders()), ('stopped', self.before()))
        self.finder.meanwhile = lambda: None
        self.flac()
        self.assertEqual((self.up()['state'], self.order('2')), ('done', ['Song.wav', 'Better.flac']))

    def test_a_file_that_is_in_use(self):
        self.flac()
        real = replace.put

        def put(*args):
            with open(args[2]):
                return real(*args)
        with mock.patch.object(replace, 'put', put):
            self.up()
        self.assertIn('Another program uses it', self.row(self.fake)['text'])
        self.assertEqual(self.orders(), self.before())

    def test_no_longer_in_the_library(self):
        self.flac()
        self.change("DELETE FROM djmdContent WHERE ID = 'Fake.flac'", "DELETE FROM djmdSongPlaylist WHERE ContentID = 'Fake.flac'")
        self.up()
        self.assertEqual((self.row(self.fake)['state'], self.api.changed(0)), ('ready', []))
        self.assertIn('library', self.row(self.fake)['text'])

    def test_in_no_playlist(self):
        self.flac()
        self.change("DELETE FROM djmdSongPlaylist WHERE ContentID = 'Fake.flac'")
        self.api.library()
        self.up()
        self.right()
        self.assertEqual([r['name'] for r in self.api.changed(0)[0]['rows']], ['Fake.flac', 'Better.flac'])
        self.assertNotIn(self.fake, self.shown()[0])

    def test_a_folder_only_gets_the_file(self):
        self.flac()
        self.api.scan(self.music)
        s = self.up()
        self.assertEqual((s['state'], self.row(self.fake)['new'], self.compared), ('done', os.path.join(self.home, 'Better.flac'), []))
        self.assertEqual((self.orders(), self.api.changed(0)), (self.before(), []))
        with mock.patch.object(subprocess, 'Popen') as opened:
            self.api.reveal(os.path.join(self.home, 'Better.flac'))
        self.assertTrue(opened.called)

    def test_the_old_file_is_gone(self):
        self.flac()
        os.remove(self.fake)
        self.api.library()
        self.up()
        self.assertEqual((self.waits(), self.compared, self.orders()), ({'Fake.flac': 'new'}, [], self.before()))
        self.assertIn('Your old file is gone, so there is nothing to compare', self.row(self.fake)['text'])
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual(self.orders(), self.before())

    def test_the_new_file_is_gone(self):
        self.flac()
        self.other = True
        self.up()
        os.remove(os.path.join(self.home, 'Better.flac'))
        self.api.answer(self.fake, 'use')
        self.assertEqual(self.orders(), self.before())
        self.assertIn('gone', self.row(self.fake)['text'])

    def test_they_can_not_be_compared(self):
        self.flac()
        with mock.patch.object(api, 'apart', side_effect=ValueError('damaged')):
            self.up()
        self.assertEqual((self.waits(), self.orders()), ({'Fake.flac': 'new'}, self.before()))

    def test_a_second_press(self):
        self.flac()
        self.up()
        there = os.path.join(self.music, 'Better.flac')
        self.assertEqual(self.api.upgrade([self.fake], None), '')
        self.assertEqual((self.finder.asked, self.order('2')), (['Fake.flac'], ['Song.wav', 'Better.flac']))
        self.assertTrue(self.api.undo(there, None))
        self.assertEqual(self.api.undo(there, None), [])
        self.assertEqual(self.orders(), self.before())

    def test_two_presses_at_the_same_moment(self):
        self.flac()
        with self.api._replacing:                   # the first one is just at it
            second = threading.Thread(target=self.api.upgrade, args=([self.fake], None))
            second.start()
            second.join(.1)
            self.assertEqual((second.is_alive(), self.finder.asked), (True, []))
        second.join()
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_undo_after_rekordbox_analyzed_it(self):
        """Then rekordbox knows things about the new one, so it stays where it is."""
        self.flac()
        self.up()
        self.change("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL = 'Better.flac'")
        there = os.path.join(self.music, 'Better.flac')
        self.api.undo(there, None)
        self.assertEqual((self.orders(), os.path.isfile(there)), (self.before(), True))
        self.up()
        self.assertEqual(self.order('2'), ['Song.wav', 'Better.flac'])

    def test_the_old_one_does_not_come_back(self):
        def names():
            self.api.library()
            return sorted(r['name'] for r in self.api.status(0)['results'])
        self.flac()
        self.up()
        self.assertEqual(names(), ['Better.flac', 'Good.wav', 'Song.wav', 'gone.mp3'])
        self.change("INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, created_at, updated_at) VALUES ('again', '3', 'Fake.flac', 9, 'x', 'x')")
        self.assertIn('Fake.flac', names(), 'it is in a playlist again')
        self.change("DELETE FROM djmdSongPlaylist WHERE ID = 'again'", "DELETE FROM djmdContent WHERE FileNameL = 'Better.flac'")
        self.assertIn('Fake.flac', names(), 'the new one was deleted')

    def test_after_undo_nothing_is_remembered(self):
        self.flac()
        self.up()
        self.api.undo(os.path.join(self.music, 'Better.flac'), None)
        self.assertEqual(files.load(settings.beside('replaced.json')), {})

    def test_play_and_show_the_new_file(self):
        self.flac()
        self.up()
        there = os.path.join(self.music, 'Better.flac')
        self.assertEqual((there in self.api._list.paths, self.api._known(os.path.join(self.home, 'Better.flac'))), (True, False))
        self.assertEqual(self.api._list.rows[there]['size'], os.path.getsize(there))

    def test_a_gig_waits_for_it(self):
        said = []
        self.finder.meanwhile = lambda: said or said.append(self.api.get_ready('1', goal()))
        self.up()
        self.assertEqual(said, ['DJ Helper is upgrading tracks. Wait until it is finished, or stop it'])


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


class RealFinder(Gig):
    """With the finder of soulseek.py, a pretend Soulseek and its clock."""

    def test_from_the_search_to_the_copy(self):
        world = World()
        real = {'flac': self.better, 'fake': self.fake, 'mp3': self.somebody('x', 'x.mp3', 'libmp3lame', kbps=320)}

        class Network(PretendNetwork):
            def progress(self, t):
                state, got = super().progress(t)
                if state == 'done':
                    shutil.copyfile(real[t['file'].user], t['path'])
                return state, got
        world.answers['fake'] = [file('Fake.mp3', 'mp3', seconds=5), file('Fake.flac', 'fake', seconds=5, speed=9), file('Fake.flac', 'flac', seconds=5)]
        with mock.patch.object(soulseek.asyncio, 'to_thread', world.to_thread):
            for sound, first in (('320+', ['fake', 'flac']), ('MP3 320', ['mp3'])):
                self.api._finder = finder = FINDER(os.path.join(self.tmp, sound, 'soulseek.json'), lambda: ('me', 'x'), lambda: Network(world), world)
                self.api._kept = None
                if os.path.exists(settings.beside('gig.json')):
                    os.remove(settings.beside('gig.json'))
                world.log.clear()
                s = self.ready(sound=sound)
                self.assertEqual((s['state'], world.what('download')), ('done', first))
                self.assertEqual(os.path.splitext(self.row(self.fake)['new'])[1], '.flac' if sound == '320+' else '.mp3')
                finder.stop()


if __name__ == '__main__':
    unittest.main()
