"""What the tests of getting a playlist ready share: a pretend finder, and a library with a playlist that needs something. Direct has
a Run by itself, with everything around it pretended."""
import contextlib
import os
import shutil
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest import mock

import av
import numpy as np

import api
import files
import settings
import soulseek
from api import Api
from check import players
from check import realquality as q
from gig import convert, plan, run
from library import rekordbox, replace
from tests.pretend import library
from tests.sounds import Threads, analyze, content, once
from tests.sounds import write as encode

RATE, CDJ = 44100, 'CDJ-2000'
CONVERT = convert.one                               # the tests count what goes through it


@once
def write(path, bits=32, rate=RATE, seconds=5, seed=1, kind='wav'):
    """Noise over the whole range, so the quality is as good as it gets."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sound = (np.random.default_rng(seed).standard_normal((1, rate * seconds)) * 2 ** 27).astype('<i4')
    with av.open(path, 'w', format=kind) as c:
        s = c.add_stream('flac' if kind == 'flac' else f'pcm_s{bits}le', rate=rate, layout='mono')
        if kind == 'flac' and bits == 24:
            s.codec_context.format = 's32'
        form = 's16' if bits == 16 else 's32'
        frame = av.AudioFrame.from_ndarray((sound >> 16).astype('<i2') if form == 's16' else sound, form, 'mono')
        frame.sample_rate = rate
        for f in av.AudioResampler(s.codec_context.format, 'mono', rate, 4096).resample(frame):
            c.mux(s.encode(f))
        c.mux(s.encode(None))
    return path


class Case(unittest.TestCase):
    """Song.wav has 32 bits and is in three playlists, two of them in a folder. Good.wav is fine."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.music, self.home, self.library = (os.path.join(self.tmp, n) for n in ('Music', 'DJ Helper', 'master.db'))
        self.running, self.converted, self.finder = {'explorer.exe'}, [], mock.Mock()
        self.finder.status.return_value = dict(state='done', text='', better=False, done=0, total=0, new=[], tracks=[])
        for target, name, value in ((settings, 'new_files', lambda: self.home), (settings, 'old_files', lambda: self.home), (api, 'apart', self.apart), (convert, 'one', self.counted), (convert, 'ProcessPoolExecutor', Threads), (q, 'analyze', analyze), (q, 'scan', lambda paths, stop=None: map(q.analyze, paths)),
                                    (settings, 'SETTINGS', os.path.join(self.tmp, 'app', 'settings.json')), (rekordbox, 'find', lambda: self.library),
                                    (rekordbox, 'KEY', library.QUICK), (replace, 'KEY', library.QUICK),
                                    (replace, '_programs', lambda: self.running), (replace, '_covered', {}),
                                    (soulseek, 'Finder', mock.Mock(return_value=self.finder)), (soulseek, 'load_login', lambda: ('me', 'x')),
                                    (api, 'threading', mock.Mock(wraps=threading, Thread=lambda target, daemon: mock.Mock(start=target)))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.song, self.good = write(os.path.join(self.music, 'Song.wav')), write(os.path.join(self.music, 'Good.wav'), 16)
        self.aiff, self.song_mp3, self.gone = (os.path.join(self.music, n) for n in ('Song.aiff', 'Song.mp3', 'gone.mp3'))
        db = library.make(self.library)
        for i, name, parent, kind in (('9', 'Gigs', 'root', 1), ('1', 'Friday', '9', 0), ('2', 'Saturday', '9', 0), ('3', 'Sunday', 'root', 0)):
            library.add(db, 'djmdPlaylist', ID=i, Name=name, ParentID=parent, Attribute=kind, Seq=int(i) % 9)
        library.track(db, '10', self.good, '1', '3')
        library.track(db, '11', self.song, '1', '2', '3', Title='Song')
        library.track(db, '12', self.gone, '1')
        db.commit()
        db.close()
        self.api = Api()
        self.api.library()

    def apart(self, work, *args):
        return work(*args)

    def counted(self, *job):
        self.converted.append(job)
        return CONVERT(*job)

    def change(self, *sql):
        """As if rekordbox did it."""
        db = library.connect(self.library)
        for s in sql:
            db.execute(s)
        db.commit()
        db.close()

    def ask(self, sql):
        db = library.connect(self.library)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def order(self, playlist):
        return [os.path.basename(p) for p, in self.ask(
            f"SELECT FolderPath FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID = ContentID WHERE PlaylistID = '{playlist}' ORDER BY s.TrackNo")]

    def orders(self):
        return [self.order(p) for p in '123']

    def convert(self, playlist, player=CDJ, sound='320+'):
        """Gets it ready. -> the tracks that are different now"""
        seen = len(self.api._list.news)
        self.assertEqual(self.api.get_ready(playlist, dict(sound=sound, player=player, into='here')), '')
        return [r for change in self.api.changed(seen) for r in change['rows'] if not r.get('away')]

    def shrink(self, playlist):
        """A gig from before MP3 320 was always a copy: it put the MP3s into this playlist and no other. Good.wav becomes one too."""
        swap = self.api._swap

        def old(path, fresh, how, doubt='', **more):
            with self.only(playlist) if how == 'Converted' else contextlib.nullcontext():
                return swap(path, fresh, how, doubt, **more)
        with mock.patch.object(self.api, '_swap', old), mock.patch.object(plan, 'goal', lambda *_: goal(plan.SMALL, into='here')):
            return self.convert(playlist, sound=plan.SMALL)

    @contextlib.contextmanager
    def only(self, playlist):
        """What changes now only changes this playlist, like in an older version. The places in the others are hidden so long."""
        where = f"WHERE PlaylistID != '{playlist}' AND rb_local_deleted ="
        self.change(f'UPDATE djmdSongPlaylist SET rb_local_deleted = 1 {where} 0')
        try:
            yield
        finally:
            self.change(f'UPDATE djmdSongPlaylist SET rb_local_deleted = 0 {where} 1')

    def undo(self, *playlists, new=None):
        return self.api.undo(new or self.aiff, list(playlists) or None)

    def shown(self, api=None):
        api = api or self.api
        return {r['path']: r['lists'] for r in api._list.results}, {p['id']: list(p['tracks']) for p in api._list.playlists}

    def right(self):
        """The list is what another check shows."""
        fresh = Api()
        fresh.library()
        self.assertEqual(self.shown(), self.shown(fresh))
        for path in {t for p in self.api._list.playlists for t in p['tracks']}:
            self.assertEqual({k: self.api._list.rows[path][k] for k in ('path', 'claims', 'size', 'name', 'level')},
                             {k: fresh._list.rows[path][k] for k in ('path', 'claims', 'size', 'name', 'level')})

NOISE = (np.random.default_rng(5).standard_normal((2, RATE * 5)) * .08).astype('f4')
SPECTRUM = np.fft.rfft(NOISE)
SPECTRUM[:, np.fft.rfftfreq(NOISE.shape[1], 1 / RATE) > 16000] = 0
DULL = np.fft.irfft(SPECTRUM).astype('f4')          # like something that was a 128k once
NEW = 'CDJ-3000'


def goal(sound='320+', player=CDJ, into='copy'):
    return dict(sound=sound, player=player, into=into)


class Finder:
    """Pretends to be the one in soulseek/, from before it converted anything. files: name of the track -> the files that people have for it."""

    def __init__(self, home):
        self.home, self.files, self.asked, self.tracks, self.state, self.text = home, {}, [], [], 'idle', ''
        self.small, self.meanwhile, self.stops, self.looks = None, lambda: None, 0, 0
        self.dropped = []                           # the tracks that were stopped alone

    def start(self, wanted, limit, folder, share, refuse, small):
        self.small, self.state = small, 'working'
        self.asked += [os.path.basename(w['path']) for w in wanted]
        self.refuse, self.picky = refuse, {w['path'] for w in wanted if w.get('lossless')}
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

    def stop_better(self, path=None):
        if path:
            self.dropped.append(os.path.basename(path))
            self.tracks = [t for t in self.tracks if t['path'] != path]
        else:
            self.state, self.stops = 'done', self.stops + 1

    def look(self, *_):
        """New tracks."""

    knows = download = follow = look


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


def track(claims, seconds, verdict=q.OK, level=320, rate=RATE, bits=0, channels=2, size=0, problems=(), path='x', reason=''):
    return {**q.result(path, verdict, reason), 'claims': claims, 'seconds': seconds, 'level': level, 'rate': rate, 'bits': bits, 'channels': channels,
            'size': size, 'problems': list(problems)}


class Copy:
    """Pretends to be the one that copies.py makes. meanwhile() happens while it works."""

    def __init__(self):
        self.ready, self.why, self.stays, self.state, self.text, self.folder, self.stopped = set(), {}, [], 'done', '', 'Friday', False
        self.meanwhile = lambda: None

    def stop(self):
        self.stopped = True

    def work(self):
        if self.stopped:
            self.state = 'stopped'
        else:
            self.meanwhile()


class Pretend:
    """In place of the Api, and also of its finder, its copies and its results. It writes down what it was asked for."""

    def __init__(self, folder):
        self.folder, self.done = folder, []         # done: everything that happened, in this order
        self.results, self.cues, self.converted, self.same, self.saved = {}, {}, {}, True, 0
        self.found, self.search = {}, dict(state='working', text='', better=True, done=0)      # found: path -> its row
        self.copy, self.plans, self.before_copy, self.before_swap = Copy(), [], lambda: None, lambda: None
        self.entering = lambda: None
        self._list, self._checked = SimpleNamespace(state='done'), SimpleNamespace(result=lambda p: self.results[p], save=self._save)
        self.opened()

    def opened(self):
        """The app was closed and opened: it only knows what is in the file."""
        self.memory = run.Memory(os.path.join(self.folder, 'gig.json'))

    def _save(self):
        self.saved += 1

    @property
    @contextlib.contextmanager
    def _replacing(self):
        self.entering()
        yield

    def _memory(self):
        return self.memory

    def _found_before(self, path):
        return self.results.get(self.memory.get(path, 'found'))

    def _yours(self):
        return lambda r, goal, no=(): None

    def _logged_in(self):
        return True

    def _soulseek(self):
        return self

    def _find_better(self, tracks, useless, small):
        self.done.append(('search', *(os.path.basename(t['path']) for t in tracks)))
        self.found.update({t['path']: dict(state='looking', text='', new='') for t in tracks if t['path'] not in self.found})
        self.wanted = [t['path'] for t in tracks]

    def status(self):
        return dict(self.search, total=len(self.wanted), tracks=[dict(self.found[p], path=p) for p in self.wanted])

    def stop_better(self, path=None):
        self.done.append(('stop the search', *([os.path.basename(path)] if path else [])))

    def over(self, state='done', text='', done=None):
        """The search has ended. done: with how many tracks, all of them when nobody says it"""
        self.search = dict(state=state, text=text, better=False, done=len(self.found) if done is None else done)

    def _same(self, old, new):
        self.done.append(('compare', os.path.basename(new)))
        return self.same

    def _cues(self, path):
        if not replace.is_closed():
            raise replace.Stop('rekordbox is open')
        return self.cues.get(path, '')

    def _converted_before(self, path, player, ending):
        return self.converted.get(path)

    def _swap(self, old, fresh, how, doubt='', group=''):
        self.before_swap()
        self.done.append((how, os.path.basename(old), os.path.basename(fresh['path'])))
        return fresh['path']

    def _ended(self, run, state, text):
        """Written down for Activity."""

    def _write_down(self, *entries):
        """The same, for what is finished before the end."""

    def _copies(self):
        return self

    def called(self, _, name, kind):
        return f'{name} ({kind})'

    def start(self, playlist, name, kind, tracks, into, of=None, same=None):
        self.before_copy()
        self.plans.append({os.path.basename(r['path']): into(r) for r in tracks})
        self.of = of
        return self.copy

    def asks(self, folder, some, left=None):
        """Written down for the next time."""
        self.left = left


class Waiting:
    """In place of the event that wakes a Run. Nobody really waits, and each time the next one of steps happens."""

    def __init__(self, *steps):
        self.steps, self.waits = list(steps), []

    def set(self):
        """Something changed."""

    def wait(self, seconds):
        self.waits.append(seconds)
        if not self.steps:
            raise AssertionError('it still waits, and nothing more happens')
        self.steps.pop(0)()


class Direct(unittest.TestCase):
    """A Run without the app, without sound and without a library. rekordbox is closed as long as self.closed is True."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, self.closed = tmp.name, True
        for target, name, value in ((replace, 'is_closed', lambda: self.closed), (settings, 'new_files', lambda: os.path.join(self.tmp, 'new'))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Pretend(self.tmp)

    def track(self, name, claims='MP3 320', seconds=100, **more):
        path = os.path.join(self.tmp, name)
        files.write(path, name)
        self.api.results[path] = r = track(claims, seconds, path=path, reason='Hard to tell', **more)
        return r

    def fake(self, name='Old.mp3'):
        return self.track(name, verdict=q.FAKE, level=128)

    def wav(self, name='High.wav', seconds=100):
        """24 bits and 96 kHz, which has to become an AIFF for a CDJ-2000."""
        return self.track(name, 'WAV lossless', seconds, rate=96000, bits=24, problems=players.problems('WAV', 'wav', 96000, 24))

    def flac(self, name='Better.flac'):
        return self.track(name, 'FLAC lossless', bits=16, problems=players.problems('FLAC', 'flac', RATE, 16))

    def found(self, old, new):
        self.api.found[old['path']] = dict(state='found', text='', new=new['path'])

    def begin(self, *tracks, steps=(), **more):
        """A gig. steps: what happens each time that it waits"""
        r = run.Run(self.api, dict(id='1', name='Friday'), tracks, goal(**more))
        r._wake = Waiting(*steps)
        return r

    def upgrade(self, *tracks, **more):
        return self.begin(*tracks, **{'sound': 'upgrade', 'into': 'here', **more})

    def rows(self, r, *what):
        """-> name: what the window knows about it"""
        return {os.path.basename(t['path']): tuple(t[w] for w in what) if len(what) > 1 else t[what[0]] for t in r.status()['tracks']}
