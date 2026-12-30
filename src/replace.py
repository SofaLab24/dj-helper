"""Puts a new file in the place of an old one. This is the only code that changes music files.

The new sound is written into the existing file. rekordbox stores the path and the Windows file ID of a track,
and both stay the same that way. A file that is moved there instead would get another ID.
"""
import contextlib
import ctypes
import msvcrt
import os
from ctypes import wintypes

import av
import numpy as np

import realquality as q
from soulseek import _patiently

RATE = 11025                # enough to compare, and quick
WINDOW, AROUND = 10 * RATE, RATE // 5       # what is compared, and how far around the expected place
LONGEST = 20 * 60 * RATE    # of a mix only the first 20 minutes, or it would take gigabytes of memory
BLOCK = 1 << 20

_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel.CreateFileW.restype = wintypes.HANDLE


class HalfWritten(Exception):
    """The old file could not be put back. The text says where the copy of it is."""


# ---------------------------------------------------------------- is it the same recording?

def _sound(path):
    got, n, to_mono = [], 0, av.AudioResampler('flt', 'mono', RATE)
    with av.open(path) as c:
        for frame in q._frames(c, c.streams.audio[0]):
            frame.pts = None
            for f in to_mono.resample(frame):
                got.append(f.to_ndarray()[0])
                n += len(got[-1])
            if n >= LONGEST:
                break
    return np.concatenate(got)


def _shift(a, b):
    """-> how many samples later b is where they fit best, and how well they fit there, up to 1"""
    n = 2 ** int(np.ceil(np.log2(len(a) + len(b))))
    x = np.abs(np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n))
    k = int(np.argmax(x))
    return k if k < n // 2 else k - n, float(x[k] / np.sqrt((a ** 2).sum() * (b ** 2).sum() + 1e-9))


def compare(old, new):
    """-> how many milliseconds later the new one starts, or None when it isn't the same recording for sure.
    Every part that can be compared has to fit, so an edit that only begins the same doesn't pass."""
    a, b = _sound(old), _sound(new)
    whole = _shift(a, b)[0]
    same = 0
    for at in (.1, .3, .5, .7, .9):
        i = int(at * len(a))
        part, start = a[i:i + WINDOW], i + whole - AROUND
        if len(part) < WINDOW or start < 0 or start + WINDOW + 2 * AROUND > len(b) or np.abs(part).max() < .003:
            continue                                # outside one of them, or silence. That proves nothing
        away, fit = _shift(part, b[start:start + WINDOW + 2 * AROUND])
        if fit < .7 or abs(away - AROUND) > .005 * RATE:
            return None
        same += 1
    return whole / RATE * 1000 if same >= 3 else None


# ---------------------------------------------------------------- the files

def _alone(path):
    """Opens it for reading and writing, only when no other program has it open. Not buffered, so that nothing
    is left to be written after a mistake."""
    handle = _kernel.CreateFileW(path, 0xC0000000, 0, None, 3, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        code = ctypes.get_last_error()
        raise OSError(0, ctypes.FormatError(code), path, code)
    return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY), 'r+b', buffering=0)


def _pour(source, target):
    """Everything from one open file into another one, and then reads both again to be sure."""
    source.seek(0)
    target.seek(0)
    while block := source.read(BLOCK):
        while block:
            block = block[target.write(block):]
    target.truncate()
    os.fsync(target.fileno())
    source.seek(0)
    target.seek(0)
    while True:
        block = source.read(BLOCK)
        if block != target.read(BLOCK):
            raise OSError(0, 'The copy is not the same')
        if not block:
            return


def put(source, path, copy_to):
    """Moves source into path, and what was in path to copy_to. After an error everything is as it was."""
    with open(source, 'rb', buffering=0) as new, _patiently(_alone, path) as file:
        os.makedirs(os.path.dirname(copy_to), exist_ok=True)
        with open(copy_to, 'x+b', buffering=0) as copy:     # x: never over another file
            try:
                _pour(file, copy)
                _overwrite(file, new, copy)
            except HalfWritten:
                raise
            except BaseException:
                copy.close()
                with contextlib.suppress(OSError):
                    _patiently(os.remove, copy_to)
                raise
    with contextlib.suppress(OSError):              # still open somewhere: then it just stays there too
        _patiently(os.remove, source)


def _overwrite(file, new, copy):
    size = os.fstat(file.fileno()).st_size
    try:
        # As large as it has to be first: on a full disk this fails while all of the old sound is still there.
        file.truncate(max(size, os.fstat(new.fileno()).st_size))
    except OSError:
        file.truncate(size)
        raise
    try:
        _pour(new, file)
    except BaseException as e:
        try:
            _pour(copy, file)
        except BaseException:
            raise HalfWritten(f'This went wrong and your old file could not be put back. A copy of it is at {copy.name}') from e
        raise
