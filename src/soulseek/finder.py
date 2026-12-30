"""Searches, downloads and checks. It goes slowly on purpose: the numbers up here and the waiting in Finder are what keeps Soulseek
from banning the owner. Never make them shorter.

The only files it ever deletes are its own unfinished downloads."""
import asyncio
import contextlib
import ctypes
import os
import re
import shutil
import threading
import time
import uuid
from ctypes import wintypes
from functools import partial

import files
import realquality as q

from . import choosing
from .login import load_login
from .memory import DAY, Answers, Memory
from .network import BadLogin, Lost, Network, Problem

SEARCH_GAP, LOGIN_GAP = 20, 60      # seconds
LISTEN = 12                 # how long answers to a search are collected
NEXT, WAITING = 10, 10      # seconds until the next person is asked too, and how many may be asked at once
GIVE_UP, NOBODY = 60, 160   # seconds without a start: after the last one was asked, and for the whole track
STILL = 30                  # for a download that stands still
PATIENT = 5                 # people who are asked for a lossless file, before one with an MP3 is next
PAUSE = 35 * 60             # a ban takes 30 minutes
SOON = 10 * 60              # a connection that is lost within this time was lost right away
TRIES, ON_LOSSLESS = 5, 3   # downloads per track that really started, and how many may be lossless while there are MP3s
DOWNLOADS, CHECKS = 5, 2    # tracks at once. More checks would get in the way of DJ software
LINGER = 5 * 60             # stays connected after a search by hand, or the download would wait for the next login
ROWS = 30                   # versions on the screen
MOST = 2000                 # files of one search by hand
WORKING = 'waiting', 'looking', 'downloading', 'checking'       # states of something that isn't finished
UNFINISHED = 'DJ Helper unfinished'
OURS = re.compile(r'djhelper-[0-9a-f]{32}\.\w+')        # what a download is called in there

_kernel = ctypes.WinDLL('kernel32')
_kernel.SetThreadExecutionState.argtypes = [wintypes.DWORD]


class Clock:
    """The only place that knows the time, so that the tests don't have to wait."""
    now = staticmethod(time.time)
    sleep = staticmethod(asyncio.sleep)


def _no_use(refuse, r):
    """For a track that already sounds like a 320."""
    return q.bars(r) != '3' or refuse and refuse(r)


class Finder:
    """Three kinds of work share one connection: better versions of tracks, searches by hand, and downloads of what those
    found. All of it can be added while it runs."""

    def __init__(self, state_file, login=load_login, network=Network, clock=Clock):
        self._file, self._login, self._network, self._clock = state_file, login, network, clock
        self._tracks, self._searched, self._finished, self._hunting = {}, set(), set(), False   # the better versions
        self._typed, self._good_enough = {}, (320, choosing.TYPES)       # the searches by hand, the newest is the last one
        self._answers, self._checked = {}, {}       # kept while the app is open, so that you can stop and go on
        self._asking = ''                           # the text that is sent, until its answers are here
        self._rules, self._tries = {}, {}           # for each download: the limit and refuse, and what was tried
        self._files = {}                            # for a version that was picked: the files to try
        self._memory = self._kept = self._net = None
        self._lock = threading.Lock()               # held while work is added, and while it looks if there is any left
        self._running, self._thread, self._loop = False, None, None
        self._task, self._stopping, self._ended = None, False, threading.Event()
        self._ended.set()
        self._show('idle')

    def start(self, wanted, limit, folder, types=choosing.TYPES, share='', refuse=None, mp3_first=False):
        """Looks for better versions. wanted: dicts with path, search and seconds, and lossless when nothing else helps.
        folder: where good files go. share: a folder, or ''. refuse(result of the check): true when the file is no use, like one that a player can't play.
        mp3_first: for a playlist that has to be small"""
        with self._adding(folder, share):
            if self._looking_for_better():
                return
            self._tracks = {w['path']: dict(path=w['path'], search=w['search'], state='waiting', text='', new='') for w in wanted}
            self._seconds = {w['path']: w.get('seconds') or 0 for w in wanted}
            self._limit, self._types, self._mp3_first = limit, types, mp3_first
            self._searched, self._finished, self._hunting = set(), set(), True      # paths
            self._lossless = {w['path'] for w in wanted if w.get('lossless')}
            for path in self._tracks:
                self._begin(path, limit, partial(_no_use, refuse) if path in self._lossless else refuse)

    def look(self, text, folder, share=''):
        """A search by hand. Again for the same text only shows what it found."""
        key = choosing.spaced(text).lower()
        with self._adding(folder, share):
            s = self._typed.get(key)
            if s and s['state'] in WORKING:
                return
            if not s or s['state'] != 'done' or abs(self._clock.now() - s['when']) >= DAY:
                s = dict(typed=text, key=key, state='waiting', text='', when=0, found=[])
            self._typed.pop(key, None)
            self._typed[key] = s

    def knows(self, text):
        """Whether it can show this without a search."""
        s = self._typed.get(choosing.spaced(text).lower())
        return bool(s) and s['state'] == 'done'

    def good_enough(self, limit, types):
        """Which of the found versions are shown."""
        self._good_enough = limit, types

    def download(self, wanted, folder, share='', refuse=None):
        """wanted: paths of versions from status()"""
        with self._adding(folder, share):
            for row, files in self._versions():
                if row['path'] in wanted and row['state'] not in WORKING and not os.path.isfile(row['new']):
                    self._begin(row['path'], self._good_enough[0], refuse)
                    self._files[row['path']] = good = self._best_first(row, files)
                    row.update(state='waiting' if good else 'not found', text='' if good else 'only worse files', new='')

    def _begin(self, path, limit, refuse):
        self._rules[path] = limit, refuse
        self._tries[path] = dict(count=0, lossless=0, waited=0, failed=set(), taken_back=set())

    @contextlib.contextmanager
    def _adding(self, folder, share):
        """Starts to work after something was added, or tells the one that works already."""
        if self._stopping:
            self._ended.wait(15)
        with self._lock:
            if self._running:
                yield
                if self._shown[0] == 'done':
                    self._show('working')
                if self._loop:
                    self._loop.call_soon_threadsafe(self._added.set)
                return
            if self._thread:                        # it is still closing the last connection
                self._thread.join()
            yield
            self._share, self._folder = share, os.path.abspath(folder)
            self._unfinished = os.path.join(self._folder, UNFINISHED)
            self._losses, self._online_since = 0, 0
            self._places = DOWNLOADS                # free ones, one for each track
            self._busy, self._needed = set(), {}    # who was asked for something, and how many bytes are still to come
            self._task, self._loop, self._stopping, self._running = None, None, False, True
            self._ended.clear()
            self._show('working')
            self._thread = threading.Thread(target=lambda: asyncio.run(self._main()), daemon=True)
            self._thread.start()

    def stop(self):
        """Comes back when it has stopped and cleaned up."""
        if not self._stopping:
            self._stopping = True
            if self._task:
                with contextlib.suppress(RuntimeError):     # it just ended by itself
                    self._task.get_loop().call_soon_threadsafe(self._task.cancel)
        self._ended.wait(15)

    def status(self):
        """state: idle, connecting, working, pausing, done, stopped, problem, or login for a problem with the login.
        done: how many tracks are finished, one way or the other. better: whether it looks for better versions right now.
        new: the searches by hand, the newest one first"""
        state, text, until = self._shown
        tracks = [dict(t) for t in self._tracks.values()]
        return dict(state=state, text=text, until=until, total=len(tracks), searched=len(self._searched), done=len(self._finished),
                    found=sum(t['state'] == 'found' for t in tracks),
                    downloading=sum(t['state'] == 'downloading' for t in tracks), tracks=tracks,
                    better=self._looking_for_better(), new=[self._result_of(s) for s in reversed(list(self._typed.values()))])

    def _result_of(self, s):
        """A search by hand for the screen. wait: seconds until it's sent. worse: how many versions are left out because
        nobody has a file that is good enough, and kinds: what there is of them. note: when it can search again"""
        rows, rest, worse, wait = [], [], 0, 0
        for row, files in s['found']:
            good = self._best_first(row, files)
            if good or row['state']:
                rows.append(dict(row, kind=choosing.kind((good or files)[0]), kbps=(good or files)[0].kbps, people=len({f.user for f in good or files})))
            else:
                worse += 1
                rest += files
        rows = [r for i, r in enumerate(sorted(rows, key=lambda r: -r['people'])) if i < ROWS or r['state']]
        if s['state'] == 'waiting' and self._memory:
            line = [t['key'] for t in self._waiting()]
            wait = max(self._left(self._memory['search'], SEARCH_GAP), 0 if self._net else self._left(self._memory['login'], LOGIN_GAP))
            wait = round(wait + SEARCH_GAP * (line.index(s['key']) if s['key'] in line else 0))
        mp3 = [f for f in rest if choosing.parts(f.path)[1] == '.mp3']      # of those only the best one is worth a word
        kinds = sorted({choosing.kind(f) for f in rest if f not in mp3}) + [choosing.kind(f) for f in sorted(mp3, key=lambda f: -f.kbps)[:1]]
        return dict(text=s['typed'], state=s['state'], note=s['text'] if s['state'] == 'again' else '', wait=wait, versions=rows, worse=worse, kinds=kinds)

    def _best_first(self, row, files):
        """Without those that aren't good enough."""
        limit, types = self._good_enough
        return sorted((f for f in files if choosing.promises(f, limit, types)),
                      key=lambda f: (not choosing.is_lossless(f), 0 if choosing.is_lossless(f) else -f.kbps, choosing.order(f, row['seconds'])))

    def _versions(self):
        return [v for s in list(self._typed.values()) for v in s['found']]

    def _looking_for_better(self):
        return self._hunting and len(self._finished) < len(self._tracks)

    def _show(self, state, text='', until=0):
        self._shown = state, text, until

    async def _main(self):
        self._added, self._loop = asyncio.Event(), asyncio.get_running_loop()
        self._task = asyncio.current_task()
        _kernel.SetThreadExecutionState(0x80000001)     # the PC stays awake until this thread ends
        end = 'done', ''
        try:
            if self._stopping:
                raise asyncio.CancelledError
            with files.alone(self._file) as alone:      # DJ Helper can be open twice, but two of these would search twice as fast
                if not alone:
                    raise Problem('DJ Helper is already looking for tracks in another window.')
                await self._all()
        except asyncio.CancelledError:
            end = self._shown if self._shown[0] == 'done' else ('stopped', '')      # done: it was only still connected
        except Problem as e:
            end = 'login' if isinstance(e, BadLogin) else 'problem', str(e)
        except OSError as e:
            end = 'problem', f'Could not save: {e.strerror}'
        except Exception as e:                      # its text could contain the login
            end = 'problem', f'Something went wrong ({type(e).__name__})'
        if self._running:                           # it ended too early, so there may be something left
            with self._lock:
                self._running = False
                for s in self._typed.values():
                    if s['state'] in WORKING:
                        s['state'] = 'stopped'
                for row, _ in self._versions():
                    if row['state'] in WORKING:
                        row.update(state='', text='')
        self._hunting = False
        self._show(*end)
        self._ended.set()

    async def _all(self):
        self._memory = Memory(self._file, self._clock.now())
        if self._kept is None:
            self._kept = Answers(os.path.join(os.path.dirname(self._file), 'answers.json'), self._clock.now())
            self._answers = {text: a['files'] for text, a in self._kept.items()}
        self._connecting, self._checking = asyncio.Lock(), asyncio.Semaphore(CHECKS)
        self._sweep()
        try:
            while True:
                try:
                    return await self._round()
                except Lost:
                    self._lost()
        finally:                                    # stopped while it was closing the connection
            self._sweep()

    async def _round(self):
        """Everything until it is done or the connection is lost. Only the searches wait for each other: the downloads
        run next to them. When one of them loses the connection all of them stop, so that counts as one loss."""
        jobs, better, by_hand = {}, None, False     # jobs: what it is about -> task. better: the tracks that are looked for
        try:
            async with asyncio.TaskGroup() as group:
                while True:
                    self._added.clear()
                    for what in [what for what, task in jobs.items() if task.done()]:
                        del jobs[what]
                    if self._hunting and self._tracks is not better:
                        better = self._tracks
                        jobs['better'] = group.create_task(self._better(jobs, group))
                    for s in self._waiting():
                        if self._sent_today(s['key']):
                            await self._search_typed(s)     # it's only shown, so it doesn't wait for the others
                    if self._next_typed() and 'typed' not in jobs:
                        jobs['typed'], by_hand = group.create_task(self._all_typed()), True
                    for row, _ in self._versions():
                        if row['state'] == 'waiting' and row['path'] not in jobs:
                            jobs[row['path']], by_hand = group.create_task(self._first_good(row, self._files[row['path']])), True
                    if jobs:
                        added = asyncio.ensure_future(self._added.wait())
                        try:
                            await asyncio.wait({added, *jobs.values()}, return_when=asyncio.FIRST_COMPLETED)
                        finally:
                            added.cancel()
                        continue
                    if by_hand and self._net:
                        await self._linger()
                    with self._lock:                # from here on somebody who adds something has to start it again
                        if not self._added.is_set() and not self._waiting() and not (self._hunting and self._tracks is not better) \
                                and not any(row['state'] == 'waiting' for row, _ in self._versions()):
                            self._running = False
                            break
        except ExceptionGroup as e:
            if self._stopping:
                raise asyncio.CancelledError from None
            raise min(e.exceptions, key=lambda e: (isinstance(e, Lost), not isinstance(e, Problem))) from None
        finally:
            left = [t for path, t in self._tracks.items() if self._hunting and path not in self._finished]
            for t in left + [t for t in [*self._typed.values(), *(row for row, _ in self._versions())] if t['state'] in WORKING]:
                t.update(state='waiting', text='')
            await self._close()
            self._sweep()

    async def _better(self, jobs, group):
        for path, track in self._tracks.items():
            if path not in self._finished:
                files = await self._search(track)
                self._searched.add(path)
                if files:
                    jobs[path] = group.create_task(self._first_good(track, files))
                    self._added.set()

    def _next_typed(self):
        """What the owner typed and has to be sent, the first one first."""
        return next((s for s in self._waiting() if not self._sent_today(s['key'])), None)

    def _waiting(self):
        return [s for s in list(self._typed.values()) if s['state'] == 'waiting']

    def _sent_today(self, text):
        before = self._memory['searches'].get(text)
        return before if before and abs(self._clock.now() - before['when']) < DAY else None

    async def _all_typed(self):
        while s := self._next_typed():
            await self._search_typed(s)

    async def _linger(self):
        """Until something is added. Logging in again takes longer, and too many logins lead to a ban."""
        self._show('done')
        until = self._clock.now() + LINGER
        with contextlib.suppress(Problem):          # logged in somewhere else: nothing is lost by that now
            while self._clock.now() < until and not self._added.is_set():
                self._listen()
                await self._clock.sleep(.5)

    def _sweep(self):
        """Also what was left behind when the PC went off in the middle of a download."""
        with contextlib.suppress(OSError):
            for name in os.listdir(self._unfinished):
                if OURS.fullmatch(name):
                    self._delete(os.path.join(self._unfinished, name))
            os.rmdir(self._unfinished)              # only works when it's empty

    def _delete(self, path):
        """Only ever a download of our own."""
        if os.path.dirname(path) == self._unfinished and OURS.fullmatch(os.path.basename(path)):
            with contextlib.suppress(OSError):
                files.patiently(os.remove, path)

    # ------------------------------------------------ time and connection

    def _left(self, since, gap):
        """Seconds until the gap is over, and never more than the gap."""
        return min(gap, max(0, since + gap - self._clock.now()))

    async def _hold(self, since, gap):
        since = min(since, self._clock.now())       # the clock of the PC may have been set back
        while left := self._left(since, gap):
            self._listen()
            await self._clock.sleep(min(left, .5))
        self._listen()

    async def _sleep(self, seconds):
        await self._hold(self._clock.now(), seconds)

    def _listen(self):
        trouble = self._net and self._net.trouble()
        if trouble == 'kicked':
            raise Problem('This Soulseek account was logged in somewhere else. Close that program, or use a second account.')
        if trouble:
            raise Lost

    async def _online(self):
        async with self._connecting:
            if self._net:
                self._listen()
            else:
                await self._connect()

    async def _connect(self):
        since, gap = self._memory['pause']
        if left := self._left(since, gap):
            until = self._clock.now() + left
            clock = time.strftime('%H:%M', time.localtime(until))
            self._show('pausing', f'Soulseek closed the connection or could not be reached. It goes on at {clock}.', until)
            await self._hold(since, gap)
        self._show('connecting')
        await self._hold(self._memory['login'], LOGIN_GAP)
        login = self._login()
        if not login:
            raise BadLogin('Log in to Soulseek first.')
        self._online_since = self._clock.now()
        self._memory.save(login=self._online_since)
        self._net = self._network()
        await self._net.open(*login, self._share, self._unfinished)
        self._show('working')

    async def _close(self):
        net, self._net = self._net, None
        if net:
            await net.close()

    def _lost(self):
        """Trying again quickly is what gets people banned for longer."""
        now = self._clock.now()
        self._losses = self._losses + 1 if now - self._online_since < SOON else 1
        self._memory.save(pause=(now, PAUSE * min(self._losses, 2)))
        if self._losses > 2:
            raise Problem('Soulseek keeps closing the connection. Try again in a few hours.')

    async def _turn(self, by_hand):
        """Until the next search may be sent. What the owner typed goes first."""
        while True:
            last = self._memory['search']
            await self._hold(last, SEARCH_GAP)
            if last != self._memory['search']:      # somebody else was faster
                continue
            if by_hand or not self._next_typed():
                return
            await self._sleep(.5)

    # ------------------------------------------------ one track

    async def _search_typed(self, s):
        key = s['key']
        try:
            _, again = await self._look(s, key, choosing.words(s['typed']), by_hand=True)
        finally:                                    # also when it was stopped in the middle
            sent = self._memory['searches'].get(key)
            if sent and self._answers.get(key) and self._kept.get(key, {}).get('when') != sent['when']:
                self._answers[key] = [f for f in self._answers[key] if choosing.parts(f.path)[1] in q.AUDIO][:MOST]      # no pictures
                self._kept.keep(key, sent['when'], self._answers[key])
        if again:
            s.update(state='again', text=time.strftime('%H:%M', time.localtime(again)))
            return
        found = []
        for v in choosing.versions(self._answers.get(key, []), s['typed']):
            row = dict(path=f'new: {key} / {v.seconds} / {v.name}', name=v.name, seconds=v.seconds, state='', text='', new='')
            old = self._memory['tracks'].get(row['path'], {})
            if old.get('state') == 'found' and os.path.isfile(old['new']):
                row.update(old)
            found.append((row, v.files))
        s.update(state='done', found=found, when=self._memory['searches'][key]['when'])

    async def _search(self, track):
        """-> the files that fit, the best one first. Without any there is nothing left to do for this track."""
        old = self._memory['tracks'].get(track['path'], {})
        if old.get('state') == 'found':
            # checked again, because the one before may have been looked for with another quality or player
            if os.path.isfile(old['new']) and self._is_good(track['path'], await self._check(old['new'])):
                return self._finish(track, **old)
            old = {}
        whole, seconds = track['search'], self._seconds[track['path']]
        types = [t for t in self._types if t in choosing.LOSSLESS or track['path'] not in self._lossless]
        texts = set()
        for line in (whole, choosing.shorter(whole)):
            text = choosing.spaced(line).lower()
            if not text or text in texts:
                continue
            texts.add(text)
            files, again = await self._look(track, text, choosing.words(line))
            if again:                               # nobody knows what it found, so don't guess
                clock = time.strftime('%H:%M', time.localtime(again))
                return self._finish(track, old.get('state', 'waiting'), f'Already searched for today. It can search again after {clock}.')
            good = [f for f in files if choosing.fits(f, line, whole, seconds, self._limit, types)]
            if good:
                return sorted(good, key=lambda f: choosing.order(f, seconds, self._mp3_first))
        self._result(track, 'not found', 'Nobody has a file that fits')

    async def _look(self, track, text, words, by_hand=False):
        """-> files, and 0 or when this may be searched again, if the answers from before are gone"""
        for ready in (False, True):                 # twice, because the other kind of search may send the same text meanwhile
            while text == self._asking:
                await self._sleep(.5)               # and then its answers are on the way
            if before := self._sent_today(text):
                if text in self._answers or before['nothing']:
                    return self._answers.get(text, []), 0
                return [], before['when'] + DAY
            if not ready:
                await self._online()
                if not by_hand:
                    track.update(state='looking', text='Waiting for the next search')
                await self._turn(by_hand)
        now = self._clock.now()
        recent = {t: s for t, s in self._memory['searches'].items() if abs(now - s['when']) < DAY}
        self._answers = {t: files for t, files in self._answers.items() if t in recent}
        track.update(state='looking', text='Searching')
        # Saved before it is sent: if the app closes right now, the next start still knows about it.
        self._memory.save(search=now, searches={**recent, text: dict(when=now, nothing=False)})
        self._asking = text
        try:
            request = await self._net.search(text)
            try:
                await self._sleep(LISTEN)
            finally:                                # also when stopped: this search can't be repeated today
                files = list({(f.user, f.path): f for f in self._net.answers(request) if words <= choosing.words(f.path)}.values())
                if files:
                    self._answers[text] = files
        finally:
            self._asking = ''
        if not files:
            self._memory['searches'][text]['nothing'] = True
            self._memory.save()
        return files, 0

    def _honest(self, path, r):
        return r['verdict'] == q.OK and r['level'] >= self._rules[path][0] and not r['stops']

    def _is_good(self, path, r):
        refuse = self._rules[path][1]
        return self._honest(path, r) and not (refuse and refuse(r))

    async def _first_good(self, track, files):
        wanted, tries = track['path'], self._tries[track['path']]
        while True:
            checked = [(f, self._checked.get((f.user, f.path))) for f in files]     # also from before
            bad = [(f, r) for f, r in checked if r and not self._is_good(wanted, r)]
            skip, sizes = tries['failed'] | {(f.user, f.path) for f, _ in bad}, {f.size for f, _ in bad}
            left = [f for f in files if (f.user, f.path) not in skip]
            if tries['lossless'] >= ON_LOSSLESS:    # or a few fake WAVs would use up all tries
                left = [f for f in left if not choosing.is_lossless(f)] or left
            if not left or tries['count'] >= TRIES or tries['waited'] >= NOBODY:
                break
            # The same size may be the same fake, so those come last. All 320k MP3s of the same length have the same size.
            # Before them those who were asked already and didn't start in time.
            here = await self._download(track, sorted(left, key=lambda f: (f.size in sizes, f in tries['taken_back'])), tries)
            if not here:
                continue
            file, path = here
            try:
                track.update(state='checking', text='Checking the quality')
                r = self._checked[file.user, file.path] = await self._check(path)
                if self._is_good(wanted, r):
                    new = self._keep(path, file)
                    return self._result(track, 'found', r['claims'], new)
            finally:
                self._delete(path)
        unfit = sum(self._honest(wanted, r) for _, r in bad)
        text = [f'{n} {what}' for n, what in ((len(bad) - unfit, 'not good enough'), (unfit, "won't play on your player"),
                                              (len(tries['failed']), 'did not arrive')) if n]
        self._result(track, 'only fakes' if len(bad) > unfit else 'not found', ', '.join(text))

    async def _download(self, track, files, tries):
        """Asks the first one, and every NEXT seconds one more, because many people have a queue. Whoever sends first is
        followed to the end and the others are taken back. -> the file and where it is, or None: then look who is left"""
        while not self._places or all(f.user in self._busy for f in files):
            track.update(state='waiting', text='Waiting for a free download place')
            await self._sleep(.5)
        self._places -= 1
        asked, seen, here = {}, set(), None         # asked: file -> path, transfer
        try:
            await self._online()
            os.makedirs(self._unfinished, exist_ok=True)
            begun = last = due = self._clock.now()
            while True:
                now = self._clock.now()
                for file, (path, transfer) in list(asked.items()):
                    state, got = self._net.progress(transfer)
                    if state == 'failed':
                        tries['failed'].add((file.user, file.path))
                        await self._take_back(asked, [file])
                        due = now
                    elif got or state == 'done':
                        tries.update(count=tries['count'] + 1, lossless=tries['lossless'] + choosing.is_lossless(file), waited=0)
                        others = [f for f in asked if f != file]
                        tries['taken_back'].update(others)
                        await self._take_back(asked, others)
                        if await self._follow(track, file, path, transfer):
                            here = path
                            return file, path
                        tries['failed'].add((file.user, file.path))
                        return None
                free = [f for f in files if f not in seen and f.user not in self._busy]
                waited = tries['waited'] + now - begun
                if waited >= NOBODY or now - last >= GIVE_UP or not asked and not free:
                    tries['waited'] = waited
                    tries['failed'].update((f.user, f.path) for f in asked)
                    return None
                if free and now >= due and len(asked) < WAITING:
                    file = free[0]
                    if sum(map(choosing.is_lossless, seen)) >= PATIENT:      # or time runs out before anybody is asked for an MP3
                        file = next((f for f in free if not choosing.is_lossless(f)), file)
                    self._room(file.size)
                    seen.add(file)
                    self._busy.add(file.user)
                    path = os.path.join(self._unfinished, f'djhelper-{uuid.uuid4().hex}{choosing.parts(file.path)[1]}')
                    asked[file] = path, None
                    asked[file] = path, await self._net.download(file, path)
                    last, due = now, now + NEXT
                track.update(state='downloading', text=f'Asked {len(asked)} people, waiting for the first to start'
                             if len(asked) > 1 else 'Waiting for the download to start')
                await self._sleep(.5)
        finally:
            try:
                await self._take_back(asked, list(asked), here)
            finally:                                # also when it's cancelled in here, or a place would be gone
                self._places += 1

    async def _take_back(self, asked, files, keep=None):
        """Side by side, because one can take seconds. Stopping waits for it: until then a file may be in use."""
        async def one(file):
            path, transfer = asked[file]
            if transfer:
                await self._net.drop(transfer)
            if path != keep:
                self._delete(path)
            del asked[file]
            self._busy.remove(file.user)
        if files:
            work = asyncio.gather(*map(one, files))
            try:
                await asyncio.shield(work)
            finally:
                await asyncio.wait([work], timeout=10)

    async def _follow(self, track, file, path, transfer):
        """-> whether all of it is here"""
        self._room(file.size)
        moved, had = self._clock.now(), 0
        try:
            while True:
                state, got = self._net.progress(transfer)
                if state != 'running':
                    return state == 'done'
                if got > had:
                    moved, had = self._clock.now(), got
                    self._needed[path] = max(0, file.size - got)
                    track.update(text=f'Downloading {min(99, got * 100 // file.size)}%')
                elif self._clock.now() - moved >= STILL:
                    return False
                await self._sleep(.5)
        finally:
            self._needed.pop(path, None)

    def _room(self, size):
        if shutil.disk_usage(self._unfinished).free < sum(self._needed.values()) + size + 5e8:
            raise Problem('The disk is almost full.')

    async def _check(self, path):
        """In another process, which may crash on a damaged file. When stopped it finishes first: until then
        the file is in use and can't be deleted."""
        async with self._checking:
            work = asyncio.ensure_future(asyncio.to_thread(lambda: list(q.scan([path]))[0]))
            try:
                return await asyncio.shield(work)
            finally:
                await asyncio.wait([work], timeout=10)

    def _keep(self, path, file):
        stem, ext = os.path.splitext(choosing.safe_name(file.path, max(20, min(120, 240 - len(self._folder)))))
        n = 1
        while True:
            new = os.path.join(self._folder, f'{stem} ({n}){ext}' if n > 1 else stem + ext)
            try:
                if not os.path.exists(new):
                    files.patiently(os.rename, path, new)       # on Windows this never replaces a file
                    return new
            except FileExistsError:
                pass
            n += 1

    def _finish(self, track, state, text, new=''):
        track.update(state=state, text=text, new=new)
        if track['path'] in self._tracks:           # and not a version of a search by hand
            self._finished.add(track['path'])

    def _result(self, track, state, text, new=''):
        self._memory['tracks'][track['path']] = dict(state=state, text=text, new=new)
        self._memory.save()                         # nothing waits in here, so only one is saved at a time
        self._finish(track, state, text, new)
