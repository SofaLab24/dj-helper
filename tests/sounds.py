"""What the tests share that need sound: files with noise in them, a folder for the copies, and threads in place of processes."""
import contextlib
import copy
import functools
import hashlib
import itertools
import json
import os
import tempfile
import unittest
import zlib
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import av
import numpy as np

from check import players
from check import realquality as q
from gig import convert, copies
from tests.pretend import library

SR = 44100
NOISE = (np.random.default_rng(1).standard_normal((2, SR * 2)) * .08).astype('f4')


def mark(path):
    """Short, for when a test compares whole files: unittest takes minutes to show how two of them differ."""
    return zlib.crc32(content(path))


def content(path):
    with open(path, 'rb') as f:
        return f.read()


def once(make):
    """For a function that makes a sound at a path and always makes the same one. The second time it's only copied."""
    made = {}

    @functools.wraps(make)
    def put(path, *args, **more):
        key = os.path.splitext(path)[1], *((a.shape, hashlib.sha1(a.tobytes()).digest()) if isinstance(a, np.ndarray) else repr(a) for a in (*args, *sorted(more.items())))
        if key not in made:
            make(path, *args, **more)
            made[key] = content(path)
            return path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(made[key])
        return path
    return put


@once
def write(path, codec, audio, kbps=0, sr=SR, flac='s16', how=None, layout='stereo', **tags):
    with av.open(path, 'w', options=how or {}) as out:
        out.metadata.update(tags)
        s = out.add_stream(codec, rate=sr, layout=layout, options={'strict': 'experimental'} if codec == 'vorbis' else {})
        if kbps:
            s.codec_context.bit_rate = kbps * 1000
        if codec == 'flac':
            s.codec_context.format = flac
        rs = av.AudioResampler(s.codec_context.format, layout, sr, frame_size=s.codec_context.frame_size or 1152)
        f = av.AudioFrame.from_ndarray(audio, format='fltp', layout='stereo')
        f.sample_rate = sr
        for g in rs.resample(f) + rs.resample(None):
            out.mux(s.encode(g))
        out.mux(s.encode(None))


def with_mono_bits(path, audio):
    """A stereo MP3 with a few mono frames in the middle, as long as before. -> the same without them, next to it"""
    good = path + '.whole.mp3'
    for name, layout in ((good, 'stereo'), (path, 'mono')):
        write(name, 'libmp3lame', audio, 320, layout=layout)
    stereo, mono = content(good), content(path)     # at 320 the frames of both start at the same places
    start = stereo.index(b'\xff\xfb', len(stereo) // 2)
    end = stereo.index(b'\xff\xfb', start + 6000)
    with open(path, 'wb') as f:
        f.write(stereo[:start] + mono[start:end] + stereo[end:])
    return good


def read(path):
    with av.open(path) as c:
        return np.ascontiguousarray(q._read(c, c.streams.audio[0], 999))


def analyze(path, _real=q.analyze, _known={}):
    """In place of the real one: the same file under the same name is only listened to once."""
    if not os.path.isfile(path):
        return _real(path)
    key = os.path.basename(path), hashlib.sha1(content(path)).digest()
    if key not in _known:
        _known[key] = _real(path)
    return {**copy.deepcopy(_known[key]), 'path': path}


class Threads(ThreadPoolExecutor):
    """In place of processes, which take a second to start."""

    def __init__(self, workers, initializer, initargs):
        convert._stop, convert._off, convert._place = initargs
        super().__init__(workers)


def facts(path):
    """-> codec, rate, channels, seconds"""
    with av.open(path) as c:
        s = c.streams.audio[0]
        return s.codec_context.name, s.codec_context.sample_rate, s.codec_context.channels, sum(f.samples for f in c.decode(s)) / s.codec_context.sample_rate


def into(r, kind, player=''):
    """-> the ending of the converted file, or '' when it goes along as it is"""
    lossless, odd = r['claims'].endswith(' lossless'), r['claims'].split(' ')[0] in ('OGG', 'OPUS', 'WMA')
    if r['verdict'] in (q.MISSING, q.ERROR) or not (lossless or odd if kind == copies.SMALL else players.refused(r, player, False)):
        return ''
    return '.mp3' if kind == copies.SMALL else '.aiff'


@contextlib.contextmanager
def busy(path, times=10 ** 6, after=0):
    """A virus scanner holds on to this file when it's read: that often, and not yet at the first ones. Nobody waits for it here."""
    real, reads = open, itertools.count()

    def opened(file, mode='r', *more, **how):
        if mode == 'r' and file == path and after <= next(reads) < after + times:
            raise PermissionError(13, 'Permission denied')
        return real(file, mode, *more, **how)
    with mock.patch('builtins.open', opened), mock.patch('time.sleep'):
        yield


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.music, self.home, self.memory = (os.path.join(self.tmp, *n) for n in (('Music',), ('Downloads', 'DJ Helper'), ('app', 'copies.json')))
        os.makedirs(self.music)
        self.copies = copies.Copies(self.memory, self.home)
        self.patch(convert, 'ProcessPoolExecutor', Threads)
        self.patch(q, 'analyze', analyze)

    def patch(self, *what, **how):
        patch = mock.patch.object(*what, **how)
        self.addCleanup(patch.stop)
        return patch.start()

    def path(self, name):
        path = os.path.join(self.music, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def wav(self, name='a.wav', **more):
        return library.sound(self.path(name), **more)

    def encoded(self, name, codec, **more):
        write(self.path(name), codec, NOISE, **more)
        return self.path(name)

    def tracks(self, *paths):
        known = {p: q.analyze(p) if os.path.exists(p) else q.result(p, q.MISSING) for p in paths}
        return [known[p] for p in paths]

    def start(self, *paths, kind=copies.SMALL, name='Friday', player='', playlist='1'):
        return self.copies.start(playlist, name, kind, self.tracks(*paths), lambda r: into(r, kind, player))

    def make(self, *paths, **more):
        run = self.start(*paths, **more)
        run.work()
        return run

    def folder(self, *names, of='Friday (MP3 320)'):
        return os.path.join(self.home, of, *names)

    def there(self, of='Friday (MP3 320)'):
        return sorted(os.listdir(self.folder(of=of))) if os.path.isdir(self.folder(of=of)) else None

    def lines(self, of='Friday (MP3 320)'):
        return content(self.folder(of + '.m3u8', of=of)).decode('utf-8').split('\r\n')

    def listed(self, of='Friday (MP3 320)'):
        return [os.path.relpath(line, self.tmp) for line in self.lines(of) if line and line[0] != '#']

    def remembered(self):
        return json.loads(content(self.memory))['copies']

    def states(self):
        return [(r['tracks'], r['state']) for r in self.copies.rows()]

    def remember(self, **changes):
        """Somebody edits the memory of the only copy."""
        text = json.dumps(dict(copies=[{**self.remembered()[0], **changes}]))
        with open(self.memory, 'w', encoding='utf-8') as f:
            f.write(text)
