"""Small things around files that several parts need."""
import contextlib
import ctypes
import errno
import json
import os
import re
import stat
import threading
import time
import zlib
from ctypes import wintypes

_saving = threading.Lock()

_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel.CreateMutexW.restype = wintypes.HANDLE
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel.CreateFileW.restype = wintypes.HANDLE


def stamp(path):
    """The size of a file and when it was changed last. None when it is gone."""
    try:
        s = os.stat(path)
    except OSError:
        return None
    return [s.st_size, s.st_mtime_ns] if stat.S_ISREG(s.st_mode) else None


def followed(then, path):
    """then: the stamp of a file before it was moved to this path. -> its stamp now, or the old one when it had changed before the move, so that
    it still counts as changed. Some drives only know every second second."""
    now = stamp(path)
    return now if then and now and then[0] == now[0] and abs(then[1] - now[1]) <= 2e9 else then


def identity(path):
    """What is the same for every path that leads to this file, also through a link. None when it is gone, or the drive doesn't say."""
    try:
        s = os.stat(path)
    except OSError:
        return None
    return (s.st_dev, s.st_ino) if s.st_ino else None


def size(stamp):
    return stamp[0] if stamp else 0


def same(a, b):
    """Whether it's the same path."""
    return os.path.normcase(a) == os.path.normcase(b)


def clean(name, length=255):
    """A name that Windows accepts. It counts an emoji as two letters."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', name).strip(' .')
    return name.encode('utf-16-le', 'ignore')[:2 * length].decode('utf-16-le', 'ignore').strip(' .')


def free(stem, end, taken):
    """The first name that isn't taken: as it is, or with a number."""
    name, n = stem + end, 2
    while taken(name):
        name, n = f'{stem} ({n}){end}' if end.startswith('.') else f'{stem}{end} ({n})', n + 1
    return name


def patiently(do, *paths):
    """A virus scanner may hold on to a new file for a moment."""
    for _ in range(10):
        with contextlib.suppress(PermissionError):
            return do(*paths)
        time.sleep(.05)
    return do(*paths)


def used(path):
    """Whether another program has this file open. True too when nobody can tell."""
    handle = _kernel.CreateFileW(path, 0x80000000, 0, None, 3, 0, None)     # to read, without sharing it, and only when it's there
    if handle == wintypes.HANDLE(-1).value:
        return True
    _kernel.CloseHandle(handle)
    return False


def _first(name):
    """-> the handle, or None when somebody else has it. Nobody owns it, so another thread may close it."""
    handle = _kernel.CreateMutexW(None, False, name)
    if handle and ctypes.get_last_error() == 183:       # it was there already
        _kernel.CloseHandle(handle)
        return None
    return handle                                       # None too when the other window runs as administrator


@contextlib.contextmanager
def alone(path, wait=0):
    """For all windows of DJ Helper on this PC. path: the file that it's about. -> whether nobody else is in here. wait: for that many seconds at most"""
    name = f'DJ Helper {zlib.crc32(os.path.normcase(os.path.abspath(path)).encode())}'
    until = time.monotonic() + wait
    while not (handle := _first(name)) and time.monotonic() < until:
        time.sleep(.02)
    try:
        yield bool(handle)
    finally:
        if handle:
            _kernel.CloseHandle(handle)


def write(path, text):
    """In one step, so there is never half a file. Makes the folder too."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.new', 'w', encoding='utf-8', newline='') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    patiently(os.replace, path + '.new', path)


def read(path):
    """A missing or damaged file counts as empty. OSError when it is there but can't be read."""
    try:
        with patiently(lambda: open(path, encoding='utf-8')) as f:
            found = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def load(path):
    try:
        return read(path)
    except OSError:
        return {}


def save(path, **changes):
    """None takes one away. OSError when it can't, and then the file is as it was."""
    with _saving, alone(path, 2):       # a window that hangs doesn't stop the owner from saving
        write(path, json.dumps({k: v for k, v in {**read(path), **changes}.items() if v is not None}))


def went_wrong(e):
    """Why a file could not be replaced, for the screen."""
    if e.winerror in (32, 33):
        return 'Another program uses it. Close the track there and try again'
    if e.errno == errno.ENOSPC:
        return 'The disk is full, so nothing was changed'
    if isinstance(e, FileNotFoundError):
        return f'This file is gone: {e.filename}'
    if isinstance(e, PermissionError):
        return "Windows doesn't let DJ Helper put a file into this folder"
    return f'Nothing was changed: {e.strerror}'
