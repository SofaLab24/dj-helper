"""A pretend Soulseek with a made-up clock, for the tests of the search: no network, no waiting."""
import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

from check import realquality as q
from gig import convert
from soulseek import Finder
from soulseek.choosing import File


def file(name, user='anna', size=100, kbps=320, seconds=60, free=True, queue=0, speed=1):
    return File(user, name, size, kbps, seconds, free, queue, speed)


class World:
    """The pretend Soulseek, its clock and everything that happened in it."""

    def __init__(self):
        self.time, self.log, self.answers, self.bad, self.lose, self.kick = 1e9, [], {}, {}, [], []
        self.nobody_sends, self.stalls, self.refused = set(), set(), None
        self.freeze, self.freeze_after, self.frozen = '', 1, threading.Event()
        self.waiting, self.checking = {}, 0
        self.slow, self.breaks_off, self.left_behind = {}, set(), []         # slow: seconds that a download takes
        self.late, self.refuses = {}, set()         # late: seconds until somebody starts to send
        self.arrives = {}           # seconds after a search until the answer of somebody is here
        self.listening = []         # the searches that still get answers
        self.moment = 0             # when the clock reaches this it's in the log, so that during() can stop there
        self.claims = {}            # what is really in the file of somebody, when its name says something else
        self.convert_fails = {}     # who has a file that can't be converted, and what goes wrong
        self.check_takes, self.checks, self.most_checks = 0, 0, 0

    # the clock. It only moves on when nobody has anything else to do
    def now(self):
        return self.time

    async def sleep(self, seconds):
        me = object()
        self.waiting[me] = until = self.time + seconds
        try:
            while self.time < until:
                for _ in range(5):
                    await asyncio.sleep(0)
                if self.frozen.is_set() or self.checking:       # frozen: until somebody presses stop
                    await asyncio.sleep(.001)
                elif until == min(self.waiting.values()):
                    self.time = max(self.time, until)
                    if self.moment and self.time >= self.moment:
                        self.moment = 0
                        self.at('moment')
        finally:
            del self.waiting[me]

    async def to_thread(self, work, real=asyncio.to_thread):
        self.checking += 1
        try:
            return await real(work)
        finally:
            self.checking -= 1

    def at(self, phase, detail=''):
        self.log.append((phase, self.time, detail))
        if phase == self.freeze and len(self.what(phase)) >= self.freeze_after:
            self.frozen.set()

    def when(self, phase):
        return [t for p, t, _ in self.log if p == phase]

    def what(self, phase):
        return [d for p, _, d in self.log if p == phase]

    # in the place of realquality.scan
    def scan(self, paths):
        self.at('check', os.listdir(os.path.dirname(paths[0])))
        self.checks += 1
        self.most_checks = max(self.most_checks, self.checks)
        time.sleep(self.check_takes)
        self.checks -= 1
        with open(paths[0]) as f:
            name = f.read()
        verdict, level, *stops = self.bad.get(name, (q.OK, 320))
        ending = os.path.splitext(paths[0])[1]
        claims = self.claims.get(name, 'MP3 320' if ending == '.mp3' else f'{ending[1:].upper()} lossless')
        yield {**q.result(paths[0], verdict), 'level': level, 'claims': claims, 'stops': sum(stops)}

    # in the place of gig.convert.alone. When it's stopped it leaves its unfinished file behind, like after a crash
    def convert(self, source, target, small, stop):
        with open(source) as f:
            name = f.read()
        self.at('convert', (name, '.mp3' if small else '.aiff'))
        while self.frozen.is_set() and not stop.is_set():
            time.sleep(.001)
        if stop.is_set():
            time.sleep(.1)                          # it takes a moment until it notices
            self.at('gave up', name)
        with open(target + '.part', 'w') as f:
            f.write(name)
        if stop.is_set() or name in self.convert_fails:
            return self.convert_fails.get(name, 'stopped')
        os.rename(target + '.part', target)
        return ''


class PretendNetwork:
    def __init__(self, world):
        self.world, self.gone, self.busy = world, '', []

    async def open(self, name, password, share, folder):
        self.world.at('login')
        if self.world.refused:
            raise self.world.refused
        self.since = self.world.time

    async def close(self):
        self.world.at('close')
        self.world.left_behind.append(list(self.busy))

    def trouble(self):
        for times, what in ((self.world.lose, 'lost'), (self.world.kick, 'kicked')):
            if times and self.world.time >= self.since + times[0]:
                times.pop(0)
                self.gone = what
        return self.gone

    async def search(self, text):
        self.world.at('search', text)
        request = dict(text=text, sent=self.world.time, read=set())
        self.world.listening.append(request)
        return request

    def answers(self, request):
        """What came since the last time."""
        new = [f for f in self.world.answers.get(request['text'], [])
               if f not in request['read'] and self.world.time >= request['sent'] + self.world.arrives.get(f.user, 0)]
        request['read'].update(new)
        return new

    def forget(self, request):
        self.world.listening.remove(request)

    async def download(self, file, path):
        self.world.at('download', file.user)
        self.busy.append(path)
        return dict(file=file, path=path, begun=self.world.time)

    def progress(self, t):
        name = t['file'].user
        age = self.world.time - t['begun'] - self.world.late.get(name, 0)
        if name in self.world.refuses:
            return 'failed', 0
        if name in self.world.nobody_sends or age < 0:
            return 'running', 0
        with open(t['path'], 'w') as f:
            f.write(name)
        if name in self.world.stalls:
            return 'running', 50
        if name in self.world.breaks_off:
            return 'running' if age < 2 else 'failed', 50
        takes = self.world.slow.get(name, 3)
        return ('done', 100) if age > takes else ('running', int(age / takes * 99))

    async def drop(self, t):
        self.world.at('drop', t['file'].user)
        self.busy.remove(t['path'])


class Finding(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder, self.state = os.path.join(tmp.name, 'new'), os.path.join(tmp.name, 'app', 'soulseek.json')
        self.world = World()
        for target, name in ((q, 'scan'), (asyncio, 'to_thread')):
            patch = mock.patch.object(target, name, getattr(self.world, name))
            patch.start()
            self.addCleanup(patch.stop)
        self.finder = self.opened()

    def opened(self, login=('me', 'secret pass')):
        """As after opening the app again."""
        return Finder(self.state, lambda: login, lambda: PretendNetwork(self.world), self.world, into=convert.into, convert=self.world.convert)

    def begin(self, *lines, finder=None, **more):
        wanted = [dict(path=f'C:/{line}.mp3', search=line, seconds=60, lossless=more.pop('lossless', False)) for line in lines]
        (finder or self.finder).start(wanted, more.pop('limit', 320), self.folder, **more)

    def run_all(self, *lines, finder=None, **more):
        finder = finder or self.finder
        self.begin(*lines, finder=finder, **more)
        self.assertTrue(finder._ended.wait(20))
        return finder.status()

    def has(self, *users, line='artist song', name='Artist - Song.mp3', size=None):
        self.world.answers[line] = [file(name, user, size=size or 100 + i, speed=100 - i)
                                    for i, user in enumerate(users)]

    def gaps(self, what='search'):
        times = self.world.when(what)
        return [round(b - a, 3) for a, b in zip(times, times[1:])]

    def pauses(self):
        """Seconds from each end of a connection to the next login."""
        return [round(b - a, 3) for a, b in zip(self.world.when('close'), self.world.when('login')[1:])]

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.folder) for d, _, fs in os.walk(self.folder) for f in fs)

    def saved(self):
        with open(self.state, encoding='utf-8') as f:
            return json.load(f)

    def most_at_once(self):
        now, most = [], []
        for phase, _, user in self.world.log:
            if phase == 'download':
                self.assertNotIn(user, now, 'two from the same person')
                now.append(user)
                most = max(most, list(now), key=len)
            elif phase == 'drop':
                now.remove(user)
        return len(most)


class ByHand(Finding):
    """The finder with searches by hand."""

    def look(self, text, finder=None, wait=True):
        finder = finder or self.finder
        finder.look(text, self.folder)
        return self.end(finder) if wait else None

    def later(self, found):
        """What look() shows for 'Artist - Song' when nothing was sent for it. found: what it showed the first time"""
        return [{**s, 'when': self.saved()['searches']['artist song']['when']} for s in found]

    def end(self, finder=None):
        self.assertTrue((finder or self.finder)._ended.wait(20))
        return (finder or self.finder).status()['new']

    def take(self, *names, finder=None, wait=True, small=True, **more):
        """Downloads the versions with these names, as MP3 320 or as AIFF."""
        finder = finder or self.finder
        rows = [v for s in finder.status()['new'] for v in s['versions']]
        finder.download([v['path'] for v in rows if v['name'] in names], self.folder, small=small, **more)
        return self.end(finder) if wait else None

    def after(self, seconds, begin, act):
        """begin(), then act() while the clock stands still that many seconds later."""
        self.world.moment = self.world.time + seconds
        self.during('moment', begin, act, count=len(self.world.what('moment')) + 1)

    def during(self, phase, begin, act, count=1):
        """begin(), then act() while the clock stands still at this moment. It goes on after that."""
        self.world.freeze, self.world.freeze_after = phase, count
        begin()
        self.assertTrue(self.world.frozen.wait(10))
        act()
        self.world.freeze = ''
        self.world.frozen.clear()
