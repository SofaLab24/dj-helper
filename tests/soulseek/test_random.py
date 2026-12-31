"""python -m unittest - the three kinds of work are started and stopped at random moments, with people who don't send, fakes and lost connections.

python -m tests.soulseek.test_random 60 4 does it for 60 seconds in 4 processes, each time with other numbers."""
import asyncio
import os
import random
import sys
import threading
import time
import unittest
from concurrent.futures import ProcessPoolExecutor

from soulseek import downloads
from soulseek.finder import WORKING
from tests.soulseek.world import ByHand, PretendNetwork, file

TYPED, BETTER = [f'Artist - New {n}' for n in range(5)], [f'Artist - Better {n}' for n in range(5)]


class Session(ByHand):
    """What was stopped stays stopped, everything else gets finished, and it never goes faster than Soulseek likes."""

    seed = 0

    def session(self):
        self.dice, world = random.Random(self.seed), self.world
        dice = self.dice
        for text in TYPED + BETTER:
            people = [f'{text} {n}' for n in range(dice.randint(1, 3))]
            self.has(*people, line=text.replace(' - ', ' ').lower(), name=text + dice.choice(('.mp3', '.flac')))
            for who in people:
                how = dice.randrange(10)
                (world.nobody_sends, world.stalls, world.refuses, world.breaks_off)[how].add(who) if how < 4 else None
                if how in (4, 5):
                    world.slow[who] = dice.randint(10, 400)
                if how == 6:
                    world.late[who] = dice.randint(1, 100)
                if how == 7:
                    world.bad[who] = 'FAKE', 128
                if how == 8:
                    world.arrives[who] = dice.randint(1, 50)
        world.lose = [dice.randint(5, 900)] if dice.random() < .4 else []
        world.check_takes = dice.choice((0, .003))
        self.finder._line._network = lambda: Slowly(world, dice)
        self.typed, self.downloads, self.better = {}, {}, None       # what has to be finished, and whether it was stopped
        for _ in range(dice.randint(5, 14)):
            until = world.time + dice.choice((0, 1, 5, 20, 60, 400)) * dice.random()
            while world.time < until and not self.finder._ended.is_set():
                time.sleep(0)
            dice.choice((self.start, self.start, self.search, self.search, self.pick, self.pick, self.pick,
                         self.no_better, self.no_new, self.no_new, self.not_this, self.not_this, self.nothing, self.at_once))()
        self.end()
        self.check()

    # what the owner does
    def start(self):
        if not self.finder.status()['better']:
            self.begin(*self.dice.sample(BETTER, self.dice.randint(1, 3)))
            self.better = False

    def search(self):
        text = self.dice.choice(TYPED)
        self.look(text, wait=False)
        self.typed[text] = False

    def versions(self):
        return {v['path']: v for s in self.finder.status()['new'] for v in s['versions']}

    def pick(self):
        if there := self.versions():
            path = self.dice.choice(list(there))
            self.finder.download([path], self.folder, small=self.dice.random() < .5)
            self.downloads[path] = False

    def no_better(self):
        self.finder.stop_better()
        self.stopped_better()

    def stopped_better(self):
        s = self.finder.status()
        self.assertFalse(s['better'])
        self.better = {t['path']: t['state'] for t in s['tracks']}
        self.assertFalse(set(self.better.values()) & set(WORKING) - {'waiting'}, self.better)
        self.assertFalse([p for p in self.in_use() if 'Better' in p])

    def no_new(self):
        self.finder.stop_new()
        self.stopped_new()

    def stopped_new(self):
        for s in self.finder.status()['new']:
            self.assertNotIn(s['state'], WORKING)
            self.typed[s['text']] = s['state']
        for path in self.versions():
            self.stopped(path)
        self.assertFalse([p for p in self.in_use() if 'New' in p])

    def not_this(self):
        if there := self.versions():
            path = self.dice.choice(list(there))
            self.finder.stop_new([path])
            self.stopped(path)

    def stopped(self, path):
        v = self.versions()[path]
        self.assertNotIn(v['state'], WORKING)
        self.downloads[path] = v['state']
        self.assertFalse([p for p in self.in_use() if p.startswith(v['name'])])

    def nothing(self):
        self.finder.stop()
        self.stopped_better()
        self.stopped_new()

    def at_once(self):
        stops = [threading.Thread(target=stop) for stop in (self.finder.stop_new, self.finder.stop_better, self.finder.stop_new)]
        for t in stops:
            t.start()
        for t in stops:
            t.join()
        self.stopped_better()
        self.stopped_new()

    def in_use(self):
        now = []
        for phase, _, who in list(self.world.log):
            if phase == 'download':
                now.append(who)
            elif phase == 'drop':
                now.remove(who)
        return now

    def check(self):
        s, world = self.finder.status(), self.world
        self.assertIn(s['state'], ('idle', 'done', 'stopped'), s['text'])
        self.assertGreaterEqual(min(self.gaps(), default=20), 20)
        self.assertGreaterEqual(min(self.gaps('login'), default=60), 60)
        lines = [p for p, _, _ in world.log if p in ('login', 'close')]
        self.assertEqual(lines, ['login', 'close'] * (len(lines) // 2), 'never two connections')
        self.assertFalse([who for who in world.left_behind if who])
        self.most_at_once()
        for t in s['tracks']:
            if self.better:                         # stopped
                self.assertEqual(t['state'], self.better[t['path']], t)
            else:
                self.assertIn(t['state'], ('found', 'only fakes', 'not found') if not t['text'].startswith('Already') else ('waiting',), t)
        for n in s['new']:
            self.assertIn(n['state'], [self.typed[n['text']]] if self.typed[n['text']] else ('done', 'again'), n)
        there = self.versions()
        for path, was in self.downloads.items():
            if path in there:
                self.assertIn(there[path]['state'], ('found', 'only fakes', 'not found') if was is False else (was,), path)
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))


class Slowly(PretendNetwork):
    """Logging in and taking something back need a moment, so that it can be stopped in the middle of that."""

    def __init__(self, world, dice):
        super().__init__(world)
        self.dice = random.Random(dice.random())

    async def open(self, *args):
        await super().open(*args)
        await self.world.sleep(self.dice.random() * 5)

    async def drop(self, t):
        await asyncio.sleep(self.dice.choice((0, 0, .002)))
        await super().drop(t)


def one(seed):
    """-> what went wrong"""
    result, session = unittest.TestResult(), Session('session')
    session.seed = seed
    session.run(result)
    return [why for _, why in result.failures + result.errors]


class AtRandom(unittest.TestCase):
    def test_some_sessions(self):
        for seed in range(25):
            with self.subTest(seed=seed):
                self.assertEqual(one(seed), [])


def work(until, seed):
    n, bad = 0, []
    while time.time() < until:
        bad += [(seed, why) for why in one(seed)]
        n, seed = n + 1, seed + 1
    return n, bad


if __name__ == '__main__':
    seconds, many = int(sys.argv[1]), int(sys.argv[2])
    with ProcessPoolExecutor(many) as pool:
        found = list(pool.map(work, [time.time() + seconds] * many, [random.randrange(10 ** 9) for _ in range(many)]))
    print(sum(n for n, _ in found), 'sessions', sum(len(b) for _, b in found), 'failed')
    for seed, why in [b for _, bad in found for b in bad][:4]:
        print('-----', seed, why[-1500:])
