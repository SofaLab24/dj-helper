"""Finds better versions of tracks on Soulseek, and new tracks that the owner types in: search, download, check, and take
the next one while it is a fake.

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
from collections import Counter, defaultdict, namedtuple
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from functools import partial

import names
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
LINGER = 5 * 60             # stays connected after a search by hand, or the download would wait for the next login
ROWS, TOGETHER = 30, 3      # versions on the screen, and how many seconds may be between two files of the same one
MOST, KEPT = 2000, 20       # files of one search by hand, and how many of those searches are kept for the day
VERSIONS = set('''remix remixed rmx rework edit live instrumental acapella acappella accapella cappella karaoke cover
    bootleg mashup flip dub vip'''.split())
MIXES = set('original extended mix version feat ft featuring'.split())     # these say little: the length tells them apart
SCENE = re.compile(r'-(?:WEB|VINYL|CD[RSM]?|PROMO)(?:-\w*)*$')
SIDE = re.compile(r'^\s*[A-H]\d{1,2}(?:[.)]\s*|\s+-\s+(?=.*\s-\s))')           # of a record: "A1. Title"
WORKING = 'waiting', 'looking', 'downloading', 'checking'       # states of something that isn't finished
UNFINISHED = 'DJ Helper unfinished'
OURS = re.compile(r'djhelper-[0-9a-f]{32}\.\w+')        # what a download is called in there

File = namedtuple('File', 'user path size kbps seconds free queue speed')     # one answer to a search
Version = namedtuple('Version', 'name seconds files')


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


def promises(file, limit, types):
    """Whether it says that it's good enough. Only the check knows if that's true."""
    ext = _parts(file.path)[1]
    return ext in types and file.size > 0 and not (ext == '.mp3' and file.kbps and file.kbps < limit)


def fits(file, line, whole, seconds, limit, types):
    """line: what was searched for. whole: the full name of the track, which says if it should be a remix."""
    stem = _parts(file.path)[0]
    name, title = _words(stem), _words(re.split(r'\s[-–—]\s', line, maxsplit=1)[-1])
    return (promises(file, limit, types)
            and title <= name and _words(line) <= _words(file.path)
            and not name & VERSIONS - _words(whole)
            and not (seconds and file.seconds and abs(file.seconds - seconds) > 5))


def is_lossless(file):
    return _parts(file.path)[1] in LOSSLESS


def order(file, seconds, mp3_first=False):
    """The best version first, then who is likely to send it soon."""
    away = abs(file.seconds - seconds) if seconds and file.seconds else 6
    return is_lossless(file) == mp3_first, not file.free, file.queue, away, -file.speed


def kind(file):
    ext = _parts(file.path)[1]
    if ext == '.mp3':
        return f'MP3 {min(file.kbps, 320)}' if file.kbps else 'MP3'
    return 'AIFF' if ext == '.aif' else ext[1:].upper()


def _readable(path):
    """The name of a file without track numbers, underscores and what else people put around it."""
    stem = _parts(path)[0]
    stem = re.sub(SCENE.pattern, '', stem, flags=0 if ' ' in stem else re.I)       # not from "Artist - Spider-Web"
    return names.search_name((SIDE.sub('', stem) or stem) + '.x')


def _artist(typed, found):
    """The words of the artist in what was typed. Only those may be missing in the name of a file, when a folder has them:
    in "Artist - Title\\Artist - Other.mp3" it's the title, so that's another track. found: words of all names"""
    parts = re.split(r'\s[-–—]\s', typed, maxsplit=1)
    if len(parts) > 1:
        return _words(parts[0])
    searched = _words(typed)
    first = Counter(frozenset(_words(name.split(' - ')[0]) & searched) for name, words in found if searched <= words and ' - ' in name)
    return first.most_common(1)[0][0] if first else None


def versions(files, typed):
    """Sorts the answers to a search by hand: every Version is the same recording, from all who have it. Most people first.
    Together are files of about the same length with the same words like "remix", unless their names say different things."""
    searched, line = _words(typed), [w for part in _spaced(typed).split() for w in _words(part)]
    found = [(f, name, _words(name)) for f in files for name in [_readable(f.path)]
             if _parts(f.path)[1] in q.AUDIO and f.size]
    artist = _artist(typed, [(name, words) for _, name, words in found])

    def fitting(words):
        missing = searched - words
        return not missing or missing != searched and (missing <= artist if artist is not None else missing == set(line[:len(missing)]))

    def extra(name):                                # "Joe" in "Title (Joe Remix)", without a label or a year in brackets
        less = re.sub(r'\([^()]*\)|\[[^\[\]]*\]', lambda m: m[0] if _words(m[0]) & (VERSIONS | {'mix'}) else ' ', name)
        return frozenset('remix' if w in ('rmx', 'remixed') else w for w in _words(less) - searched - MIXES)

    facts = [(f, name, frozenset(words), extra(name)) for f, name, words in found if fitting(words)]
    common = Counter((f.seconds, more) for f, _, _, more in facts)
    groups, near, called = [], defaultdict(list), defaultdict(set)      # group: seconds, extra words, files, names
    for f, name, words, more in sorted(facts, key=lambda x: (not x[0].seconds, -common[x[0].seconds, x[3]])):
        kinds = more & VERSIONS                     # the most common ones come first, so the others can join them
        if f.seconds:
            near_by = [g for s in range(f.seconds - TOGETHER, f.seconds + TOGETHER + 1) for g in near[kinds, s]
                       if more <= groups[g][1] or more >= groups[g][1]]
            group = min(near_by, key=lambda g: abs(groups[g][0] - f.seconds), default=None)
        else:                                       # without a length only the name is left, and it has to be clear
            group = next(iter(called[words])) if len(called[words]) == 1 else near[words, 0][0] if near[words, 0] else None
        if group is None:
            group = len(groups)
            groups.append((f.seconds, more, [], []))
            near[kinds if f.seconds else words, f.seconds].append(group)
        if f.seconds:
            called[words].add(group)
        groups[group][2].append(f)
        groups[group][3].append(name)

    def best(names):
        same, exact = Counter(n.casefold() for n in names), Counter(names)
        return max(exact, key=lambda n: (searched <= _words(n), same[n.casefold()], ' - ' in n, not (n.islower() or n.isupper()), len(extra(n)), exact[n], n))
    return sorted((Version(best(names), seconds, files) for seconds, _, files, names in groups),
                  key=lambda v: (-len({f.user for f in v.files}), v.name, v.seconds))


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
        _write(self._path, self)


class Answers(dict):
    """What searches by hand found today: text -> when and files. Nobody may send them again for a day, so without this the
    owner would wait until tomorrow after closing the app."""

    def __init__(self, path, now):
        super().__init__()
        self._path = path
        with contextlib.suppress(OSError, ValueError, TypeError, KeyError, AttributeError):     # damaged: they are gone
            with open(path, encoding='utf-8') as f:
                was = json.load(f)
            self.update({text: dict(when=a['when'], files=[self._file(f) for f in a['files']])
                         for text, a in was.items() if abs(now - a['when']) < DAY})

    @staticmethod
    def _file(f):
        if not all(map(isinstance, f, (str, str, *[int] * 6))):
            raise ValueError
        return File(*f)

    def keep(self, text, when, files):
        self.pop(text, None)
        self[text] = dict(when=when, files=files)
        for old in [t for t, a in self.items() if abs(when - a['when']) >= DAY] + list(self)[:-KEPT]:
            self.pop(old, None)
        with contextlib.suppress(OSError):          # then they are only there until the app closes
            _write(self._path, self)


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.new', 'w', encoding='utf-8') as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    _patiently(os.replace, path + '.new', path)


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

def _no_use(refuse, r):
    """For a track that already sounds like a 320."""
    return q.bars(r) != '3' or refuse and refuse(r)


class Finder:
    """Three kinds of work share one connection: better versions of tracks, searches by hand, and downloads of what those
    found. All of it can be added while it runs."""

    def __init__(self, state_file, login=load_login, network=Network, clock=Clock):
        self._file, self._login, self._network, self._clock = state_file, login, network, clock
        self._tracks, self._searched, self._finished, self._hunting = {}, set(), set(), False   # the better versions
        self._typed, self._good_enough = {}, (320, TYPES)       # the searches by hand, the newest is the last one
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

    def start(self, wanted, limit, folder, types=TYPES, share='', refuse=None, mp3_first=False):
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
        key = _spaced(text).lower()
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
        s = self._typed.get(_spaced(text).lower())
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
                rows.append(dict(row, kind=kind((good or files)[0]), kbps=(good or files)[0].kbps, people=len({f.user for f in good or files})))
            else:
                worse += 1
                rest += files
        rows = [r for i, r in enumerate(sorted(rows, key=lambda r: -r['people'])) if i < ROWS or r['state']]
        if s['state'] == 'waiting' and self._memory:
            line = [t['key'] for t in self._waiting()]
            wait = max(self._left(self._memory['search'], SEARCH_GAP), 0 if self._net else self._left(self._memory['login'], LOGIN_GAP))
            wait = round(wait + SEARCH_GAP * (line.index(s['key']) if s['key'] in line else 0))
        mp3 = [f for f in rest if _parts(f.path)[1] == '.mp3']      # of those only the best one is worth a word
        kinds = sorted({kind(f) for f in rest if f not in mp3}) + [kind(f) for f in sorted(mp3, key=lambda f: -f.kbps)[:1]]
        return dict(text=s['typed'], state=s['state'], note=s['text'] if s['state'] == 'again' else '', wait=wait, versions=rows, worse=worse, kinds=kinds)

    def _best_first(self, row, files):
        """Without those that aren't good enough."""
        limit, types = self._good_enough
        return sorted((f for f in files if promises(f, limit, types)),
                      key=lambda f: (not is_lossless(f), 0 if is_lossless(f) else -f.kbps, order(f, row['seconds'])))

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
            with _alone(self._file):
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
            _, again = await self._look(s, key, _words(s['typed']), by_hand=True)
        finally:                                    # also when it was stopped in the middle
            sent = self._memory['searches'].get(key)
            if sent and self._answers.get(key) and self._kept.get(key, {}).get('when') != sent['when']:
                self._answers[key] = [f for f in self._answers[key] if _parts(f.path)[1] in q.AUDIO][:MOST]      # no pictures
                self._kept.keep(key, sent['when'], self._answers[key])
        if again:
            s.update(state='again', text=time.strftime('%H:%M', time.localtime(again)))
            return
        found = []
        for v in versions(self._answers.get(key, []), s['typed']):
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
        types = [t for t in self._types if t in LOSSLESS or track['path'] not in self._lossless]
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
            good = [f for f in files if fits(f, line, whole, seconds, self._limit, types)]
            if good:
                return sorted(good, key=lambda f: order(f, seconds, self._mp3_first))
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
                files = list({(f.user, f.path): f for f in self._net.answers(request) if words <= _words(f.path)}.values())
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
        if track['path'] in self._tracks:           # and not a version of a search by hand
            self._finished.add(track['path'])

    def _result(self, track, state, text, new=''):
        self._memory['tracks'][track['path']] = dict(state=state, text=text, new=new)
        self._memory.save()                         # nothing waits in here, so only one is saved at a time
        self._finish(track, state, text, new)
