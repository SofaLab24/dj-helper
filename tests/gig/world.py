"""What the tests of getting a playlist ready share: a pretend finder, and a library with a playlist that needs something."""
import os
import shutil
from unittest import mock

import numpy as np

import soulseek
from api import Api
from check import realquality as q
from gig import convert, run
from library import replace
from tests.gig.test_one_playlist import CDJ, RATE, Case, content
from tests.library import world as library
from tests.sounds import Threads
from tests.sounds import write as encode

NOISE = (np.random.default_rng(5).standard_normal((2, RATE * 5)) * .08).astype('f4')
SPECTRUM = np.fft.rfft(NOISE)
SPECTRUM[:, np.fft.rfftfreq(NOISE.shape[1], 1 / RATE) > 16000] = 0
DULL = np.fft.irfft(SPECTRUM).astype('f4')          # like something that was a 128k once
NEW = 'CDJ-3000'


def goal(sound='320+', player=CDJ, into='copy'):
    return dict(sound=sound, player=player, into=into)


class Finder:
    """Pretends to be the one in soulseek/. files: name of the track -> the files that people have for it."""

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
        for target, name, value in ((convert, 'ProcessPoolExecutor', Threads), (soulseek, 'load_login', lambda: self.login), (run, 'LOOK', 0), (run, 'ASK', 0)):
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
