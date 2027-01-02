"""Turns tracks into other files, an MP3 320 or an AIFF, in processes of their own. Originals are only ever read."""
import contextlib
import ctypes
import errno
import multiprocessing
import os
import re
import shutil
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from ctypes import wintypes

import av
import mutagen
from mutagen import id3
from mutagen.aiff import AIFF
from mutagen.mp3 import MP3

import files
from check import facts, players
from check import realquality as q

LOOK = .2                   # seconds until it looks again if one of several isn't wanted anymore
SPARE = 20 * 2 ** 20        # bytes that stay free on the disk
WRONG = 'TLEN', 'MLLT', 'TSIZ', 'TFLT', 'TSSE', 'ASPI', 'SEEK', 'AENC'      # tags about the old file, not about the track
TAGS = dict(title=id3.TIT2, artist=id3.TPE1, album=id3.TALB, album_artist=id3.TPE2, genre=id3.TCON, track=id3.TRCK, disc=id3.TPOS,
            label=id3.TPUB, publisher=id3.TPUB, organization=id3.TPUB, initialkey=id3.TKEY, key=id3.TKEY, bpm=id3.TBPM)

_kernel = ctypes.WinDLL('kernel32')
_kernel.GetCurrentProcess.restype = wintypes.HANDLE
_kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class NoSpace(Exception):
    def __init__(self, need, free):
        self.need, self.free = need, free


# ---------------------------------------------------------------- one track, in a process of its own

_stop, _off, _place = None, (), {}        # _off: for each file whether it isn't wanted anymore, at its _place


def _begin(stop, off=(), place=None):
    global _stop, _off, _place
    _stop, _off, _place = stop, off, place or {}
    _kernel.SetPriorityClass(_kernel.GetCurrentProcess(), 0x4000)       # below normal, so DJ software comes first


def _about(path, container):
    """-> kind, ending, rate, bits (0 when it isn't lossless), and whether a WAV was saved oddly"""
    cc = container.streams.audio[0].codec_context
    return facts.kind(path, container.format.name, cc, cc.name.replace('float', ''))


def rate_for(rate):
    """44.1 or 48 kHz, whichever fits better."""
    return rate if rate in (44100, 48000) else 48000 if rate % 8000 == 0 else 44100


def _sound(source, target, small):
    """-> how many seconds of sound there are"""
    with av.open(source) as i:
        s = i.streams.audio[0]
        cc = s.codec_context
        rate, bits = _about(source, i)[2:4]
        layout, seconds = 'mono' if cc.channels == 1 else 'stereo', 0
        codec, form, how = ('libmp3lame', 'fltp', 'mp3') if small else ('pcm_s24be', 's32', 'aiff') if bits > 16 else ('pcm_s16be', 's16', 'aiff')
        with av.open(target, 'w', format=how, options={'id3v2_version': '0'} if small else {}) as o:
            out = o.add_stream(codec, rate=rate_for(rate), layout=layout)
            if small:
                out.codec_context.bit_rate = 320000

            def frames():
                nonlocal seconds
                for frame in q._frames(i, s):
                    if _stop and _stop.is_set() or target in _place and _off[_place[target]]:
                        raise InterruptedError
                    seconds += frame.samples / frame.sample_rate
                    yield frame
            for f in q.resampled(frames(), form, layout, rate_for(rate)):
                o.mux(out.encode(f))
            o.mux(out.encode(None))
        return seconds


def _tags(source):
    """What the file says about the track, as ID3."""
    try:
        was = mutagen.File(source)
    except Exception:                               # damaged, but FFmpeg may still read some of it
        was = None
    if was is not None and isinstance(was.tags, id3.ID3) and was.tags:
        return [f for f in was.tags.values() if f.FrameID not in WRONG]
    found, cover = {}, []
    with av.open(source) as i:
        for part in (i, *i.streams.audio):
            for name, text in part.metadata.items():
                if text.strip() and not re.search('[\ud800-\udfff\ufffd]', text):       # without broken letters
                    found.setdefault(name.lower(), text.strip())
        picture = next(iter(i.streams.video), None)
        if picture:
            cover = [bytes(p) for p in i.demux(picture) if p.size][:1]
    if was is not None and was.tags and was.tags.get('tmpo'):        # the BPM of an M4A. FFmpeg leaves it out
        found.setdefault('bpm', str(was.tags['tmpo'][0]))
    tags = {TAGS[n]: TAGS[n](encoding=3, text=found[n]) for n in reversed(TAGS) if n in found}
    year = re.match(r'\d{4}', found.get('date', ''))
    return [*tags.values(), *([id3.TDRC(encoding=3, text=year[0])] if year else []),
            *([id3.COMM(encoding=3, lang='eng', desc='', text=found['comment'])] if 'comment' in found else []),
            *(id3.APIC(encoding=3, mime='image/png' if c.startswith(b'\x89PNG') else 'image/jpeg', type=3, desc='', data=c) for c in cover)]


def _check(source, target, name, seconds):
    """Reads all of the new file again."""
    with av.open(target) as c:
        s = c.streams.audio[0]
        if players.problems(*_about(name, c)):
            raise ValueError("the result doesn't play everywhere")
        if abs(sum(f.samples / f.sample_rate for f in c.decode(s)) - seconds) > .1 or not seconds:
            raise ValueError('the length is different')


def one(source, target, small):
    """target only gets its name when it's complete. Until then it has .part at the end.
    -> what went wrong: '', 'broken', 'full' or 'stopped'"""
    part = target + '.part'
    try:
        av.logging.set_level(av.logging.PANIC)
        seconds = _sound(source, part, small)
        new = (MP3 if small else AIFF)(part)
        if new.tags is None:
            new.add_tags()
        for f in _tags(source):
            new.tags.add(f)
        new.tags.update_to_v23()
        new.save(v2_version=3)                      # older CDJs don't read v2.4
        _check(source, part, target, seconds)
        with open(part, 'r+b') as f:
            os.fsync(f.fileno())
        return ''
    except Exception as e:
        with contextlib.suppress(OSError):          # what this has just made, and nobody else has seen
            os.remove(part)
        full = getattr(e, 'errno', 0) == errno.ENOSPC or shutil.disk_usage(os.path.dirname(target)).free < 2 ** 20
        return 'stopped' if isinstance(e, InterruptedError) else 'full' if full else 'broken'


def several(jobs, stop, heard, dropped=None):
    """jobs: {name: what one() wants}. heard(name, what it says) comes as soon as one is finished. Those that were still in the
    middle after stop, or when the disk is full, aren't heard of. dropped(name): true when only this one isn't wanted anymore. Then it ends with 'stopped'"""
    left = dict(jobs)
    off, place = (multiprocessing.RawArray('b', len(jobs)), {job[1] + '.part': i for i, job in enumerate(jobs.values())}) if dropped and jobs else ((), {})

    def tell():
        for i, name in enumerate(jobs if dropped else ()):
            off[i] = dropped(name)

    def run(names, workers):
        tell()                                      # some may be stopped before it begins
        with ProcessPoolExecutor(workers, initializer=_begin, initargs=(stop, off, place)) as pool:
            waits = asked = {pool.submit(one, *jobs[n]): n for n in names}
            while waits:
                done, waits = wait(waits, LOOK if dropped else None, FIRST_COMPLETED)
                tell()
                for f in [f for f in asked if f in done]:      # in the order they were asked for
                    why = f.result()
                    del left[asked[f]]
                    heard(asked[f], why)
                    if stop.is_set() or why == 'full':
                        return pool.shutdown(cancel_futures=True)
    try:
        if jobs:
            run(jobs, min(q.WORKERS, len(jobs)))
    except BrokenProcessPool:                       # a damaged file crashed it: the others one by one
        for name in list(left):
            if stop.is_set():
                break
            try:
                run([name], 1)
            except BrokenProcessPool:
                heard(name, 'broken')


def many(sources, home, stop, heard, dropped=None):
    """Single tracks, side by side, directly in home. sources: {path: whether it becomes an MP3 320, otherwise an AIFF}.
    heard(path, the new file, what went wrong) comes as soon as one is ready. dropped(path): like in several()"""
    os.makedirs(home, exist_ok=True)
    taken, jobs = {n.lower() for n in os.listdir(home)}, {}
    for path, small in sources.items():
        new = new_name(path, home, '.mp3' if small else '.aiff', taken)
        jobs[path] = path, os.path.join(home, new), small
    left = {path: job[1] for path, job in jobs.items()}

    def named(path, why):
        new = left[path]
        if not why:
            files.patiently(os.rename, new + '.part', new)
            del left[path]
        heard(path, new, why)
    try:
        several(jobs, stop, named, dropped)
    finally:
        for new in left.values():                   # what this has just made, and nobody else has seen
            with contextlib.suppress(OSError):
                os.remove(new + '.part')


def lossless(r):
    return r['claims'].endswith(' lossless')


def into(r, small):
    """What a good file from Soulseek has to become: '.mp3', '.aiff', or '' when it stays as it is. In the end there are only MP3s, and
    AIFFs that play everywhere. r: the result of the check"""
    if small or not lossless(r):
        return '.mp3' if lossless(r) else ''
    return '.aiff' if not r['claims'].startswith('AIF') or players.refused(r, '', False) else ''


def alone(source, target, small, stop):
    """One file. target is only there when it worked. -> what went wrong, like in one()"""
    said = {}
    several({target: (source, target, small)}, stop, said.__setitem__)
    why = said.get(target, 'stopped')
    if not why:
        files.patiently(os.rename, target + '.part', target)
    return why


def new_name(path, folder, ending, taken):
    """For a converted file. It's taken from now on."""
    stem = files.clean(os.path.splitext(os.path.basename(path))[0], max(20, 220 - len(folder))) or 'Track'
    new = files.free(stem, ending, lambda n: n.lower() in taken or n.lower() + '.part' in taken)
    taken.add(new.lower())
    return new


def check_space(need, folder):
    """need: bytes of the converted files. The folder is there afterwards."""
    os.makedirs(folder, exist_ok=True)
    free, need = shutil.disk_usage(folder).free, int(need * 1.02) + SPARE
    if need > free:
        raise NoSpace(need, free)


def will_take(r, small):
    """About how many bytes the converted track has."""
    a_second = 40000 if small else rate_for(r['rate']) * min(2, r['channels']) * (3 if r['bits'] > 16 else 2)
    return int(r['seconds'] * a_second)
