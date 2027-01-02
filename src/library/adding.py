"""New tracks that are on their way into a playlist: after the download, and as soon as rekordbox is closed. One that takes the place of
a track is handed to an upgrade then."""
import contextlib
import json
import os
import threading
import time

import files
import settings
from check import realquality as q
from tracks import LIBRARY

from . import replace

BUSY = 'waiting', 'looking', 'downloading', 'checking', 'converting'      # states of a version that isn't finished
LOOK, ASK = .5, 3           # seconds until it looks again how far the downloads are, and if rekordbox is closed


def _ours(path):
    """Whether this file is directly inside settings.new_files(), so DJ Helper downloaded it."""
    return files.same(os.path.dirname(os.path.realpath(path)), os.path.realpath(settings.new_files()))


def _fine(e):
    """Whether this can be an entry that Adding wrote down. The file may be damaged."""
    with contextlib.suppress(KeyError, TypeError, ValueError):
        v = e['version']
        return (isinstance(e, dict) and isinstance(e['path'], str) and bool(e['path'])
                and (e['playlist'] is None or isinstance(e['playlist'], str))
                and isinstance(e['have'], str) and isinstance(e['old'], str) and not (e['have'] and e['old'])
                and e['into'] in ('', 'aiff', 'mp3')
                and isinstance(e['library'], str) and bool(e['library'])
                and (e['folder'] is None or isinstance(e['folder'], str))
                and isinstance(e['file'], str) and os.path.isabs(e['file']) and '\0' not in e['file']
                and (e['stamp'] is None and bool(e['have']) or isinstance(e['stamp'], list) and [type(n) for n in e['stamp']] == [int, int])
                and isinstance(v, dict) and isinstance(v.get('path'), str) and isinstance(v.get('name'), str))
    return False


class Adding:
    """api: the Api of api.py, which has the list and the finder, and puts them in. A version is known by its path in Finder.status()."""

    def __init__(self, api):
        self._api, self._all, self._thread = api, {}, None      # (version, playlist) -> what is known about it
        self._lock = threading.Lock()               # held while something is added or stopped, and while it looks if anything is left
        self._file_lock = threading.Lock()          # serializes waiting.json writes between _persist(), _forget() and follow()
        self._ask = 0                               # when to ask for rekordbox again

    def add(self, path, playlist, have='', into='', version=None):
        """playlist: None for only the collection. into: 'aiff' or 'mp3', what it's downloaded as, or '' for what is there already. have: the path of
        the same track in the list, or ''. That one is put in, but with into the download takes its place everywhere"""
        old = have if into else ''
        new = dict(path=path, playlist=playlist, have='' if old else have, old=old, into=into, library=self._api._list.library,
                   state='coming' if old or not have else 'waiting', text='', folder=None if have else self._api._folder_of(playlist),
                   file='', stamp=None, version=None, kept=False)
        with self._lock:
            self._all = {key: e for key, e in self._all.items() if e['state'] != 'failed'}
            kept = self._all.setdefault((path, playlist), new)
            if kept is new:
                there = version and into in ('', version.get('into', ''))
                file = new['have'] or (there and version.get('new')) or ''
                if file:
                    self._prepare(new, file, version)
        if kept is new and new['file']:
            self._persist(new)
        with self._lock:
            if self._all and (not self._thread or not self._thread.is_alive()):
                self._thread = threading.Thread(target=self._work, daemon=True)
                self._thread.start()

    def recall(self, library):
        """Loads waiting tracks of this library from before the app was closed. Damaged entries count as not there."""
        if not library:
            return
        loaded = [raw for raw in files.load(settings.beside('waiting.json')).values() if _fine(raw) and files.same(raw['library'], library)]
        if not loaded:
            return
        with self._lock:
            for raw in loaded:
                key = (raw['path'], raw['playlist'])
                if key not in self._all:
                    self._all[key] = dict(path=raw['path'], playlist=raw['playlist'], have=raw['have'], old=raw['old'], into=raw['into'],
                                          library=raw['library'], state='waiting', text='', folder=raw['folder'], file=raw['file'],
                                          stamp=raw['stamp'], version=dict(raw['version']), kept=True)
            if self._all and (not self._thread or not self._thread.is_alive()):
                self._thread = threading.Thread(target=self._work, daemon=True)
                self._thread.start()

    def stop(self, paths=None, forget=True):
        """All of them, or only these versions. What was downloaded stays where it is. Comes back when none of them can go in anymore."""
        with self._api._replacing, self._lock:
            drop = [e for e in self._all.values() if paths is None or e['path'] in paths]
            self._all = {key: e for key, e in self._all.items() if paths is not None and e['path'] not in paths}
        if forget:
            self._forget(*drop)

    def follow(self, before, now):
        """A file of ours moved. Update every waiting entry that points to it."""
        with self._file_lock:
            changed = []
            with self._lock:
                for e in self._all.values():
                    hit = False
                    for k in ('file', 'have', 'old'):
                        if e.get(k) and files.same(e[k], before):
                            e[k] = now
                            if k == 'file':
                                e['stamp'] = files.stamp(now)
                            hit = True
                    if e.get('version') and e['version'].get('new') and files.same(e['version']['new'], before):
                        e['version'] = {**e['version'], 'new': now}
                        hit = True
                    if hit and e.get('kept'):
                        changed.append(self._pack(e))
            if changed:
                self._save(*changed)

    def status(self):
        """-> path of the version: playlist, state and text. state: 'coming' while it's downloaded, 'waiting' for a check, another
        track or a gig, 'rekordbox' while that is open, or 'failed', and text says why. What is in isn't in here anymore"""
        with self._lock:
            return {e['path']: dict(playlist=e['playlist'], state=e['state'], text=e['text']) for e in self._all.values()}

    def versions(self):
        """The kept versions that are on their way, so Api.finding() works without a Finder."""
        with self._lock:
            seen, out = set(), []
            for e in self._all.values():
                if e.get('version') and e['path'] not in seen:
                    seen.add(e['path'])
                    out.append({**e['version'], 'new': e.get('file') or e['version'].get('new', '')})
            return out

    def needs(self):
        """-> the files that still wait to go into a playlist, also those of another library or from before the app was closed. OSError when nobody can tell"""
        with self._lock:
            waits = [e for e in self._all.values() if e['state'] != 'failed']
        waits += [e for e in files.read(settings.beside('waiting.json')).values() if isinstance(e, dict)]
        return {p for e in waits for p in (e.get('file'), e.get('have'), e.get('old')) if isinstance(p, str) and p}

    def knows(self, path):
        with self._lock:
            return any(e.get('file') == path for e in self._all.values())

    def _work(self):
        while True:
            for key, e in list(self._all.items()):
                if e['state'] != 'failed' and not self._goes_on(e):
                    with self._lock:
                        if self._all.get(key) is e:
                            del self._all[key]
            with self._lock:
                if all(e['state'] == 'failed' for e in self._all.values()):
                    self._thread = None
                    return
            time.sleep(LOOK)

    def _goes_on(self, e):
        """One step. -> False when there is nothing left to do for this one"""
        if self._dropped(e):
            return False
        file = e.get('file', '')
        if not file:
            look = lambda: next((v for v in self._api._versions() if v['path'] == e['path']), None)
            version = look()                            # now, because the one before may have moved it
            if version and version['state'] == 'found' and not version['new']:
                with self._api._replacing:              # while a gig moves the file, it's nowhere for a moment
                    version = look()
            there = version and e['into'] in ('', version['into'])      # or what it has is still the other format
            file = e['have'] or (there and version['new']) or ''
            if not file:                                # nothing came, or it was stopped or deleted
                self._now(e, 'coming')
                if version and version['state'] in ('not found', 'only fakes'):
                    self._write_down(e, version['name'], 'Nobody has a good one' + (f'. {version["text"]}' if version['text'][:1].isdigit() else ''))
                return bool(version) and version['state'] in BUSY
            with self._lock:
                if self._all.get((e['path'], e['playlist'])) is not e:
                    return False
                self._prepare(e, file, version)
            self._persist(e)
        if self._not_ready():
            self._now(e, 'waiting')
            return True
        if files.stamp(file) != e['stamp']:
            with self._api._replacing, files.alone(settings.beside('waiting.lock'), 10):
                if self._dropped(e):
                    return False
                if self._not_ready():
                    return True
                if e.get('kept') and not self._still_kept(e):   # another window already put it in or stopped it
                    return False
                file = e['file']
                if (now := files.stamp(file)) != e['stamp']:
                    self._failed(e, file, "The file isn't there anymore" if now is None else 'The file changed since you added it')
                    return True
        if e['old']:
            if not _ours(file):
                with self._api._replacing:
                    if self._dropped(e):
                        return False
                    if self._not_ready():
                        return True
                    file = e['file']
                    if not _ours(file) and not any(files.same(c['old'], e['old']) for c in self._api._list.changes.get(file, [])):
                        self._failed(e, file, "The file isn't in DJ Helper's folder anymore")
                        return True
            if why := self._api._found_for(e['old'], file):
                self._now(e, 'waiting', why)
                return True
        if not self._closed():
            self._now(e, 'rekordbox', replace.OPEN)
            return True
        self._now(e, 'waiting')
        try:
            if not e['have']:
                self._api._checked.result(file)     # takes a moment, and nobody has to wait for that
            with self._api._replacing, files.alone(settings.beside('waiting.lock'), 10) as sole:
                if not sole:
                    return True
                if self._dropped(e):
                    return False
                if self._not_ready():
                    return True
                if e.get('kept') and not self._still_kept(e):   # another window already put it in or stopped it
                    return False
                file = e['file']
                if (now := files.stamp(file)) != e['stamp']:
                    self._failed(e, file, "The file isn't there anymore" if now is None else 'The file changed since you added it')
                    return True
                if e['old'] and e['playlist'] is not None and not any(p['id'] == e['playlist'] and not p['folder'] for p in self._api._list.playlists):
                    raise replace.NotThere('This playlist is not in your rekordbox library anymore')
                if e['old'] and any(files.same(c['old'], e['old']) for c in self._api._list.changes.get(file, [])):
                    if not self._api._is_in(file, e['playlist']):       # a gig that went on after an answer has put it in already
                        self._api._put_in(file, e['playlist'], None)
                    self._forget(e)
                    return False
                if not e['old']:
                    if self._already_in(file, e['playlist']):           # a crash after it went in, or the owner added it
                        self._forget(e)
                        return False
                    folder = e['folder'] if e['folder'] and _ours(file) else ('' if e['folder'] is not None else None)
                    self._api._put_in(file, e['playlist'], folder)
                    self._forget(e)
                    return False
                if not _ours(file):
                    self._failed(e, file, "The file isn't in DJ Helper's folder anymore")
                    return True
                in_playlist = self._api._is_in(e['old'], e['playlist'])
                old_row = next(r for r in self._api._list.results if r['path'] == e['old'])
                found = self._api._memory().get(e['old'], 'found')
                if not found or not files.same(found, file):
                    self._failed(e, file, "DJ Helper couldn't save the track to upgrade")
                    return True
                if q.state(old_row) == 'good' and q.bars(self._api._checked.result(file)) != '3':
                    self._failed(e, file, "This file doesn't make the track better")
                    return True
                also = e['playlist'] if e['playlist'] is not None and not in_playlist else None
            why = self._api.upgrade([e['old']], e['playlist'], {e['old']: also} if also else None)      # a text when something else was started just now
            if not why:
                self._forget(e)
                return False
            if why == 'login':
                self._failed(e, file, 'Log in to Soulseek first')
                return True
            self._now(e, 'waiting', why)
            return True
        except replace.Stop as why:
            if replace.is_closed():                 # otherwise it was opened just now
                self._failed(e, file, str(why))
        except replace.NotThere as why:
            if e.get('kept') and not self._still_kept(e):
                return False
            if str(why) == 'It is in this playlist already':
                self._forget(e)
                return False
            self._failed(e, file, str(why) or "It isn't in your rekordbox library")
        except OSError as why:
            if e.get('kept') and not self._still_kept(e):
                return False
            self._failed(e, file, files.went_wrong(why))
        except Exception as why:                    # like a file that can't be read. The others still go in
            self._failed(e, file, f'Nothing was changed: {why}')
        return True

    def _not_ready(self):
        """Whether the current library check is still running, failed, or was stopped."""
        now = self._api._list
        return now.state == 'scanning' or bool(now.error) or now.stop.is_set()

    def _already_in(self, file, playlist):
        if self._api._list.folder != LIBRARY:
            return False
        r = next((r for r in self._api._list.results if files.same(r['path'], file)), None)
        return bool(r) and (playlist is None or playlist in r['lists'])

    def _prepare(self, e, file, version):
        e['file'] = file
        e['stamp'] = files.stamp(file)
        e['version'] = ({k: v for k, v in version.items() if k != 'adds'} if version
                        else dict(path=e['path'], name=os.path.splitext(os.path.basename(file))[0], state='found', text='', new=file, into=e['into']))

    def _persist(self, e):
        with self._file_lock:
            with self._lock:
                if self._all.get((e['path'], e['playlist'])) is not e:
                    return
                packed = self._pack(e)
            if self._save(packed):
                with self._lock:
                    e['kept'] = True

    @staticmethod
    def _key(e):
        return json.dumps([e['path'], e['playlist']])

    @staticmethod
    def _pack(e):
        return {k: e[k] for k in ('path', 'playlist', 'have', 'old', 'into', 'library', 'folder', 'file', 'stamp', 'version')}

    def _save(self, *entries):
        try:
            files.save(settings.beside('waiting.json'), **{self._key(e): e for e in entries})
            return True
        except OSError:
            return False

    def _still_kept(self, e):
        return self._key(e) in files.load(settings.beside('waiting.json'))

    def _forget(self, *entries):
        with self._file_lock:
            with self._lock:
                keys = [self._key(e) for e in entries if e.get('kept')]
            if keys:
                with contextlib.suppress(OSError):
                    files.save(settings.beside('waiting.json'), **{k: None for k in keys})
                with self._lock:
                    for e in entries:
                        e['kept'] = False

    def _failed(self, e, file, why):
        self._forget(e)
        self._write_down(e, os.path.splitext(os.path.basename(file))[0], why)       # first, because the page asks for it as soon as it failed
        self._now(e, 'failed', why)

    def _write_down(self, e, name, why):
        if not self._dropped(e):
            self._api._write_down(dict(what='new', state='failed', name=name, place=e['playlist'], text=why))

    def _dropped(self, e):
        """Whether it was stopped, or another library is open by now."""
        return self._all.get((e['path'], e['playlist'])) is not e or not files.same(self._api._list.library or '', e['library'])

    @staticmethod
    def _now(e, state, text=''):
        e.update(state=state, text=text)

    def _closed(self):
        if time.monotonic() < self._ask:
            return False
        closed = replace.is_closed()
        self._ask = 0 if closed else time.monotonic() + ASK
        return closed
