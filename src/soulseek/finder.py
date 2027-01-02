"""What is searched, downloaded and checked when, and which file is good enough. pace.py makes the pauses, downloads.py gets the files."""
import asyncio
import contextlib
import ctypes
import hashlib
import itertools
import multiprocessing
import os
import re
import threading
import time
from concurrent.futures import wait
from ctypes import wintypes
from functools import partial

import files
from check import realquality as q

from . import choosing, pace
from .downloads import NOBODY, Downloads
from .login import load_login
from .memory import DAY, Answers, Memory
from .network import BadLogin, Lost, Network, Problem
from .pace import Clock, Line

LIMIT = 320                 # an MP3 that a search by hand shows has at least this
LISTEN = 20                 # how long answers to a search are collected. The next one can't be sent earlier anyway
FIRST, BY_HAND = 3, 45      # a search by hand shows the first ones after 3 seconds, and listens longer when no other one waits
TRIES, ON_LOSSLESS = 5, 3   # downloads per track that really started, and how many may be lossless while there are MP3s
CHECKS = 2                  # tracks at once. More would get in the way of DJ software
LINGER = 5 * 60             # stays connected after a search by hand, or the download would wait for the next login
ROWS = 100                  # versions on the screen
MOST = 5000                 # files of one search by hand
WORKING = 'waiting', 'looking', 'downloading', 'checking', 'converting'      # states of something that isn't finished

_kernel = ctypes.WinDLL('kernel32')
_kernel.SetThreadExecutionState.argtypes = [wintypes.DWORD]


def _no_use(refuse, r):
    """For a track that already sounds like a 320."""
    return q.bars(r) != '3' or refuse and refuse(r)


def _nameless(file):
    """To know a file again without writing down who has it."""
    return hashlib.sha256(f'{file.user}/{file.path}'.encode(errors='replace')).hexdigest()[:20]


class Finder:
    """Three kinds of work share one connection: better versions of tracks, searches by hand, and downloads of what those
    found. All of it can be added while it runs."""

    def __init__(self, state_file, login=load_login, network=Network, clock=Clock, *, into, convert):
        """What happens to a good file, because this folder knows nothing about converting: into(result of the check, small) -> the ending
        of what it has to become, or ''. convert(source, target, small, stop) -> what went wrong: '', 'broken', 'full' or 'stopped'"""
        self._file, self._clock, self._into, self._convert = state_file, clock, into, convert
        self._line = Line(state_file, login, network, clock, self._show, self._next_typed)      # the only way to Soulseek
        self._downloads = Downloads(self._line)
        self._tracks, self._searched, self._finished, self._hunting = {}, set(), set(), False   # the better versions
        self._typed = {}                            # the searches by hand, the newest is the last one
        self._answers, self._checked, self._kept = {}, {}, None      # kept while the app is open, so that you can stop and go on
        self._asking = {}                           # the texts that were sent, until all their answers are here -> the number of that search
        self._number, self._sent, self._when = 0, {}, {}      # of the last search, and for each text: of the last one that brought its answers, and when it was sent
        self._since = 1                             # answers for better versions count from this search on
        self._rules, self._tries = {}, {}           # for each download: the limit, refuse and small, and what was tried
        self._for_better, self._for_new = {}, {}    # the tasks: 'better' or 'search: ' and the text for the searches, and the path of each download
        self._moves, self._begun = [], False        # files that were moved and aren't in the memory yet, and whether that was read for this work
        self._files = {}                            # for a version that was picked: the files to try
        self._first = {}                            # for a version that is downloaded in the other format: what its row was before
        self._lock = threading.Lock()               # held while work is added, and while it looks if there is any left
        self._running, self._thread, self._loop = False, None, None
        self._task, self._stopping, self._ended = None, False, threading.Event()
        self._ended.set()
        self._show('idle')

    def start(self, wanted, limit, folder, share='', refuse=None, small=False):
        """Looks for better versions. wanted: dicts with path, search and seconds, and lossless when nothing else helps.
        folder: where good files go. share: a folder, or ''. refuse(result of the check): true when the file is no use, like an MP3 that a player can't play.
        small: everything has to be an MP3. Otherwise a lossless file becomes an AIFF, and an MP3 is only for when there is none"""
        with self._adding(folder, share):
            if self._looking_for_better():
                return
            if len(self._finished) >= len(self._tracks):        # otherwise it was stopped, and goes on with the same answers
                self._since = self._number + 1
            self._tracks = {w['path']: dict(path=w['path'], search=w['search'], state='waiting', text='', new='') for w in wanted}
            self._seconds = {w['path']: w.get('seconds') or 0 for w in wanted}
            self._limit, self._small = limit, small
            self._searched, self._finished, self._hunting = set(), set(), True      # paths
            self._lossless = {w['path'] for w in wanted if w.get('lossless')}
            for path in self._tracks:
                self._begin(path, limit, partial(_no_use, refuse) if path in self._lossless else refuse, small)

    def look(self, text, folder, share='', fresh=False):
        """A search by hand. Again for the same text only shows what it found, but with fresh it's sent again, and adds what is new."""
        key = choosing.spaced(text).lower()
        with self._adding(folder, share):
            s = self._typed.get(key)
            if s and s['state'] in WORKING:
                return
            if self._shows(s) and not fresh:
                s['old'] = True
            else:
                found = [v for v in s['found'] if fresh or v[0]['state'] in WORKING] if s else []
                s = dict(typed=text, key=key, state='waiting', text='', when=0, found=found, fresh=fresh, since=self._number + 1)
            s['asked'] = self._clock.now()
            self._typed.pop(key, None)
            self._typed[key] = s

    def knows(self, text):
        """Whether it can show this without a search."""
        return self._shows(self._typed.get(choosing.spaced(text).lower()))

    def _shows(self, s):
        """Whether a search by hand found something less than a day ago. Any other is sent again."""
        return bool(s) and s['state'] == 'done' and bool(s['found']) and abs(self._clock.now() - s['when']) < DAY

    def download(self, wanted, folder, share='', refuse=None, small=False):
        """wanted: paths of versions from status(). small: as an MP3, otherwise as an AIFF, and then nobody is asked for an MP3.
        What was downloaded like that already isn't downloaded again. What there is in the other format comes back when it doesn't work out."""
        with self._adding(folder, share):
            for row, files in self._versions():
                there = os.path.isfile(row['new']) and row['new'].lower().endswith('.mp3') == small
                if row['path'] in wanted and row['state'] not in WORKING and not there:
                    self._begin(row['path'], LIMIT, refuse if small else partial(_no_use, refuse), small)
                    good = [f for f in self._best_first(row, files) if small or choosing.is_lossless(f)]
                    self._files[row['path']] = good = sorted(good, key=lambda f: choosing.is_lossless(f) == small)
                    if row['state'] == 'found' and os.path.isfile(row['new']):
                        self._first[row['path']] = {k: row[k] for k in ('state', 'text', 'new')}
                    row.update(state='waiting', text='', new='', into='mp3' if small else 'aiff')
                    if not good:
                        row.update(state='not found', text='only worse files', new=self._first_file(row['path']))

    def _first_file(self, path):
        """-> the file in the other format that a version had before, or ''"""
        new = self._first.get(path, {}).get('new', '')
        return new if os.path.isfile(new) else ''

    def _halt(self, row):
        """Its download was stopped, so the row is like before it."""
        row.update(self._first[row['path']] if self._first_file(row['path']) else dict(state='', text=''))

    def follow(self, before, now):
        """A file that was downloaded is somewhere else now."""
        for row in [*(row for row, _ in self._versions()), *self._first.values()]:
            if row['new'] and files.same(row['new'], before):
                row['new'] = now
        with self._lock:
            self._moves.append((before, now))
            if self._running:                       # only one may write the memory at a time
                self._loop.call_soon_threadsafe(lambda: self._begun and self._save_moves(self._line.memory))
                return
            if self._thread:
                self._thread.join()
            with contextlib.suppress(OSError), files.alone(self._file, 2) as alone:
                if alone:                           # otherwise another window looks for tracks, and it's saved the next time
                    self._save_moves(Memory(self._file, self._clock.now()))

    def _save_moves(self, memory):
        moves, changed = list(self._moves), False
        for before, now in moves:
            for t in memory['tracks'].values():
                if t['new'] and files.same(t['new'], before):
                    t['new'], changed = now, True
        with contextlib.suppress(OSError):          # then it tries again the next time
            if changed:
                memory.save()
            del self._moves[:len(moves)]

    def _begin(self, path, limit, refuse, small):
        self._rules[path] = limit, refuse, small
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
                self._loop.call_soon_threadsafe(self._added.set)
                return
            if self._thread:                        # it is still closing the last connection
                self._thread.join()
            yield
            self._share = share
            self._downloads.begin(folder)
            self._task, self._stopping, self._running, self._begun = None, False, True, False
            self._added, self._loop = asyncio.Event(), asyncio.new_event_loop()
            self._ended.clear()
            self._show('working')
            self._thread = threading.Thread(target=lambda: asyncio.run(self._main(), loop_factory=lambda: self._loop), daemon=True)
            self._thread.start()

    def stop(self):
        """Ends everything. Comes back when it has stopped and cleaned up."""
        if not self._stopping:
            self._stopping = True
            if self._task:
                with contextlib.suppress(RuntimeError):     # it just ended by itself
                    self._task.get_loop().call_soon_threadsafe(self._task.cancel)
        self._ended.wait(15)

    def stop_better(self, path=None):
        """Ends only the better versions, or only the one for this track. Comes back when none of their files is in use anymore."""
        self._stop_only(partial(self._end_better, path))

    def stop_new(self, paths=None, text=''):
        """Ends only the searches by hand and their downloads, or only the downloads of the versions with these paths, or only the search for this text."""
        self._stop_only(partial(self._end_new, paths, choosing.spaced(text).lower()))

    def _stop_only(self, end):
        with self._lock:
            if not self._running:
                return
            thread, over = self._thread, asyncio.run_coroutine_threadsafe(self._end(end), self._loop)
        until = time.monotonic() + 15
        while thread.is_alive() and time.monotonic() < until and not wait([over], .1).done:
            pass

    async def _end(self, end):
        if self._running:                           # or it just ended by itself. Then somebody may hold the lock and wait for this thread
            with self._lock:                        # what is added after this starts as usual
                tasks = end()
            await self._cancel(tasks)

    def _end_better(self, only):
        for path, track in self._tracks.items():
            if path not in self._finished and only in (None, path):
                track.update(state='waiting', text='')
        if only:
            if only in self._tracks:
                self._finished.add(only)            # the search goes on for the others, and leaves this one out
            return [task for path, task in self._for_better.items() if path == only]
        self._hunting = False
        return list(self._for_better.values())

    def _end_new(self, paths, key):
        ends = {'search: ' + key} if key else paths         # None for everything
        for s in self._typed.values():
            if (ends is None or 'search: ' + s['key'] in ends) and s['state'] in WORKING:
                s['state'] = 'stopped'
        for row, _ in self._versions():
            if (ends is None or row['path'] in ends) and row['state'] in WORKING:
                self._halt(row)
        return [task for what, task in self._for_new.items() if ends is None or what in ends]

    @staticmethod
    async def _cancel(tasks):
        """Comes back when they have cleaned up. Each one is cancelled only once, because a second time would interrupt that."""
        for task in tasks:
            if not task.cancelling():
                task.cancel()
        while left := [task for task in tasks if not task.done()]:
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.wait(left)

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
        """A search by hand for the screen. wait: seconds until it's sent. files, people: what is good enough, of all versions.
        more: how many versions are too many for the screen. worse: how many versions are left out because
        nobody has a file that is good enough, and kinds: what there is of them.
        when: 0, or when this was searched for, if nothing was sent for it this time. asked: when somebody typed it
        In a version, whole and small: how many people have it lossless, and as a good MP3"""
        rows, rest, fine, worse, wait = [], [], set(), 0, 0
        for row, files in s['found']:
            good = self._best_first(row, files)
            if good or row['state']:
                fine.update((f.user, f.path) for f in good)
                rows.append(dict(row, kind=choosing.kind((good or files)[0]), kbps=(good or files)[0].kbps, people=len({f.user for f in good or files}),
                                 whole=len({f.user for f in files if choosing.is_lossless(f)}),
                                 small=len({f.user for f in files if choosing.promises(f, LIMIT) and not choosing.is_lossless(f)})))
            else:
                worse += 1
                rest += files
        shown = [r for i, r in enumerate(rows) if i < ROWS or r['state']]
        if s['state'] == 'waiting' and self._line.memory:
            line = [t['key'] for t in self._waiting()]
            wait = max(self._line.left(self._line.memory['search'], pace.SEARCH_GAP),
                       0 if self._line.net else self._line.left(self._line.memory['login'], pace.LOGIN_GAP))
            wait = round(wait + pace.SEARCH_GAP * (line.index(s['key']) if s['key'] in line else 0))
        mp3 = [f for f in rest if choosing.parts(f.path)[1] == '.mp3']      # of those only the best one is worth a word
        kinds = sorted({choosing.kind(f) for f in rest if f not in mp3}) + [choosing.kind(f) for f in sorted(mp3, key=lambda f: -f.kbps)[:1]]
        return dict(text=s['typed'], state=s['state'], when=s['when'] if s.get('old') and s['state'] == 'done' else 0, asked=s['asked'], wait=wait, versions=shown,
                    files=len(fine), people=len({user for user, _ in fine}), more=len(rows) - len(shown), worse=worse, kinds=kinds)

    def _best_first(self, row, files):
        """Without those that aren't good enough."""
        return sorted((f for f in files if choosing.promises(f, LIMIT)),
                      key=lambda f: (not choosing.is_lossless(f), 0 if choosing.is_lossless(f) else -f.kbps, choosing.order(f, row['seconds'])))

    def _versions(self):
        return [v for s in list(self._typed.values()) for v in s['found']]

    def _looking_for_better(self):
        return self._hunting and len(self._finished) < len(self._tracks)

    def _show(self, state, text='', until=0):
        self._shown = state, text, until

    async def _main(self):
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
                        self._halt(row)
        self._hunting = False
        self._show(*end)
        self._ended.set()

    async def _all(self):
        self._line.begin(self._share, self._downloads.unfinished)
        self._begun = True
        self._save_moves(self._line.memory)
        if self._kept is None:
            self._kept = Answers(os.path.join(os.path.dirname(self._file), 'answers.json'), self._clock.now())
            for text, a in self._kept.items():
                self._answers[text], self._when[text], self._sent[text] = a['files'], a['when'], 0
        self._checking = asyncio.Semaphore(CHECKS)
        self._sending = asyncio.Lock()              # what the owner typed is sent in this order
        self._downloads.sweep()
        try:
            while True:
                try:
                    return await self._round()
                except Lost:
                    self._line.lost()
        finally:                                    # stopped while it was closing the connection
            self._downloads.sweep()

    async def _round(self):
        """Everything until it is done or the connection is lost. Only the searches wait for each other: the downloads
        run next to them. When one of them loses the connection all of them stop, so that counts as one loss."""
        self._for_better, self._for_new, errors = {}, {}, []
        try:
            await self._work()
        except Exception as e:
            errors.append(e)
        finally:
            tasks = [*self._for_better.values(), *self._for_new.values()]
            await self._cancel(tasks)
            errors += [e for task in tasks if not task.cancelled() and (e := task.exception())]
            left = [t for path, t in self._tracks.items() if self._hunting and path not in self._finished]
            for t in left + [t for t in [*self._typed.values(), *(row for row, _ in self._versions())] if t['state'] in WORKING]:
                t.update(state='waiting', text='')
            await self._line.close()
            self._downloads.sweep()
        if errors:
            raise asyncio.CancelledError if self._stopping else min(errors, key=lambda e: (isinstance(e, Lost), not isinstance(e, Problem)))

    async def _work(self):
        """Until nothing is left to do, or something went wrong in one of the tasks."""
        started, by_hand = None, False              # started: the tracks that are looked for
        while True:
            self._added.clear()
            for jobs in (self._for_better, self._for_new):
                for what, task in list(jobs.items()):
                    if task.done():
                        if not task.cancelled() and task.exception():
                            return
                        del jobs[what]
            if self._hunting and self._tracks is not started and not self._for_better:      # the ones before may still clean up
                started = self._tracks
                self._for_better['better'] = asyncio.create_task(self._better())
            for s in self._waiting():
                if (name := 'search: ' + s['key']) not in self._for_new:
                    by_hand = by_hand or not self._settled(s)        # otherwise it's only shown
                    self._for_new[name] = asyncio.create_task(self._search_typed(s))
            for row, _ in self._versions():
                if row['state'] == 'waiting' and row['path'] not in self._for_new:
                    self._for_new[row['path']], by_hand = asyncio.create_task(self._first_good(row, self._files[row['path']])), True
            if self._for_better or self._for_new:
                added = asyncio.create_task(self._added.wait())
                try:
                    await asyncio.wait({added, *self._for_better.values(), *self._for_new.values()}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    added.cancel()
                continue
            if by_hand and self._line.net:
                await self._linger()
            with self._lock:                        # from here on somebody who adds something has to start it again
                if not self._added.is_set() and not self._waiting() and not (self._hunting and self._tracks is not started) \
                        and not any(row['state'] == 'waiting' for row, _ in self._versions()):
                    self._running = False
                    return

    async def _better(self):
        for path, track in self._tracks.items():
            if path not in self._finished:
                files = await self._search(track)
                self._searched.add(path)
                if files:
                    self._for_better[path] = asyncio.create_task(self._first_good(track, files))
                    self._added.set()

    def _next_typed(self):
        """What the owner typed and has to be sent, the first one first."""
        return next((s for s in self._waiting() if s['key'] not in self._asking and not self._settled(s)), None)

    def _waiting(self):
        return [s for s in list(self._typed.values()) if s['state'] == 'waiting']

    async def _linger(self):
        """Until something is added. Logging in again takes longer, and too many logins lead to a ban."""
        self._show('done')
        until = self._clock.now() + LINGER
        with contextlib.suppress(Problem):          # logged in somewhere else: nothing is lost by that now
            while self._clock.now() < until and not self._added.is_set():
                self._line.listen()
                await self._clock.sleep(.5)

    # ------------------------------------------------ one track

    async def _search_typed(self, s):
        key, began = s['key'], self._clock.now()
        try:
            await self._look(s, key, choosing.words(s['typed']), partial(self._settled, s), by_hand=True)
        except BaseException:                       # it was stopped, or the connection was lost
            if self._settled(s):
                self._show_answers(s, began)
            raise
        self._show_answers(s, began)

    def _show_answers(self, s, began):
        key = s['key']
        when = self._when[key]
        if self._answers.get(key):
            self._group(s)
            if self._kept.get(key, {}).get('when') != when:
                self._kept.keep(key, when, self._answers[key])
        s.update(state='done', when=when, old=when < began, fresh=False)

    def _has(self, text, since):
        """Whether its answers are here, from this search on and not older than a day."""
        return self._sent.get(text, -1) >= since and abs(self._clock.now() - self._when[text]) < DAY

    def _settled(self, s):
        """Whether a search by hand doesn't have to be sent."""
        return self._has(s['key'], s['since']) or not s['fresh'] and self._has(s['key'], 0) and bool(self._answers.get(s['key']))

    def _group(self, s):
        """Sorts all answers so far into versions. The rows from before keep their dict and their place, and new ones come after them."""
        versions = choosing.versions(self._answers[s['key']], s['typed'])
        with self._lock:                            # nobody may start a download of a row that goes away
            before, found = s['found'], []
            which = choosing.matching([f for _, f in before], [v.files for v in versions], {i for i, (row, _) in enumerate(before) if row['state']})
            now = {old: v for old, v in zip(which, versions) if old is not None}
            for i, (row, files) in enumerate(before):
                if i in now and not row['state']:
                    row.update(name=now[i].name, seconds=now[i].seconds)
                if i in now or row['state']:
                    found.append((row, now[i].files if i in now else files))
            paths = {row['path'] for row, _ in before}
            tracks = self._line.memory['tracks']
            got = {t['file']: t for path, t in tracks.items() if path.startswith('new: ') and 'file' in t}
            for v in (v for old, v in zip(which, versions) if old is None):
                path = first = f'new: {s["key"]} / {v.seconds} / {v.name}'
                for n in itertools.count(2):
                    if path not in paths:
                        break
                    path = f'{first} / {n}'
                paths.add(path)
                row = dict(path=path, name=v.name, seconds=v.seconds, state='', text='', new='')
                found.append(({**row, **self._from_before(tracks.get(path), got, v.files)}, v.files))
            s['found'] = found

    @staticmethod
    def _from_before(track, got, files):
        """What a version gets when one of its files is in got, the ones that were downloaded already. The path of its row may
        have been another one then. track: what the memory has for this path"""
        old = [got[name] for name in map(_nameless, files) if name in got] if got else []
        if track and 'file' not in track:           # from an older DJ Helper
            old.append(track)
        return next(({k: t[k] for k in ('state', 'text', 'new')} for t in old if t['state'] == 'found' and os.path.isfile(t['new'])), {})

    async def _search(self, track):
        """-> the files that fit, the best one first. Without any there is nothing left to do for this track."""
        old = self._line.memory['tracks'].get(track['path'], {})
        if old.get('state') == 'found':
            # checked again, because the one before may have been looked for with another quality or player, or wasn't converted yet
            if os.path.isfile(old['new']) and self._is_good(track['path'], r := await self._check(old['new'])) and not self._into(r, False):
                return self._finish(track, old['state'], old['text'], old['new'])
            old = {}
        whole, seconds = track['search'], self._seconds[track['path']]
        texts = set()
        less = choosing.shorter(whole)
        for line in (whole, less, choosing.looser(less) if seconds else ''):       # without the length it could be another track
            text = choosing.spaced(line).lower()
            if not text or text in texts:
                continue
            texts.add(text)
            files = await self._look(track, text, choosing.words(line), lambda: track['path'] in self._finished or self._has(text, self._since))
            if track['path'] in self._finished:     # stopped meanwhile
                return
            good = [f for f in files if choosing.fits(f, line, whole, seconds, self._limit)
                    and (choosing.is_lossless(f) or track['path'] not in self._lossless)]
            if good:
                return sorted(good, key=lambda f: choosing.order(f, seconds, self._small))
        self._result(track, 'not found', 'Nobody has a file that fits')

    async def _look(self, track, text, words, known, by_hand=False):
        """-> files. known(): whether the answers from before are enough"""
        if await self._here(text, known):
            return self._answers.get(text, [])
        async with self._sending if by_hand else contextlib.nullcontext():
            await self._line.online()
            if not by_hand:
                track.update(state='looking', text='Waiting for the next search')
            await self._line.turn(by_hand)
            if await self._here(text, known):       # the other kind of search sent it meanwhile
                return self._answers.get(text, [])
            now = self._clock.now()
            self._answers = {t: files for t, files in self._answers.items() if abs(now - self._when[t]) < DAY and (t != text or by_hand and track['fresh'])}
            track.update(state='looking', text='Searching')
            self._line.memory.save(search=now)      # before it is sent: if the app closes right now, the next start still waits long enough
            self._number += 1
            self._asking[text], self._when[text] = number, _ = self._number, now
        before, over = self._answers.get(text), False
        try:
            await self._listen(track, text, words, by_hand)
            over = True
        finally:                                    # what came until it was stopped or the connection was lost counts. It isn't sent again by itself
            if over or self._answers.get(text) is not before:
                self._sent[text] = number
            del self._asking[text]
        return self._answers.get(text, [])

    async def _here(self, text, known):
        """Whether it doesn't have to be sent. Waits while somebody else listens for the same."""
        while number := self._asking.get(text):
            await self._line.sleep(.5)
            if self._sent.get(text, 0) >= number:
                return True
        return known()

    async def _listen(self, track, text, words, by_hand):
        """Sends it and collects the answers. Those to a search by hand are on the screen while it listens."""
        got, old = {}, {(f.user, f.path): f for f in self._answers.get(text, [])}      # old: only when the owner searches again

        def hear():
            before = len(got)
            for f in self._line.net.answers(request):
                if len(got) < MOST and choosing.parts(f.path)[1] in q.AUDIO and words <= choosing.words(f.path):      # no pictures
                    got.setdefault((f.user, f.path), f)
            if len(got) > before:
                self._answers[text] = list({**old, **got}.values())
                return True

        request = await self._line.net.search(text)
        try:
            heard, others = 0, False                # others: whether something else that was typed had to wait for this
            while heard < (BY_HAND if by_hand and not others else LISTEN):
                step = LISTEN if not by_hand else 1 if heard else FIRST
                await self._line.sleep(step)
                heard += step
                others = others or bool(self._next_typed() and self._line.left(self._line.memory['search'], pace.SEARCH_GAP))
                if by_hand and hear():
                    self._group(track)
        finally:                                    # also when stopped, so that nothing is lost
            hear()
            self._line.net.forget(request)
        return list(got.values())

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
            here = await self._downloads.download(track, sorted(left, key=lambda f: (f.size in sizes, f in tries['taken_back'])), tries)
            if not here:
                continue
            (file, path), new = here, ''
            try:
                track.update(state='checking', text='Checking the quality')
                r = self._checked[file.user, file.path] = await self._check(path)
                if self._is_good(wanted, r):
                    ending = self._into(r, self._rules[wanted][2])
                    text = 'MP3 320' if ending == '.mp3' else 'AIFF lossless' if r['claims'].endswith(' lossless') else r['claims']
                    if ending:
                        new = self._downloads.place(ending)
                        track.update(state='converting', text=f'Making the {text.split()[0]}')
                        if not await self._made(path, new, ending == '.mp3'):
                            tries['failed'].add((file.user, file.path))
                            continue
                    name = track.get('name') or track['search'] or choosing.parts(file.path)[0]      # like its row, or like the old track
                    return self._result(track, 'found', text, self._downloads.keep(new or path, re.sub(r'[\\/]', '-', name) + '.x'), file)
            finally:
                for left in (path, new, new + '.part'):     # .part: converting crashed in the middle
                    self._downloads.delete(left)
        unfit = sum(self._honest(wanted, r) for _, r in bad)
        text = [f'{n} {what}' for n, what in ((len(bad) - unfit, 'not good enough'), (unfit, "won't play on your player"),
                                              (len(tries['failed']), 'did not arrive')) if n]
        self._result(track, 'only fakes' if len(bad) > unfit else 'not found', ', '.join(text))

    async def _check(self, path):
        """In another process, which may crash on a damaged file. When stopped it finishes first: until then
        the file is in use and can't be deleted."""
        async with self._checking:
            work = asyncio.ensure_future(asyncio.to_thread(lambda: list(q.scan([path]))[0]))
            try:
                return await asyncio.shield(work)
            finally:
                await asyncio.wait([work], timeout=10)

    async def _made(self, path, new, small):
        """-> whether new is there now. When stopped it ends quickly, and until then both files are in use, like in _check()."""
        async with self._checking:
            stop = multiprocessing.Event()
            work = asyncio.ensure_future(asyncio.to_thread(lambda: self._convert(path, new, small, stop)))
            try:
                why = await asyncio.shield(work)
            finally:
                stop.set()
                await asyncio.wait([work], timeout=10)
        if why == 'full':
            raise Problem('The disk is almost full.')
        return not why

    def _finish(self, track, state, text, new=''):
        track.update(state=state, text=text, new=new)
        if track['path'] in self._tracks:           # and not a version of a search by hand
            self._finished.add(track['path'])

    def _result(self, track, state, text, new='', file=None):
        """file: the one that was good"""
        first = '' if new else self._first_file(track['path'])
        if not first:                               # otherwise the memory still has that one
            self._line.memory['tracks'][track['path']] = dict(state=state, text=text, new=new, **({'file': _nameless(file)} if file else {}))
            self._line.memory.save()                # nothing waits in here, so only one is saved at a time
        self._finish(track, state, text, new or first)
