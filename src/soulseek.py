"""Finds better versions of tracks on Soulseek: search, download, check, and take the next one while it is a fake.

There is no window here, app.py starts it and asks status(). It goes slowly on purpose, because Soulseek bans
people who search or log in too often. The only files it ever deletes are its own unfinished downloads.
"""
import asyncio
import contextlib
import ctypes
import json
import logging
import os
import re
import shutil
import socket
import threading
import time
import unicodedata
import uuid
import zlib
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from functools import partial

import realquality as q

TYPES = ('.mp3', '.wav', '.aiff', '.aif')
LOSSLESS = ('.flac', '.wav', '.aiff', '.aif')
SEARCH_GAP, LOGIN_GAP, DAY = 20, 60, 24 * 3600      # seconds
LISTEN = 12                 # how long answers to a search are collected
NEXT, WAITING = 10, 10      # seconds until the next person is asked too, and how many may be asked at once
GIVE_UP, NOBODY = 60, 160   # seconds without a start: after the last one was asked, and for the whole track
STILL = 30                  # for a download that stands still
PATIENT = 5                 # people who are asked for a lossless file, before one with an MP3 is next
PAUSE = 35 * 60             # a ban takes 30 minutes
SOON = 10 * 60              # a connection that is lost within this time was lost right away
TRIES, ON_LOSSLESS = 5, 3   # downloads per track that really started, and how many may be lossless while there are MP3s
DOWNLOADS, CHECKS = 5, 2    # tracks at once. More checks would get in the way of DJ software
VERSIONS = set('''remix remixed rmx rework edit live instrumental acapella acappella accapella cappella karaoke cover
    bootleg mashup flip dub vip'''.split())
UNFINISHED = 'DJ Helper unfinished'
OURS = re.compile(r'djhelper-[0-9a-f]{32}\.\w+')        # what a download is called in there

File = namedtuple('File', 'user path size kbps seconds free queue speed')     # one answer to a search


class Lost(Exception):
    """The connection is gone, or Soulseek says that we are banned."""


class Problem(Exception):
    """Something only the owner can solve, as a sentence for the screen."""


class BadLogin(Problem):
    """Solved by logging in again."""


# ---------------------------------------------------------------- the login, in the Windows Credential Manager

class _Credential(ctypes.Structure):
    _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD), ('TargetName', wintypes.LPWSTR),
                ('Comment', wintypes.LPWSTR), ('LastWritten', wintypes.FILETIME), ('BlobSize', wintypes.DWORD),
                ('Blob', ctypes.c_void_p), ('Persist', wintypes.DWORD), ('AttributeCount', wintypes.DWORD),
                ('Attributes', ctypes.c_void_p), ('TargetAlias', wintypes.LPWSTR), ('UserName', wintypes.LPWSTR)]


LOGIN = 'DJ Helper Soulseek'
_windows = ctypes.WinDLL('advapi32', use_last_error=True)
_windows.CredWriteW.argtypes = [ctypes.POINTER(_Credential), wintypes.DWORD]
_windows.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                               ctypes.POINTER(ctypes.POINTER(_Credential))]
_windows.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_windows.CredFree.argtypes = [ctypes.c_void_p]
_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel.CreateMutexW.restype = wintypes.HANDLE
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel.SetThreadExecutionState.argtypes = [wintypes.DWORD]


def save_login(name, password, target=LOGIN):
    blob = password.encode('utf-16-le')
    keep = ctypes.create_string_buffer(blob, len(blob))
    c = _Credential(Type=1, TargetName=target, BlobSize=len(blob), Blob=ctypes.cast(keep, ctypes.c_void_p),
                    Persist=2, UserName=name)           # a normal password, on this PC only
    if not _windows.CredWriteW(c, 0):
        raise ctypes.WinError(ctypes.get_last_error())


def load_login(target=LOGIN):
    """-> name, password, or None"""
    found = ctypes.POINTER(_Credential)()
    if not _windows.CredReadW(target, 1, 0, found):
        return None
    try:
        c = found.contents
        return c.UserName, ctypes.string_at(c.Blob, c.BlobSize).decode('utf-16-le')
    finally:
        _windows.CredFree(found)


def forget_login(target=LOGIN):
    _windows.CredDeleteW(target, 1, 0)


# ---------------------------------------------------------------- choosing

def _spaced(text):
    """Punctuation turned into spaces. That also means that no word starts with a -, which would exclude it."""
    return ' '.join(''.join(c if unicodedata.category(c)[0] in 'LNM' else ' '
                            for c in unicodedata.normalize('NFC', text)).split())


def _words(text):
    """To compare: without accents, capitals and the apostrophe in "don't"."""
    text = unicodedata.normalize('NFKD', re.sub("['’‘`´]", '', text)).casefold()
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return set(_spaced(text.translate(str.maketrans('øłđı', 'oldi'))).split())


def shorter(line):
    """Less to search for: without (brackets), feat. and "Original Mix". A (Somebody Remix) stays, it's another track."""
    line = re.sub(r'\([^()]*\)|\[[^\[\]]*\]', lambda m: m[0] if _words(m[0]) & VERSIONS else ' ', line)
    line = re.sub(r'(?<!\d\s)\b(?:feat|ft|featuring)\b[^()\[\]]*?(?=\s-\s|[(\[]|$)', ' ', line, flags=re.I)
    line = re.sub(r'[\s-]*\b(?:original|extended)\s+(?:mix|version)\b', ' ', line, flags=re.I)
    return re.sub(r'\s+', ' ', line).strip(' -')


def _parts(path):
    name = re.split(r'[\\/]', path)[-1]
    return os.path.splitext(name)[0], os.path.splitext(name)[1].lower()


def fits(file, line, whole, seconds, limit, types):
    """line: what was searched for. whole: the full name of the track, which says if it should be a remix."""
    stem, ext = _parts(file.path)
    name, title = _words(stem), _words(re.split(r'\s[-–—]\s', line, maxsplit=1)[-1])
    return (ext in types and file.size > 0
            and title <= name and _words(line) <= _words(file.path)
            and not name & VERSIONS - _words(whole)
            and not (ext == '.mp3' and file.kbps and file.kbps < limit)
            and not (seconds and file.seconds and abs(file.seconds - seconds) > 5))


def is_lossless(file):
    return _parts(file.path)[1] in LOSSLESS


def order(file, seconds):
    """The best version first, then who is likely to send it soon."""
    away = abs(file.seconds - seconds) if seconds and file.seconds else 6
    return not is_lossless(file), not file.free, file.queue, away, -file.speed


def safe_name(path, longest=120):
    """A name that Windows accepts, from a path that a stranger typed."""
    stem, ext = _parts(path)
    stem = ''.join('-' if c in '<>:"/\\|?*' else c for c in stem if unicodedata.category(c)[0] != 'C')
    stem = stem.strip(' .')[:longest].strip(' .') or 'track'
    if re.fullmatch(r'(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[0-9¹²³])\s*(\..*)?', stem, re.I):
        stem = '_' + stem
    return stem + ext


# ---------------------------------------------------------------- the network

def _free_port(usual):
    """The usual port, or any other one when SoulseekQt already has it."""
    for port in (usual, 0):
        with contextlib.suppress(OSError), socket.socket() as s:
            s.bind(('0.0.0.0', port))
            return s.getsockname()[1]
    return usual


def _readers():
    """Reads the shared folder. Only two at a time, apart from the downloads, and it stops at once."""
    pool = ThreadPoolExecutor(2)
    pool.shutdown = partial(pool.shutdown, wait=False, cancel_futures=True)
    return pool


class Network:
    """The few things we need from aioslsk. It's only imported here, so nobody waits for it who doesn't use it."""

    def __init__(self):
        self._client, self._said = None, ''

    @staticmethod
    def settings(name, password, share, folder):
        from aioslsk import settings as s
        shared = [s.SharedDirectorySettingEntry(path=share)] if share and os.path.isdir(share) else []
        return s.Settings.model_construct(      # without looking for settings in the environment
            credentials=s.CredentialsSettings(username=name, password=password),
            network=s.NetworkSettings(server=s.ServerSettings(reconnect=s.ReconnectSettings(auto=False)),
                                      listening=s.ListeningSettings(port=_free_port(60000), obfuscated_port=0),
                                      upnp=s.UpnpSettings(enabled=False)),
            shares=s.SharesSettings(download=folder, directories=shared),
            rooms=s.RoomsSettings(auto_join=False, private_room_invites=False))

    async def open(self, name, password, share, folder):
        from aioslsk import events
        from aioslsk.client import SoulSeekClient
        from aioslsk.exceptions import AuthenticationError
        logging.getLogger('aioslsk').setLevel(logging.CRITICAL + 1)     # it would log names and passwords
        self._client = c = SoulSeekClient(self.settings(name, password, share, folder), executor_factory=_readers)
        c.events.register(events.KickedEvent, self._kicked)
        c.events.register(events.AdminMessageEvent, self._announced)
        c.events.register(events.PrivateMessageEvent, self._message)
        try:
            async with asyncio.timeout(60):
                await c.start()
                await c.login()
        except AuthenticationError as e:
            if e.reason == 'INVALIDPASS':
                raise BadLogin('Soulseek says that the password is wrong.') from None
            if e.reason == 'INVALIDUSERNAME':
                raise BadLogin("Soulseek doesn't accept this name.") from None
            raise Lost from None
        except Exception:
            raise Lost from None

    def _kicked(self, event):
        self._said = 'kicked'

    def _announced(self, event):
        if re.search(r'\bbann?ed\b', event.message, re.I):
            self._said = self._said or 'lost'

    def _message(self, event):
        if event.message.is_server_message():       # anybody else can write that too
            self._announced(event.message)

    def trouble(self):
        """-> '', 'kicked' or 'lost'"""
        return self._said or ('' if self._client.session else 'lost')

    async def close(self):
        if self._client:
            with contextlib.suppress(Exception):
                async with asyncio.timeout(3):
                    await self._client.stop()

    async def search(self, text):
        try:
            return await self._client.searches.search(text)
        except Exception:                           # it could not be sent
            raise Lost from None

    def answers(self, request):
        from aioslsk.protocol.primitives import AttributeKey
        self._client.searches.remove_request(request)
        found = []
        for r in request.results:
            for f in r.shared_items:                # the locked ones are in another list
                a = f.get_attribute_map()
                found.append(File(r.username, f.filename, f.filesize, a.get(AttributeKey.BITRATE, 0),
                                  a.get(AttributeKey.DURATION, 0), r.has_free_slots, r.queue_size, r.avg_speed))
        return found

    async def download(self, file, path):
        """Not started until it knows where to save: by itself it would use the name that the other one sent."""
        t = await self._client.transfers.download(file.user, file.path, paused=True)
        t.local_path = path
        await self._client.transfers.queue(t)
        return t

    def progress(self, transfer):
        """-> 'done', 'failed' or 'running', and how many bytes are here"""
        return ({'COMPLETE': 'done', 'FAILED': 'failed', 'ABORTED': 'failed'}.get(transfer.state.VALUE.name, 'running'),
                transfer.bytes_transfered)

    async def drop(self, transfer):
        with contextlib.suppress(Exception):
            # Cancelled while its file is being made, that file would only appear after we deleted it.
            for _ in range(20):
                if transfer.state.VALUE.name != 'DOWNLOADING' or os.path.exists(transfer.local_path):
                    break
                await asyncio.sleep(.05)
            await self._client.transfers.remove(transfer)


# ---------------------------------------------------------------- what it remembers

class Memory(dict):
    """The state file: when it last searched and logged in, what it searched for today, and what became of each track."""

    def __init__(self, path, now):
        super().__init__(search=0, login=0, pause=(0, 0), searches={}, tracks={})
        self._path = path
        try:
            with open(path, encoding='utf-8') as f:
                self.update(json.load(f))
        except FileNotFoundError:
            pass
        except (ValueError, TypeError):             # nobody knows how long ago it was, so be careful
            self.update(search=now, login=now)

    def save(self, **changes):
        """Next to the old one first, so that there is always a whole file."""
        self.update(changes)
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path + '.new', 'w', encoding='utf-8') as f:
            json.dump(self, f)
            f.flush()
            os.fsync(f.fileno())
        _patiently(os.replace, self._path + '.new', self._path)


def _patiently(do, *paths):
    """A virus scanner may hold on to a new file for a moment."""
    for _ in range(10):
        try:
            return do(*paths)
        except PermissionError:
            time.sleep(.05)
    return do(*paths)


@contextlib.contextmanager
def _alone(path):
    """DJ Helper can be open twice, but two of these would search twice as fast."""
    handle = _kernel.CreateMutexW(None, False, f'DJ Helper {zlib.crc32(os.path.normcase(os.path.abspath(path)).encode())}')
    taken = ctypes.get_last_error() == 183
    try:
        if taken:
            raise Problem('DJ Helper is already looking for tracks in another window.')
        yield
    finally:
        _kernel.CloseHandle(handle)


class Clock:
    """The only place that knows the time, so that the tests don't have to wait."""
    now = staticmethod(time.time)
    sleep = staticmethod(asyncio.sleep)


# ---------------------------------------------------------------- the work

class Finder:
    def __init__(self, state_file, login=load_login, network=Network, clock=Clock):
        self._file, self._login, self._network, self._clock = state_file, login, network, clock
        self._tracks, self._searched, self._finished = {}, set(), set()
        self._answers, self._checked = {}, {}       # kept while the app is open, so that you can stop and go on
        self._task, self._stopping, self._ended = None, False, threading.Event()
        self._ended.set()
        self._show('idle')

    def start(self, wanted, limit, folder, types=TYPES, share='', refuse=None):
        """wanted: dicts with path, search and seconds. folder: where good files go. share: a folder, or ''.
        refuse(result of the check): true when the file is no use, like one that a player can't play."""
        if not self._ended.is_set():
            return
        self._ended.clear()
        self._tracks = {w['path']: dict(path=w['path'], search=w['search'], state='waiting', text='', new='') for w in wanted}
        self._seconds = {w['path']: w.get('seconds') or 0 for w in wanted}
        self._limit, self._types, self._share, self._refuse = limit, types, share, refuse
        self._folder = os.path.abspath(folder)
        self._unfinished = os.path.join(self._folder, UNFINISHED)
        self._searched, self._finished = set(), set()       # paths
        self._tries = {path: dict(count=0, lossless=0, waited=0, failed=set(), taken_back=set()) for path in self._tracks}
        self._net, self._losses, self._online_since = None, 0, 0
        self._places = DOWNLOADS                    # free ones, one for each track
        self._busy, self._needed = set(), {}        # who was asked for something, and how many bytes are still to come
        self._task, self._stopping = None, False
        self._show('working')
        threading.Thread(target=lambda: asyncio.run(self._main()), daemon=True).start()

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
        done: how many tracks are finished, one way or the other"""
        state, text, until = self._shown
        tracks = [dict(t) for t in self._tracks.values()]
        return dict(state=state, text=text, until=until, total=len(tracks), searched=len(self._searched), done=len(self._finished),
                    found=sum(t['state'] == 'found' for t in tracks),
                    downloading=sum(t['state'] == 'downloading' for t in tracks), tracks=tracks)

    def _show(self, state, text='', until=0):
        self._shown = state, text, until

    async def _main(self):
        self._task = asyncio.current_task()
        _kernel.SetThreadExecutionState(0x80000001)     # the PC stays awake until this thread ends
        end = 'done', ''
        try:
            if self._stopping:
                raise asyncio.CancelledError
            with _alone(self._file):
                await self._all()
        except asyncio.CancelledError:
            end = 'stopped', ''
        except Problem as e:
            end = 'login' if isinstance(e, BadLogin) else 'problem', str(e)
        except OSError as e:
            end = 'problem', f'Could not save: {e.strerror}'
        except Exception as e:                      # its text could contain the login
            end = 'problem', f'Something went wrong ({type(e).__name__})'
        self._show(*end)
        self._ended.set()

    async def _all(self):
        self._memory = Memory(self._file, self._clock.now())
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
        try:
            async with asyncio.TaskGroup() as group:
                for path, track in self._tracks.items():
                    if path not in self._finished:
                        files = await self._search(track)
                        self._searched.add(path)
                        if files:
                            group.create_task(self._first_good(track, files))
        except ExceptionGroup as e:
            if self._stopping:
                raise asyncio.CancelledError from None
            raise min(e.exceptions, key=lambda e: (isinstance(e, Lost), not isinstance(e, Problem))) from None
        finally:
            for path, track in self._tracks.items():
                if path not in self._finished:
                    track.update(state='waiting', text='')
            await self._close()
            self._sweep()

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
                _patiently(os.remove, path)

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

    # ------------------------------------------------ one track

    async def _search(self, track):
        """-> the files that fit, the best one first. Without any there is nothing left to do for this track."""
        old = self._memory['tracks'].get(track['path'], {})
        if old.get('state') == 'found':
            if os.path.isfile(old['new']):
                return self._finish(track, **old)
            old = {}
        whole, seconds = track['search'], self._seconds[track['path']]
        texts = set()
        for line in (whole, shorter(whole)):
            text = _spaced(line).lower()
            if not text or text in texts:
                continue
            texts.add(text)
            files, again = await self._look(track, text, _words(line))
            if again:                               # nobody knows what it found, so don't guess
                clock = time.strftime('%H:%M', time.localtime(again))
                return self._finish(track, old.get('state', 'waiting'), f'Already searched for today. It can search again after {clock}.')
            good = [f for f in files if fits(f, line, whole, seconds, self._limit, self._types)]
            if good:
                return sorted(good, key=lambda f: order(f, seconds))
        self._result(track, 'not found', 'Nobody has a file that fits')

    async def _look(self, track, text, words):
        """-> files, and 0 or when this may be searched again, if the answers from before are gone"""
        before = self._memory['searches'].get(text)
        if before and abs(self._clock.now() - before['when']) < DAY:
            if text in self._answers or before['nothing']:
                return self._answers.get(text, []), 0
            return [], before['when'] + DAY
        await self._online()
        track.update(state='looking', text='Waiting for the next search')
        await self._hold(self._memory['search'], SEARCH_GAP)
        now = self._clock.now()
        recent = {t: s for t, s in self._memory['searches'].items() if abs(now - s['when']) < DAY}
        self._answers = {t: files for t, files in self._answers.items() if t in recent}
        # Saved before it is sent: if the app closes right now, the next start still knows about it.
        self._memory.save(search=now, searches={**recent, text: dict(when=now, nothing=False)})
        track.update(text='Searching')
        request = await self._net.search(text)
        try:
            await self._sleep(LISTEN)
        finally:                                    # also when stopped: this search can't be repeated today
            files = list({(f.user, f.path): f for f in self._net.answers(request) if words <= _words(f.path)}.values())
            if files:
                self._answers[text] = files
        if not files:
            self._memory['searches'][text]['nothing'] = True
            self._memory.save()
        return files, 0

    async def _first_good(self, track, files):
        tries = self._tries[track['path']]
        while True:
            checked = [(f, self._checked.get((f.user, f.path))) for f in files]     # also from before
            bad = [(f, r) for f, r in checked if r and not self._is_good(r)]
            skip, sizes = tries['failed'] | {(f.user, f.path) for f, _ in bad}, {f.size for f, _ in bad}
            left = [f for f in files if (f.user, f.path) not in skip]
            if tries['lossless'] >= ON_LOSSLESS:    # or a few fake WAVs would use up all tries
                left = [f for f in left if not is_lossless(f)] or left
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
                if self._is_good(r):
                    new = self._keep(path, file)
                    return self._result(track, 'found', r['claims'], new)
            finally:
                self._delete(path)
        unfit = sum(bool(self._refuse and self._honest(r)) for _, r in bad)
        text = [f'{n} {what}' for n, what in ((len(bad) - unfit, 'not good enough'), (unfit, "won't play on your player"),
                                              (len(tries['failed']), 'did not arrive')) if n]
        self._result(track, 'only fakes' if len(bad) > unfit else 'not found', ', '.join(text))

    def _honest(self, r):
        return r['verdict'] == q.OK and r['level'] >= self._limit

    def _is_good(self, r):
        return self._honest(r) and not (self._refuse and self._refuse(r))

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
                        tries.update(count=tries['count'] + 1, lossless=tries['lossless'] + is_lossless(file), waited=0)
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
                    if sum(map(is_lossless, seen)) >= PATIENT:      # or time runs out before anybody is asked for an MP3
                        file = next((f for f in free if not is_lossless(f)), file)
                    self._room(file.size)
                    seen.add(file)
                    self._busy.add(file.user)
                    path = os.path.join(self._unfinished, f'djhelper-{uuid.uuid4().hex}{_parts(file.path)[1]}')
                    asked[file] = path, None
                    asked[file] = path, await self._net.download(file, path)
                    last, due = now, now + NEXT
                track.update(state='downloading', text=f'Asked {len(asked)} people, waiting for the first to start'
                             if len(asked) > 1 else 'Waiting for the download to start')
                await self._sleep(.5)
        finally:
            await self._take_back(asked, list(asked), here)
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
        stem, ext = os.path.splitext(safe_name(file.path, max(20, min(120, 240 - len(self._folder)))))
        n = 1
        while True:
            new = os.path.join(self._folder, f'{stem} ({n}){ext}' if n > 1 else stem + ext)
            try:
                if not os.path.exists(new):
                    _patiently(os.rename, path, new)        # on Windows this never replaces a file
                    return new
            except FileExistsError:
                pass
            n += 1

    def _finish(self, track, state, text, new=''):
        track.update(state=state, text=text, new=new)
        self._finished.add(track['path'])

    def _result(self, track, state, text, new=''):
        self._memory['tracks'][track['path']] = dict(state=state, text=text, new=new)
        self._memory.save()                         # nothing waits in here, so only one is saved at a time
        self._finish(track, state, text, new)
