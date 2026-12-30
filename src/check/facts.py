"""What a file says about itself: its tags, its format and its length, and whether the sound stops too early.

Nothing here listens to the sound. That's realquality.py.
"""
import contextlib
import os
import re
import struct

import av

CUT = 3                     # seconds that have to be missing before a track counts as cut off
UNKNOWN = 0x7ef00000        # bytes. Programs that don't know the length yet write about this much or more


def tag(name, *places):
    """OGG and Opus keep their tags in the stream. One with unreadable letters is as good as none."""
    return next((v for tags in places for k, v in tags.items()
                 if k.lower() == name and v.strip() and not re.search('[\ud800-\udfff\ufffd]', v)), '')


def _parts(path):
    """What a WAV is made of: name, size, and the file at the place where that part begins. Decoding hides this."""
    with contextlib.suppress(OSError, struct.error), open(path, 'rb') as f:
        at = 12
        for _ in range(50):                     # an odd file has no end of them
            f.seek(at)
            name, size = struct.unpack('<4sI', f.read(8))
            yield name, size, f
            at += 8 + size + size % 2


def _extensible(path):
    """Whether a WAV has the "extensible" kind of header."""
    return next((f.read(2) == b'\xfe\xff' for name, _, f in _parts(path) if name == b'fmt '), False)


def _missing(path, a_second):
    """How many seconds of sound a WAV has less than it says. FFmpeg doesn't tell. a_second: bytes"""
    return next(((f.tell() + size - os.path.getsize(path)) / a_second for name, size, f in _parts(path)
                 if name == b'data' and size < UNKNOWN), 0)


def _end(path, start=0, a_second=0):
    """The second at which the sound ends, without decoding it. a_second: bytes, when the size counts too"""
    end = size = 0
    with contextlib.suppress(av.error.FFmpegError), av.open(path) as c:
        if start:
            c.seek(int(start * 1e6))
        for p in c.demux(c.streams.audio[0]):
            size += p.size
            if p.pts is not None and p.duration:
                end = max(end, float((p.pts + p.duration) * p.time_base))
    return max(end, size / a_second if a_second else 0)


def length(path, container, says, a_second):
    """-> how long the track should be, and at which second it stops when that is too early, otherwise 0"""
    if container == 'wav':
        missing = _missing(path, a_second) if a_second else 0
        return (says + missing, says) if missing > CUT and says + missing > 10 else (says, 0)
    if says * a_second >= UNKNOWN:
        return _end(path), 0
    if says <= 10 or says - _end(path, says - 5) <= CUT:
        return says, 0
    # Without a length in the file, FFmpeg guesses one from the size. Then all of that size is there
    end = _end(path, a_second=a_second if container in ('mp3', 'aac') else 0)
    return says, end if says - end > CUT else 0


def kind(path, container, cc, codec):
    """What players.problems wants to know."""
    kind, bits = 'This file type', 0
    if codec.startswith('pcm'):
        kind = {'wav': 'WAV', 'aiff': 'AIFF'}.get(container, kind)
        bits = 32 if codec.startswith('pcm_f') else int((re.findall(r'\d+', codec) or [8])[0])     # no number: A-law
    elif codec == 'opus':
        kind = 'Opus'
    elif container == 'ogg' or codec == 'vorbis':
        kind = 'OGG'
    elif codec.startswith('wma'):
        kind = 'WMA'
    elif codec in ('flac', 'alac'):
        kind, bits = {'flac': 'FLAC', 'alac': 'Apple Lossless'}[codec], cc.bits_per_raw_sample
    elif codec in ('mp3', 'aac'):
        kind = codec.upper()
    return kind, os.path.splitext(path)[1][1:].lower(), cc.sample_rate, bits, kind == 'WAV' and _extensible(path)
