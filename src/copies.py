"""Makes a copy of a playlist for one export, smaller or for an older player, and throws it away again.

This is the only code that deletes finished music files, and only those that it converted itself: listed in its memory of that copy,
directly in the folder of that copy, and only while the original is there. See Copies._remove. Originals are only ever read.
"""
import contextlib
import ctypes
import errno
import json
import multiprocessing
import os
import re
import shutil
import threading
import time
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from ctypes import wintypes

import av
import mutagen
from mutagen import id3
from mutagen.aiff import AIFF
from mutagen.mp3 import MP3

import players
import realquality as q

SMALL, ANY = 'MP3 320', 'every CDJ and XDJ'         # the kinds of copies. The others are called like the player
SPARE = 20 * 2 ** 20        # bytes that stay free on the disk
WRONG = 'TLEN', 'MLLT', 'TSIZ', 'TFLT', 'TSSE', 'ASPI', 'SEEK', 'AENC'      # tags about the old file, not about the track
TAGS = dict(title=id3.TIT2, artist=id3.TPE1, album=id3.TALB, album_artist=id3.TPE2, genre=id3.TCON, track=id3.TRCK, disc=id3.TPOS,
            label=id3.TPUB, publisher=id3.TPUB, organization=id3.TPUB, initialkey=id3.TKEY, key=id3.TKEY, bpm=id3.TBPM)

_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel.CreateMutexW.restype = _kernel.GetCurrentProcess.restype = wintypes.HANDLE
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class Problem(Exception):
    """Why a copy can't be made, for the screen."""


class NoSpace(Exception):
    def __init__(self, need, free):
        self.need, self.free = need, free


# ---------------------------------------------------------------- one track, in a process of its own

_stop = None


def _begin(stop):
    global _stop
    _stop = stop
    _kernel.SetPriorityClass(_kernel.GetCurrentProcess(), 0x4000)       # below normal, so DJ software comes first


def _about(path, container):
    """-> kind, ending, rate, bits (0 when it isn't lossless), and whether a WAV was saved oddly"""
    cc = container.streams.audio[0].codec_context
    return q._facts(path, container.format.name, cc, cc.name.replace('float', ''))


def _rate(rate):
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
            out = o.add_stream(codec, rate=_rate(rate), layout=layout)
            if small:
                out.codec_context.bit_rate = 320000
            to = av.AudioResampler(form, layout, _rate(rate))
            for frame in q._frames(i, s):
                if _stop and _stop.is_set():
                    raise InterruptedError
                seconds += frame.samples / frame.sample_rate
                frame.pts = None                    # damaged bits leave gaps, and the times would keep them
                for f in to.resample(frame):
                    o.mux(out.encode(f))
            for f in to.resample(None):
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


def convert(source, target, small):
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


def _several(jobs, stop, heard):
    """jobs: {name: what convert() wants}. heard(name, what it says) comes as soon as one is finished. Those that were still in the
    middle after stop, or when the disk is full, aren't heard of."""
    left = dict(jobs)

    def run(names, workers):
        with ProcessPoolExecutor(workers, initializer=_begin, initargs=(stop,)) as pool:
            for f in as_completed(asked := {pool.submit(convert, *jobs[n]): n for n in names}):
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


def many(sources, home, stop, heard):
    """Single tracks, side by side, directly in home. sources: {path: whether it becomes an MP3 320, otherwise an AIFF}.
    heard(path, the new file, what went wrong) comes as soon as one is ready"""
    os.makedirs(home, exist_ok=True)
    taken, jobs = {n.lower() for n in os.listdir(home)}, {}
    for path, small in sources.items():
        new = _new_name(path, home, '.mp3' if small else '.aiff', taken)
        jobs[path] = path, os.path.join(home, new), small
    left = {path: job[1] for path, job in jobs.items()}

    def named(path, why):
        new = left[path]
        if not why:
            _patiently(os.rename, new + '.part', new)
            del left[path]
        heard(path, new, why)
    try:
        _several(jobs, stop, named)
    finally:
        for new in left.values():                   # what this has just made, and nobody else has seen
            with contextlib.suppress(OSError):
                os.remove(new + '.part')


def _new_name(path, folder, ending, taken):
    """For a converted file. It's taken from now on."""
    stem = _clean(os.path.splitext(os.path.basename(path))[0], max(20, 220 - len(folder))) or 'Track'
    new = _free(stem, ending, lambda n: n.lower() in taken or n.lower() + '.part' in taken)
    taken.add(new.lower())
    return new


def check_space(need, folder):
    """need: bytes of the converted files. The folder is there afterwards."""
    os.makedirs(folder, exist_ok=True)
    free, need = shutil.disk_usage(folder).free, int(need * 1.02) + SPARE
    if need > free:
        raise NoSpace(need, free)


# ---------------------------------------------------------------- what is planned

def will_take(r, small):
    """About how many bytes the converted track has."""
    a_second = 40000 if small else _rate(r['rate']) * min(2, r['channels']) * (3 if r['bits'] > 16 else 2)
    return int(r['seconds'] * a_second)


def _clean(name, length=255):
    """A name that Windows accepts. It counts an emoji as two letters."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', name).strip(' .')
    return name.encode('utf-16-le', 'ignore')[:2 * length].decode('utf-16-le', 'ignore').strip(' .')


def _fine(name):
    """Only a name, without any way out of the folder."""
    return isinstance(name, str) and name != '' and name == _clean(name)


def _files(found, ending):
    """What the memory says about files, without anything that can't be from us."""
    return {name: [was[0], was[1], was[2]] for name, was in (found.items() if isinstance(found, dict) else ())
            if _fine(name) and name.endswith(ending) and isinstance(was, list) and len(was) == 3 and isinstance(was[0], str)}


def _stamp(path):
    with contextlib.suppress(OSError):
        s = os.stat(path)
        if os.path.isfile(path):
            return [s.st_size, s.st_mtime_ns]


def _patiently(do, *paths):
    """A virus scanner may hold on to a new file for a moment."""
    for _ in range(10):
        with contextlib.suppress(PermissionError):
            return do(*paths)
        time.sleep(.05)
    return do(*paths)


def _write(path, text):
    """In one step, so there is never half a file."""
    with open(path + '.new', 'w', encoding='utf-8', newline='') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    _patiently(os.replace, path + '.new', path)


_one_at_a_time = threading.RLock()                  # changes of the memory


class Copies:
    """memory: the file that remembers them. home: the folder that has a folder for each copy.

    In the memory, each copy has: playlist (its ID), name, kind, folder (only its name), when, deleted,
    files {name of the converted file: [original, size and time of the original]}, and plan, which is the same for
    those that are being made. A deleted copy stays in there as long as rekordbox still knows its tracks.
    music: whether it's in home. Without that it's from when they were all in before, and stays there until it's deleted, because
    rekordbox may know its tracks by that path."""

    def __init__(self, memory, home, before=''):
        self._memory, self._home, self._before = memory, home, before or home

    # ------------------------------------------------ the memory

    def _read(self):
        try:
            with open(self._memory, encoding='utf-8') as f:
                found = json.load(f)['copies']
            return [self._entry(c) for c in found if isinstance(c, dict) and _fine(c.get('folder'))]
        except (OSError, ValueError, KeyError, TypeError):      # nothing there yet, or damaged
            return []

    @staticmethod
    def _entry(c):
        ending = '.mp3' if c.get('kind') == SMALL else ('.aiff', '.mp3')
        when = c.get('when')
        return dict(playlist=str(c.get('playlist')), name=str(c.get('name')), kind=str(c.get('kind')), folder=c['folder'],
                    when=when if isinstance(when, (int, float)) else 0, deleted=bool(c.get('deleted')), asks=bool(c.get('asks')),
                    music=bool(c.get('music')),
                    files=_files(c.get('files'), ending), plan=_files(c.get('plan'), ending))

    def _save(self, copies):
        os.makedirs(os.path.dirname(self._memory), exist_ok=True)
        _write(self._memory, json.dumps(dict(copies=copies)))

    def _keep(self, copy):
        """Writes down this one, and leaves the others."""
        others = [c for c in self._read() if c['folder'].lower() != copy['folder'].lower()]
        self._save([*others, copy])

    @contextlib.contextmanager
    def _alone(self):
        """-> whether no copy is being made right now, also not in another window of DJ Helper"""
        handle = _kernel.CreateMutexW(None, False, f'DJ Helper copies {zlib.crc32(os.path.normcase(os.path.abspath(self._memory)).encode())}')
        alone = ctypes.get_last_error() != 183
        try:
            yield alone
        finally:
            _kernel.CloseHandle(handle)

    # ------------------------------------------------ the folders

    def _folder(self, copy):
        return os.path.join(self._home if copy['music'] else self._before, copy['folder'])

    def _list(self, copy):
        return os.path.join(self._folder(copy), copy['folder'] + '.m3u8')

    def _ours(self, copy):
        """Whether it's a real folder in our own, and not a link to somewhere else."""
        folder = self._folder(copy)
        return _fine(copy['folder']) and os.path.isdir(folder) and not os.path.islink(folder) and not os.path.isjunction(folder)

    def _remove(self, copy, name, original):
        """The only place where a music file gets deleted. name: a converted file, or that with .part while it wasn't finished.
        -> '' when it's gone, or why it stays: 'original' when that is gone, 'used', or 'odd' when it can't be ours"""
        folder, path = self._folder(copy), os.path.join(self._folder(copy), name)
        listed = {**copy['files'], **copy['plan']}
        if not os.path.lexists(folder):
            return ''
        if not self._ours(copy) or not _fine(name) or original != listed.get(name.removesuffix('.part'), [None])[0]:
            return 'odd'
        try:
            if name not in os.listdir(folder):      # exactly this name, and not a short or a similar one
                return ''
            if os.path.islink(path) or not os.path.isfile(path):
                return 'odd'
            if not os.path.isabs(original) or not (_stamp(original) or [0])[0]:
                return 'original'
            inside = os.path.normcase(os.path.realpath(folder)) + os.sep
            if os.path.samefile(original, path) or os.path.normcase(os.path.realpath(original)).startswith(inside):
                return 'original'                   # then this is the only one there is
            _patiently(os.remove, path)
        except OSError:
            return 'used'
        return ''

    def _clear(self, copy):
        """The folder goes too, when nothing is left in it. What the owner put there stays."""
        if not copy['files'] and self._ours(copy):
            with contextlib.suppress(OSError):
                os.remove(self._list(copy))
            with contextlib.suppress(OSError):
                os.remove(self._list(copy) + '.new')
            with contextlib.suppress(OSError):
                os.rmdir(self._folder(copy))
        copy['deleted'] = not copy['files']

    def _take_back(self, copy):
        """What was being made goes away. The copy is what it was before."""
        for name, was in copy['plan'].items():
            if self._remove(copy, name + '.part', was[0]):
                copy['files'].setdefault(name, was)     # so it isn't forgotten
        copy['plan'] = {}
        if not copy['files'] and not os.path.isfile(self._list(copy)):      # one in which nothing is converted is a copy too
            self._clear(copy)
        self._keep(copy)

    def _tidy(self):
        """After the PC went off in the middle."""
        with _one_at_a_time, self._alone() as alone:
            for copy in self._read() if alone else ():
                if copy['plan']:
                    self._take_back(copy)

    # ------------------------------------------------ for the window

    def rows(self):
        """The copies that are there, the newest first. state: 'working', 'unfinished' or ''. playlist: the one it was made from"""
        with contextlib.suppress(OSError):
            self._tidy()
        found = []
        for c in self._read():
            if not c['deleted'] and self._ours(c):
                sizes = [s[0] for s in (_stamp(os.path.join(self._folder(c), name)) for name in c['files']) if s]
                state = 'working' if c['plan'] else 'unfinished' if c['asks'] or not os.path.isfile(self._list(c)) else ''
                found.append(dict(folder=c['folder'], playlist=c['playlist'], when=c['when'], tracks=len(sizes), size=sum(sizes), state=state))
        return sorted(found, key=lambda c: -c['when'])

    def asks(self, folder, yes):
        """Writes down whether tracks in it still wait for the owner."""
        with _one_at_a_time:
            copy = next((c for c in self._read() if c['folder'] == folder), None)
            if copy and copy['asks'] != yes:
                self._keep({**copy, 'asks': yes})

    def place(self, folder):
        """-> what to show in the Explorer: the playlist file, or the folder when there is none"""
        c = next((c for c in self._read() if c['folder'] == folder and self._ours(c)), None)
        return c and next((p for p in (self._list(c), self._folder(c)) if os.path.exists(p)), None)

    def without(self, tracks, playlists):
        """The library without the copies that were imported. A playlist of the owner with a converted track in it stays, without
        that track. tracks, playlists: from rekordbox.read()"""
        copies = self._read()
        if not copies:
            return tracks, playlists
        places = {os.path.normcase(os.path.normpath(os.path.join(home, c['folder']))): c for c in copies for home in (self._before, self._home)}
        known = {p: places.get(os.path.normcase(os.path.dirname(p))) for p in tracks}
        hidden = {p['id'] for p in playlists if any(known[t] and p['name'].startswith(known[t]['folder']) for t in p['tracks'])}
        names = {p['name'] for p in playlists}      # nothing in a copy has to be converted, so its name tells too
        inside = {c['folder']: {os.path.normcase(t) for t, _ in self.tracks(c['folder'])} for c in copies if c['folder'] in names}
        hidden |= {p['id'] for p in playlists if any(os.path.normcase(t) in inside.get(p['name'], ()) for t in p['tracks'])}
        still = {c['folder'] for c in known.values() if c}
        if any(c['deleted'] and c['folder'] not in still for c in copies):      # rekordbox forgot them, so we can too
            with _one_at_a_time, contextlib.suppress(OSError):
                self._save([c for c in self._read() if not c['deleted'] or c['folder'] in still])
        return ({p: [i for i in ids if i not in hidden] for p, ids in tracks.items() if not known[p]},
                [dict(p, holds=[i for i in p['holds'] if i not in hidden], tracks=[t for t in p['tracks'] if not known[t]])
                 for p in playlists if p['id'] not in hidden])

    def delete(self, folder):
        """-> None when it isn't there, otherwise the names of the files that stay, by the reason"""
        with _one_at_a_time:
            copy = next((c for c in self._read() if c['folder'] == folder and not c['deleted']), None)
            if not copy or copy['plan']:
                return None
            stay = {}
            for name, was in list(copy['files'].items()):
                why = self._remove(copy, name, was[0]) or self._remove(copy, name + '.part', was[0])
                if why:
                    stay.setdefault(why, []).append(name)
                else:
                    del copy['files'][name]
            self._clear(copy)
            self._keep(copy)
            return stay

    def follow(self, before, now):
        """DJ Helper moved this file. The copies that use it, as it is or converted, have to find it, and _remove needs it."""
        def same(path):
            return os.path.normcase(path) == os.path.normcase(before)
        with _one_at_a_time:
            copies = self._read()
            moved = [was for c in copies for was in (*c['files'].values(), *c['plan'].values()) if same(was[0])]
            for was in moved:
                was[0] = now
            if moved:
                self._save(copies)
            for c in copies:
                with contextlib.suppress(OSError, ValueError):
                    with open(self._list(c), encoding='utf-8', newline='') as f:
                        lines = f.read().split('\r\n')
                    if any(map(same, lines)) and self._ours(c):
                        _write(self._list(c), '\r\n'.join(now if same(line) else line for line in lines))

    def start(self, playlist, name, kind, tracks, into, keeps=False):
        """Writes down what will be made. tracks: the results of all tracks, in their order. into(r): the ending of what it's
        converted into, or ''. keeps: what is converted stays when it's stopped, and the next one uses it. -> a Run"""
        with _one_at_a_time:
            self._tidy()
            alone = self._alone()
            try:
                if not alone.__enter__():
                    raise Problem('DJ Helper is making another copy. Wait until it is ready.')
                return Run(self, alone, *self._plan(str(playlist), name, kind, tracks, into), keeps)
            except BaseException:
                alone.__exit__(None, None, None)
                raise

    def called(self, playlist, name, kind):
        """What the folder and the playlist of this copy are called, or will be."""
        return self._one(self._read(), str(playlist), name, kind)['folder']

    def tracks(self, folder):
        """-> its tracks in their order, as the path and the original. That is '' for one that wasn't converted"""
        c = next((c for c in self._read() if c['folder'] == folder and not c['deleted'] and self._ours(c)), None)
        try:
            with open(self._list(c), encoding='utf-8', newline='') as f:
                paths = [line for line in f.read().split('\r\n') if line and line[0] != '#']
        except (OSError, ValueError, TypeError):        # it was deleted, or never finished
            return []
        made = {os.path.normcase(os.path.join(self._folder(c), n)): was[0] for n, was in c['files'].items()}
        return [(p, made.get(os.path.normcase(p), '')) for p in paths]

    def _one(self, copies, playlist, name, kind):
        """-> this copy: the one from before, or a new one that isn't in the memory yet"""
        copy = next((c for c in copies if (c['playlist'], c['name'], c['kind']) == (playlist, name, kind)), None)
        if copy and (copy['deleted'] or not os.path.lexists(self._folder(copy))):
            copy['music'] = True                    # nothing is left in the old place
        if copy and os.path.lexists(self._folder(copy)) and not self._ours(copy):
            copy = None
        if not copy:
            stem, end, taken = _clean(name, 60) or 'Playlist', f' ({kind})', {c['folder'].lower() for c in copies}
            folder = _free(stem, end, lambda n: n.lower() in taken or os.path.lexists(os.path.join(self._home, n)))
            copy = dict(playlist=playlist, name=name, kind=kind, folder=folder, when=0, deleted=False, asks=False, music=True, files={}, plan={})
        return copy

    def _plan(self, playlist, name, kind, tracks, into):
        """-> the copy, and its tracks as (path, result, name of the converted file or '')"""
        copy = self._one(self._read(), playlist, name, kind)
        folder = self._folder(copy)
        there = {n.lower() for n in os.listdir(folder)} if os.path.isdir(folder) else set()
        names = {}                                  # original -> ending -> the converted file from before
        for n, was in copy['files'].items():
            names.setdefault(os.path.normcase(was[0]), {})[os.path.splitext(n)[1]] = n
        taken, items, need, done = there | {n.lower() for n in copy['files']}, [], 0, {}
        for r in tracks:
            key, new = os.path.normcase(r['path']), ''
            if key in done:
                items.append(done[key])
                continue
            ending, had = into(r), names.get(key, {})
            if ending or r['verdict'] == q.MISSING and had:
                stamp, new = _stamp(r['path']), had.get(ending, '') if ending else next(iter(had.values()))
                if stamp and (new.lower() not in there or copy['files'][new][1:] != stamp):
                    new = new or _new_name(r['path'], folder, ending, taken)
                    copy['plan'][new] = [r['path'], *stamp]
                    need += will_take(r, new.endswith('.mp3'))
            done[key] = r['path'], r, new
            items.append(done[key])
        try:
            check_space(need, os.path.dirname(folder))
            copy['deleted'] = False
            self._keep(copy)
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            raise Problem(f"DJ Helper can't write into {os.path.dirname(folder)}: {e.strerror}") from e
        return copy, items


def _free(stem, end, taken):
    """The first name that isn't taken: as it is, or with a number."""
    name, n = stem + end, 2
    while taken(name):
        name, n = f'{stem} ({n}){end}' if end.startswith('.') else f'{stem}{end} ({n})', n + 1
    return name


class Run:
    """One copy that is being made. state: 'working', then 'done', 'stopped' or 'failed'. text: why it failed.
    lost: the names of the tracks that need a look, by the reason: 'broken', 'cut', 'missing', 'used'. why: the same as path -> reason.
    ready: the paths of the originals that are converted"""

    def __init__(self, copies, alone, copy, items, keeps):
        self._copies, self._alone, self._copy, self._items, self._keeps = copies, alone, copy, items, keeps
        self._named = set()                         # the converted files that have their name already
        self._stop = multiprocessing.Event()
        self.folder, self.file, self.total, self.done = copy['folder'], copies._list(copy), len(copy['plan']), 0
        self.state, self.text, self.lost, self.why, self.ready = 'working', '', {}, {}, set()

    def stop(self):
        self._stop.set()

    def work(self):
        """Takes as long as it takes."""
        state = 'failed'
        try:
            results = self._convert()
            with _one_at_a_time:
                if self._stop.is_set():
                    self._copies._take_back(self._copy)
                    state = 'stopped'
                elif 'full' in results.values():
                    self._copies._take_back(self._copy)
                    self.text = 'The disk is full. Make some space, then start again.' if self._keeps else 'The disk is full, so this run was taken back.'
                elif self._finish(results):
                    state = 'done'
        except Exception as e:
            self.text = f'The copy could not be made: {getattr(e, "strerror", None) or e}'
        finally:
            self._alone.__exit__(None, None, None)
            self.state = state

    def _convert(self):
        """-> {name: what convert() says}"""
        folder, results = self._copies._folder(self._copy), {}

        def heard(name, why):
            results[name] = why
            self.done = len(results)
            if not why:
                if self._keeps:
                    self._name(name)
                self.ready.add(self._copy['plan'][name][0])
        _several({name: (was[0], os.path.join(folder, name), name.endswith('.mp3')) for name, was in self._copy['plan'].items()}, self._stop, heard)
        return results

    def _name(self, name):
        """The converted file gets its name now, so that it's still there after stopping, or when the PC goes off. The playlist file
        doesn't know it yet. One that was there before has to wait, because the playlist file uses it. First the memory: a file
        that it knows and that isn't there is just converted again."""
        copy, path = self._copy, os.path.join(self._copies._folder(self._copy), name)
        with _one_at_a_time, contextlib.suppress(OSError):
            if name not in copy['files']:
                copy['files'][name] = copy['plan'][name]
                self._copies._keep(copy)
                _patiently(os.rename, path + '.part', path)
                self._named.add(name)

    def _finish(self, results):
        """All of them get their names, and the playlist file is written. When the PC goes off in the middle of this, the
        playlist file is missing, and the originals have no time in the memory, so that they are converted again.
        -> whether there is a copy now"""
        copies, copy = self._copies, self._copy
        folder, plan, before = copies._folder(copy), copy['plan'], copy['files']
        lost = {path: 'broken' if r['verdict'] == q.ERROR else 'cut' for path, r, _ in self._items if r['verdict'] == q.ERROR or r['stops']}
        for name, why in results.items():
            if why:
                lost[plan[name][0]] = 'broken'
                copies._remove(copy, name + '.part', plan[name][0])     # still there after a crash
        made = {name: was for name, was in plan.items() if not results[name]}
        if not made and not before and not self._keeps:
            copies._take_back(copy)
            self.text = 'None of these tracks could be converted, so there is no copy.'
            return False
        copy['files'] = {**before, **{name: [was[0], 0, 0] for name, was in made.items() if name not in self._named}}
        with contextlib.suppress(FileNotFoundError):
            os.remove(copies._list(copy))
        copies._keep(copy)
        for name, was in made.items():
            path = os.path.join(folder, name)
            try:
                if name not in self._named:
                    _patiently(os.replace, path + '.part', path)
                copy['files'][name] = was
            except OSError:                         # the one from before is playing somewhere. It stays
                copies._remove(copy, name + '.part', was[0])
                lost[was[0]] = 'used'
        lines, used = ['#EXTM3U'], set()
        for path, r, name in self._items:
            here = name and name in copy['files'] and (name not in plan or name in made) and os.path.isfile(os.path.join(folder, name))
            if not here and not os.path.isfile(path):
                lost[path] = 'missing'
                continue
            if here:
                used.add(name)
            lines += [f"#EXTINF:{round(r['seconds']) or -1},{r['search']}", os.path.join(folder, name) if here else path]
        for name, was in list(copy['files'].items()):       # of tracks that left the playlist
            if name not in used and not copies._remove(copy, name, was[0]):
                del copy['files'][name]
        _write(copies._list(copy), '\r\n'.join(lines) + '\r\n')
        copy.update(plan={}, when=time.time())
        copies._keep(copy)
        for path in dict.fromkeys(path for path, *_ in self._items):
            if path in lost:
                self.why[path] = lost[path]
                self.lost.setdefault(lost[path], []).append(os.path.basename(path))
        return True
