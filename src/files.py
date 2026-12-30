"""Small things around files that several parts need."""
import contextlib
import errno
import json
import os
import stat
import threading
import time

_saving = threading.Lock()


def stamp(path):
    """The size of a file and when it was changed last. None when it is gone."""
    try:
        s = os.stat(path)
    except OSError:
        return None
    return [s.st_size, s.st_mtime_ns] if stat.S_ISREG(s.st_mode) else None


def size(stamp):
    return stamp[0] if stamp else 0


def same(a, b):
    """Whether it's the same path."""
    return os.path.normcase(a) == os.path.normcase(b)


def patiently(do, *paths):
    """A virus scanner may hold on to a new file for a moment."""
    for _ in range(10):
        with contextlib.suppress(PermissionError):
            return do(*paths)
        time.sleep(.05)
    return do(*paths)


def write(path, text):
    """In one step, so there is never half a file. Makes the folder too."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.new', 'w', encoding='utf-8', newline='') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    patiently(os.replace, path + '.new', path)


def _read(path):
    """A missing or damaged file counts as empty. OSError when it is there but can't be read."""
    try:
        with patiently(lambda: open(path, encoding='utf-8')) as f:
            found = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def load(path):
    try:
        return _read(path)
    except OSError:
        return {}


def save(path, **changes):
    """None takes one away. OSError when it can't, and then the file is as it was."""
    with _saving:
        write(path, json.dumps({k: v for k, v in {**_read(path), **changes}.items() if v is not None}))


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
