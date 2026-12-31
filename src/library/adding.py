"""New tracks that are on their way into a playlist: after the download, and as soon as rekordbox is closed. One that takes the place of
a track is handed to an upgrade then."""
import os
import threading
import time

import files

from . import replace

BUSY = 'waiting', 'looking', 'downloading', 'checking', 'converting'      # states of a version that isn't finished
LOOK, ASK = .5, 3           # seconds until it looks again how far the downloads are, and if rekordbox is closed


class Adding:
    """api: the Api of api.py, which has the list and the finder, and puts them in. A version is known by its path in Finder.status()."""

    def __init__(self, api):
        self._api, self._all, self._thread = api, {}, None      # (version, playlist) -> what is known about it
        self._lock = threading.Lock()               # held while something is added or stopped, and while it looks if anything is left
        self._ask = 0                               # when to ask for rekordbox again

    def add(self, path, playlist, have='', into=''):
        """playlist: None for only the collection. into: 'aiff' or 'mp3', what it's downloaded as, or '' for what is there already. have: the path of
        the same track in the list, or ''. That one is put in, but with into the download takes its place everywhere"""
        old = have if into else ''
        new = dict(path=path, playlist=playlist, have='' if old else have, old=old, into=into, library=self._api._list.library, state='coming' if old or not have else 'waiting',
                   text='', folder=None if have else self._api._folder_of(playlist))
        with self._lock:
            self._all = {key: e for key, e in self._all.items() if e['state'] != 'failed'}
            self._all.setdefault((path, playlist), new)
            if not self._thread or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._work, daemon=True)
                self._thread.start()

    def stop(self, paths=None):
        """All of them, or only these versions. What was downloaded stays where it is. Comes back when none of them can go in anymore."""
        with self._api._replacing, self._lock:
            self._all = {key: e for key, e in self._all.items() if paths is not None and e['path'] not in paths}

    def status(self):
        """-> path of the version: playlist, state and text. state: 'coming' while it's downloaded, 'waiting' for a check, another
        track or a gig, 'rekordbox' while that is open, or 'failed', and text says why. What is in isn't in here anymore"""
        with self._lock:
            return {e['path']: dict(playlist=e['playlist'], state=e['state'], text=e['text']) for e in self._all.values()}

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
        look = lambda: next((v for v in self._api._versions() if v['path'] == e['path']), None)
        version = look()                            # now, because the one before may have moved it
        if version and version['state'] == 'found' and not version['new']:
            with self._api._replacing:              # while a gig moves the file, it's nowhere for a moment
                version = look()
        there = version and e['into'] in ('', version['into'])      # or what it has is still the other format
        file = e['have'] or there and version['new']
        if not file:                                # nothing came, or it was stopped or deleted
            self._now(e, 'coming')
            if version and version['state'] in ('not found', 'only fakes'):
                self._write_down(e, version['name'], 'Nobody has a good one' + (f'. {version["text"]}' if version['text'][:1].isdigit() else ''))
            return bool(version) and version['state'] in BUSY
        if e['old'] and (why := self._api._found_for(e['old'], file)):
            self._now(e, 'waiting', why)
            return True
        if not self._closed():
            self._now(e, 'rekordbox', replace.OPEN)
            return True
        self._now(e, 'waiting')
        try:
            if not e['have']:
                self._api._checked.result(file)     # takes a moment, and nobody has to wait for that
            with self._api._replacing:
                if self._dropped(e):
                    return False
                if self._api._list.state == 'scanning':         # it has just read the playlists
                    return True
                if e['old'] and not os.path.isfile(file):       # it was moved since the look above
                    return True
                if e['old'] and any(files.same(c['old'], e['old']) for c in self._api._list.changes.get(file, [])):
                    if not self._api._is_in(file, e['playlist']):       # a gig that went on after an answer has put it in already
                        self._api._put_in(file, e['playlist'], None)
                    return False
                if not e['old']:
                    self._api._put_in(file, e['playlist'], e['folder'])
                elif not self._api._is_in(e['old'], e['playlist']):      # then the upgrade reaches this playlist too, also when it asks something
                    self._api._put_in(e['old'], e['playlist'], None)
            return bool(e['old'] and self._api.upgrade([e['old']], e['playlist']))      # a text when something else was started just now
        except replace.Stop as why:
            if replace.is_closed():                 # otherwise it was opened just now
                self._failed(e, file, str(why))
        except replace.NotThere as why:
            self._failed(e, file, str(why) or "It isn't in your rekordbox library")
        except OSError as why:
            self._failed(e, file, files.went_wrong(why))
        except Exception as why:                    # like a file that can't be read. The others still go in
            self._failed(e, file, f'Nothing was changed: {why}')
        return True

    def _failed(self, e, file, why):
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
