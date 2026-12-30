"""Small things around files that several parts need."""
import contextlib
import json
import os
import stat
import time


def stamp(path):
    """The size of a file and when it was changed last. None when it is gone."""
    try:
        s = os.stat(path)
    except OSError:
        return None
    return [s.st_size, s.st_mtime_ns] if stat.S_ISREG(s.st_mode) else None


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


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(path, **changes):
    """None takes one away."""
    changed = {k: v for k, v in {**load(path), **changes}.items() if v is not None}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(changed, f)
