"""Which files are the same track: what the app made or found for another one, and what has the same name, length and sound.
versions.json remembers what the sound said, so that the same two files are only compared once."""
import contextlib
import itertools
import os
import shutil
import tempfile
import threading

import files
import settings
from check import realquality as q
from check.checked import about
from check.names import MIXES, words
from gig import plan
from tracks import LIBRARY

from . import rekordbox

APART = 3                       # how many seconds may be between two files of the same track


def _key(path):
    return os.path.normcase(path)


def named(r):
    """What two files of the same track have in common in their names"""
    return words(r['search'] or os.path.splitext(os.path.basename(r['path']))[0]) - MIXES


def alike(rows):
    """rows: {key: result} -> the pairs that may be the same track, by their names and lengths"""
    names = {}
    for key, r in rows.items():
        if r['seconds'] and (name := named(r)):
            names.setdefault(name, []).append(key)
    return [(a, b) for keys in names.values() for a, b in itertools.combinations(keys, 2) if abs(rows[a]['seconds'] - rows[b]['seconds']) <= APART]


def together(same, other):
    """same, other: pairs. -> {key: all keys of its track}. A file belongs to a track when it's the same as one of its files, and other than none"""
    tracks = {}
    for a, b in same:
        x, y = tracks.setdefault(a, {a}), tracks.setdefault(b, {b})
        if x is not y and not any(frozenset((c, d)) in other for c in x for d in y):
            x |= y
            tracks.update(dict.fromkeys(y, x))
    return tracks


class Versions:
    """In versions.json, two paths have: their stamps, 'same' or 'other', and who said so, which is always 'sound'."""

    def __init__(self, api):
        self._api, self._lock = api, threading.Lock()
        self._busy = None                       # the list whose files are being compared
        self.reading = False                    # whether it's the one that holds Api._replacing
        self._skip = set()                      # what couldn't be read or compared. The next start tries again
        self._cues = None, {}                   # the stamps of the library, and what is in it

    def _heard(self):
        """-> {two keys: 'same' or 'other'}, without files that have changed since"""
        found = {}
        for pair, e in files.load(settings.beside('versions.json')).items():
            two = pair.split('|')
            if len(two) == 2 and isinstance(e, list) and len(e) == 4 and e[2] in ('same', 'other') and None not in e[:2] and [files.stamp(p) for p in two] == e[:2]:
                found[frozenset(two)] = e[2]
        return found

    def follow(self, before, now):
        """This file was moved, and is still the same."""
        a, b, path = _key(before), _key(now), settings.beside('versions.json')
        changes = {}
        for pair, e in files.load(path).items():
            two = pair.split('|')
            if a in two and len(two) == 2 and isinstance(e, list) and len(e) == 4:
                other = 1 - two.index(a)
                (first, one), (second, another) = sorted([(b, files.stamp(now)), (two[other], e[other])], key=lambda x: x[0])
                changes.update({pair: None, f'{first}|{second}': [one, another, *e[2:]]})
        if changes:
            with contextlib.suppress(OSError):
                files.save(path, **changes)

    def _files(self, now):
        """-> every file that is there, by its key: path, r and copy. r is None when nobody has read it yet, and copy is the folder of the copy
        that it belongs to. Then the pairs that are the same for sure, and those that have to be compared"""
        found, made, maybe = {}, [], []

        def there(path, copy='', source=None):
            key = _key(path)
            if key not in found and path.lower().endswith(q.AUDIO) and (stamp := files.stamp(path)):
                r, known = now.rows.get(path), self._api._checked.tracks().get(path)
                if not r and known and known[0] == stamp:
                    r = {**known[1], 'said': self._api._checked.said(path)}
                if not r and source and q.state(source) != 'broken':
                    r = plan.turned(source, path)
                found[key] = dict(path=path, r=r, copy=copy)
            return key if key in found else ''

        for path in [r['path'] for r in list(now.results)] + now.left_out:
            there(path)
        for new, changes in list(now.changes.items()):
            for c in changes:
                if c['old'] and (a := there(c['old'])) and (b := there(new)):
                    (made if c['how'] == 'Converted' and files.stamp(c['old']) == c['stamp'] else maybe).append((a, b))
        memory, replaced, todo = self._api._memory(), files.load(settings.beside('replaced.json')), list(found)
        while todo:                             # what was found for a track may have been converted after that
            key = todo.pop()
            f = found[key]
            for how in ('.aiff', '.mp3', 'found', ''):
                new, sure = memory.get(f['path'], how) if how else replaced.get(key), how in plan.ENDINGS.values()
                if isinstance(new, str) and new and _key(new) != key:
                    fresh = _key(new) not in found
                    if b := there(new, source=f['r'] if sure else None):
                        (made if sure else maybe).append((key, b))
                        todo += [b] if fresh else []
        for path, original, copy in self._api._copies().converted():
            if (a := _key(original)) in found and (b := there(path, copy, found[a]['r'])):
                found[b]['copy'] = copy
                made.append((a, b))
        sure, results = set(map(frozenset, made)), {b for _, b in made}         # what it was made from is compared, and that's enough
        maybe += alike({k: f['r'] for k, f in found.items() if f['r'] and k not in results})
        return found, made, [two for two in dict.fromkeys(map(frozenset, maybe)) if two not in sure]

    def shown(self):
        """For the page. Starts to compare what wasn't compared yet, but not while a gig or an upgrade needs the files. Then it's asked again after that.
        -> tracks: the paths of each track that has several files. files: what there is to know about those that aren't in the list.
        cues: how many there are, by the path without capitals. working: whether there is more in a moment"""
        now = self._api._list
        if now.folder != LIBRARY or not now.library or now.state != 'done':
            return dict(tracks=[], files=[], cues={}, working=False)
        with self._lock:
            working = self._busy is now         # asked first, or it could end in between and nobody would look again
            found, made, maybe = self._files(now)
            heard = self._heard()
            if not working and not now.stop.is_set() and self._left(found, maybe, heard):
                working = True
                if not self._api._getting():
                    self._busy = now
                    threading.Thread(target=self._work, args=(now,), daemon=True).start()
        now.paths.update(f['path'] for f in found.values())
        tracks = together([*made, *(two for two in maybe if heard.get(two) == 'same')], {two for two, what in heard.items() if what == 'other'})
        listed = {r['path'] for r in now.results}
        return dict(tracks=[[found[k]['path'] for k in keys] for keys in {id(t): t for t in tracks.values()}.values() if len(keys) > 1],
                    files=[{**{k: f['r'][k] for k in ('path', 'claims', 'kbps')}, **about(f['path'], f['r']), 'copy': f['copy']}
                           for f in found.values() if f['r'] and f['path'] not in listed],
                    cues=self._count(now.library, working), working=working)

    def _count(self, library, old):
        """The cues. Copies the library, so only when that has changed. old: the last ones are fine for now"""
        stamps = [library, files.stamp(library), files.stamp(library + '-wal')]
        if stamps != self._cues[0] and not (old and self._cues[0] and self._cues[0][0] == library):
            with contextlib.suppress(RuntimeError):
                found = {}
                for path, n in rekordbox.cues(library).items():
                    found[_key(path)] = found.get(_key(path), 0) + n
                self._cues = stamps, found
        return self._cues[1] if self._cues[0] and self._cues[0][0] == library else {}

    def _left(self, found, maybe, heard):
        """-> the files that nobody has read, and then every two that have to be compared"""
        return [k for k, f in found.items() if not f['r'] and k not in self._skip] \
            + [two for two in maybe if two not in heard and two not in self._skip and all(found[k]['r'] for k in two)]

    def _work(self, now):
        try:
            while True:                         # once more at the end, because the list may be different by now
                found, _, maybe = self._files(now)
                left = self._left(found, maybe, self._heard())
                if not left:
                    return
                for what in left:               # with a short break, for whoever waits to move a file
                    if self._api._list is not now or now.stop.wait(.01) or not self._listen(what, found, now):
                        return
        finally:
            self._busy = None
            self._api._checked.save()

    @contextlib.contextmanager
    def _alone(self):
        """While a file of the owner is open, nobody moves or deletes it, and no gig or upgrade begins. -> whether none of them needs the files"""
        with self._api._replacing:
            self.reading = True
            try:
                yield not self._api._getting()
            finally:
                self.reading = False

    def _listen(self, what, found, now):
        """what: one of _left(). It listens to copies of two files, so that nobody has to wait longer than it takes to copy them.
        -> whether it can go on"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with self._alone() as free:
                if not free:
                    return False
                keys = [what] if isinstance(what, str) else sorted(what)
                paths = [found[k]['path'] for k in keys]
                stamps = [files.stamp(p) for p in paths]
                if None in stamps:              # it was moved or deleted since the last look
                    return True
                if isinstance(what, str):
                    if q.state(self._api._checked.result(paths[0])) == 'broken':
                        self._skip.add(what)
                    return True
                try:
                    copies = [shutil.copyfile(p, os.path.join(tmp, f'{i}{os.path.splitext(p)[1]}')) for i, p in enumerate(paths)]
                except OSError:                 # like when the disk is full
                    self._skip.add(what)
                    return True
            same = self._api._same(*copies)
        if not now.stop.is_set():               # when the app closes, it may have been cut off
            try:
                files.save(settings.beside('versions.json'), **{'|'.join(keys): [*stamps, 'same' if same else 'other', 'sound']})
            except OSError:
                self._skip.add(what)
        return True
