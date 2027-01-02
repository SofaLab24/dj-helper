"""What the app did, for Activity: every upgrade, new track and gig that is over, also from before the app was closed."""
import contextlib
import os
import threading
import time
import uuid

import files
import settings

WEEK, MOST = 7 * 24 * 3600, 1000
TEXTS = 'library', 'name', 'was', 'now', 'path', 'text', 'into'
SHOWN = 'when', 'what', 'state', 'name', 'place', 'was', 'now', 'path', 'text', 'into'


def _fine(e):
    """Whether add() can have written this. The file may be damaged."""
    with contextlib.suppress(KeyError, TypeError, ValueError):
        return (e['what'] in ('upgrade', 'new', 'gig', 'same', 'convert', 'both') and e['state'] in ('done', 'failed') and type(e['when']) in (int, float) and 0 <= e['when'] < 1e11
                and (e['place'] is None or isinstance(e['place'], str)) and all(isinstance(e[k], str) for k in TEXTS)
                and all(isinstance(p, str) and isinstance(lists, list) and len(group) < 2 and all(isinstance(g, str) for g in group) for p, lists, *group in e['puts']))
    return False


def _is(put, path, lists):
    return files.same(put[0], path) and put[1] == lists


def without(puts, path, lists):
    """puts: [new file, the playlists it was put into], of everything that a gig or an upgrade changed, with a third one that is the same for all that one Undo
    takes back together. -> those that are left after one change was taken back. Two can be equal, when two files of a playlist became the same one"""
    last = next((i for i in reversed(range(len(puts))) if _is(puts[i], path, lists)), None)
    return [p for i, p in enumerate(puts) if i != last]


def _paths(puts):
    """What Undo all has to press, the last one first"""
    groups, found = set(), []
    for path, _, *group in reversed(puts):
        if not group or group[0] not in groups:
            found.append(path)
            groups.update(group)
    return found


class Activity:
    """activity.json holds the entries of every rekordbox library, by their id. An entry only shows up in its own library.
    path: the new file, or for a gig the folder of its copy. Gigs from before that was written down have none."""

    def __init__(self):
        self._lock, self._unsaved = threading.Lock(), {}        # what couldn't be written, like on a full disk. None is an entry that went away

    def _of(self, library):
        """-> [id, entry], the oldest first"""
        found = {**files.load(settings.beside('activity.json')), **self._unsaved}
        return sorted(((i, e) for i, e in found.items() if _fine(e) and files.same(e['library'], library)), key=lambda x: x[1]['when'])

    def _save(self, changes):
        self._unsaved.update(changes)
        with contextlib.suppress(OSError):
            files.save(settings.beside('activity.json'), **self._unsaved)
            self._unsaved = {}

    def add(self, library, changes, *entries):
        """changes: like Tracks.changes, or None when nobody knows them yet. Old entries go away, but not those that can be undone.
        -> the ids of the new ones"""
        now, usual = time.time(), dict(library=library, state='done', place=None, was='', now='', path='', text='', into='', puts=[])
        new = {uuid.uuid4().hex: {**usual, 'when': now, **e} for e in entries}
        if not new:
            return []
        with self._lock:
            old = {}
            if changes is not None:
                undo, there = {os.path.normcase(p) for p, c in list(changes.items()) if c}, self._of(library)
                old = {i: None for n, (i, e) in enumerate(reversed(there), len(new) + 1)
                       if n > MOST or now - e['when'] > WEEK and not any(os.path.normcase(p) in undo for p, *_ in e['puts'])}
            self._save({**old, **new})
        return list(new)

    def forget(self, ids):
        """It isn't over after all."""
        with self._lock:
            self._save(dict.fromkeys(ids))

    def gone(self, library, path, lists):
        """The change that put this file into these playlists was taken back."""
        with self._lock:
            for i, e in reversed(self._of(library)):
                if any(_is(p, path, lists) for p in e['puts']):
                    left = without(e['puts'], path, lists)
                    return self._save({i: {**e, 'puts': left} if left else None})

    def shown(self, library):
        """-> like in Api.activity()"""
        with self._lock:
            return [dict(id=i, **{k: e[k] for k in SHOWN}, paths=_paths(e['puts']) if e['what'] == 'gig' else [])
                    for i, e in reversed(self._of(library))]
