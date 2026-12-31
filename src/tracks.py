"""What the list shows after one check, and how it changes when a track is replaced or put back."""
import itertools
import threading

import files
from check import realquality as q
from check.checked import about

LIBRARY = 'your rekordbox library'      # what the page calls it too. Anything else is the path of a folder


class Tracks:
    """Every check gets a new one, so one that is still busy with an old check changes nothing in the new list.

    What is in it is always what another check would show: a track that was replaced only has the playlists that are left, without any
    it is gone, and the new one is a track of its own."""

    def __init__(self, folder='', before=None):
        """before: the list until now. Undo survives another check"""
        self.folder, self.results, self.paths, self.playlists = folder, [], set(), []
        self.rows = {}                          # path -> the result, also for tracks that were replaced
        self.found, self.news = [], []          # what the check found and what a run changed after that. The page has seen some of it
        self.total, self.state, self.error = 0, 'scanning' if folder else 'idle', ''
        self.stop = threading.Event()
        self.library = before and before.library    # the path of the rekordbox library that is read, and the only one that gets changed
        self.changes = before.changes if before else {}     # new file -> what it replaced, for Undo. The last one is at the end
        self.added = before.added if before else set()      # new files that we put into the collection

    def check(self, find, checked):
        """find(self) -> {path: extra facts about that track}, playlists. checked: the results of earlier checks"""
        try:
            found, playlists = find(self)
            self.paths.update(found)
            self.total, self.playlists = len(found), playlists
            stamps, known = {p: files.stamp(p) for p in found}, checked.tracks()
            gone = [q.result(p, q.MISSING, f'This file is gone. It was at {p}') for p, s in stamps.items() if not s]
            same = {p: dict(known[p][1]) for p, s in stamps.items() if s and p in known and known[p][0] == s}
            for r in itertools.chain(gone, same.values(), q.scan([p for p, s in stamps.items() if s and p not in same], self.stop)):
                if r['path'] not in same and r['verdict'] not in (q.MISSING, q.ERROR):
                    checked.add(stamps[r['path']], r)
                if q.complete(r):
                    r['said'] = checked.said(r['path'])
                r.update(found[r['path']], **about(r['path'], r))
                if self.folder == LIBRARY:
                    self._can_undo(r)
                self.rows[r['path']] = r
                self.results.append(r)
                self.found.append(r)
        except Exception as e:
            self.error = str(e)
        self.state = 'done'
        checked.save()

    def say(self, path, what):
        """The owner's answer about a track. what: 'good', 'fake', or '' to take it back. -> what is different in its rows now. [] is for
        a track that can't be marked"""
        rows = [r for r in list(self.rows.values()) if files.same(r['path'], path) and q.complete(r)]
        for r in rows:
            r['said'] = what
            r.update(state=q.state(r), bars=q.bars(r))
        return [{k: r[k] for k in ('path', 'said', 'state', 'bars')} for r in rows]

    def now_is(self, old, fresh, added, places, how):
        """After a change. fresh: the result for the new file. how: 'Replaced' or 'Converted'"""
        new, results = fresh['path'], self.results
        self.paths.add(new)
        if added:
            self.added.add(new)
        lists, same = {p for p, *_ in places}, [r for r in results if files.same(r['path'], old)]
        there = next((r for r in results if files.same(r['path'], new)), None)
        if not same:                            # the check was stopped before it came to this one
            return
        if not there:
            there = {**fresh, **about(new, fresh),
                     **({'lists': []} if 'lists' in same[0] else {'folder': same[0]['folder']})}
            results.append(there)
            self.rows[new] = there
        lost = []
        for r in same:                          # more than one when rekordbox has it as Song.wav and as SONG.wav
            r['back'] = False
            lost.append((r, lists & set(r.get('lists', lists))))
            self._in(r, minus=lists)
            if not r.get('lists'):
                results.remove(r)
        self._in(there, plus=lists)
        for playlist, _, _, taken in places:
            tracks = self._tracks(playlist)
            tracks[:] = [there['path'] if files.same(t, old) else t for t in tracks if taken or not files.same(t, old)]
        self.changes.setdefault(there['path'], []).append(dict(old=old, lists=lists, places=places, lost=lost, how=how))
        self._can_undo(there)
        self.news.append(dict(old=old, rows=[*(r if r in results else {**r, 'away': True} for r in same), there]))

    def comes(self, fresh, place, added):
        """After a track was put in that takes the place of no other one. fresh: the result for its file. place: the playlist and the number
        in it, or None when it only went into the collection. added: whether it wasn't in the collection before"""
        new, lists = fresh['path'], {place[0]} if place else set()
        self.paths.add(new)
        if added:
            self.added.add(new)
        c = dict(old='', lists=lists, places=[place] if place else [], lost=[], how='Added')
        if self.folder != LIBRARY:                  # the next check of the library shows it, and then Undo is there too
            self.changes.setdefault(new, []).append(c)
            return
        r = next((r for r in self.results if files.same(r['path'], new)), None)
        if not r:
            r = self.rows[new] = {**fresh, **about(new, fresh), 'lists': []}
            self.results.append(r)
        self._in(r, plus=lists)
        if place:
            self._tracks(place[0]).append(r['path'])
        self.changes.setdefault(r['path'], []).append(c)
        self._can_undo(r)
        self.news.append(dict(old='', new=added, rows=[r]))

    def goes(self, r, c, left):
        """After the Undo of comes(). -> like put_back()"""
        self.changes[r['path']].remove(c)
        for playlist, number in c['places']:
            tracks = self._tracks(playlist)
            here = [i for i, t in enumerate(tracks) if files.same(t, r['path'])]
            if here:                                # otherwise the owner took it out in rekordbox
                del tracks[min(here, key=lambda i: abs(i + 1 - number))]
            if len(here) < 2:
                self._in(r, minus={playlist})
        if left:
            self.results.remove(r)
            self.added.discard(r['path'])
        self._can_undo(r)
        return [r if r in self.results else {**r, 'away': True}]

    def can_leave(self, new):
        """Whether an Undo may take this file out of the collection again."""
        return new in self.added and not any(c['old'] == new for changes in self.changes.values() for c in changes)     # for the Undo of another track

    def put_back(self, r, c, left):
        """After an Undo. c: the change, one of self.changes. left: whether the new file is out of the collection. -> like Api.undo()"""
        new, old, results = r['path'], c['old'], self.results
        self.changes[new].remove(c)
        for n, (was, lists) in enumerate(c['lost']):        # there may have been another check since then
            c['lost'][n] = self.rows.setdefault(was['path'], {'lists': [], **was}), lists
            self.paths.add(was['path'])
            c['lost'][n][0]['back'] = True      # so that the button for all of them leaves it alone
        for playlist, number, _, taken in reversed(c['places']):
            tracks = self._tracks(playlist)
            if taken:
                tracks[:] = [old if t == new else t for t in tracks]
            else:
                tracks.insert(number - 1, old)
        self._in(r, minus={p for p, _, _, taken in c['places'] if taken})
        for was, lists in c['lost']:
            self._in(was, plus=lists)
            if was not in results:
                results.append(was)
        if left or 'lists' not in r:
            results.remove(r)
            self.added.discard(new)
        self._can_undo(r)
        return [r if r in results else {**r, 'away': True}, *(was for was, _ in c['lost'])]

    def _in(self, r, plus=(), minus=()):
        """Which playlists the track is in now, in their order."""
        if 'lists' in r:
            now = {*r['lists'], *plus} - {*minus}
            r['lists'] = [p['id'] for p in self.playlists if p['id'] in now]

    def _tracks(self, playlist):
        return next((p['tracks'] for p in self.playlists if p['id'] == playlist), [])

    def _can_undo(self, r):
        """For the page: how it got there, what it was before, and the playlists of each change that can be taken back."""
        changes = self.changes.get(r['path'], [])
        was = changes and changes[-1]['lost'] and changes[-1]['lost'][0][0]
        r.update(became=changes[-1]['how'] if changes else '', was=dict(name=was['name'], state=was['state']) if was else None,
                 undo=[sorted(c['lists']) for c in changes])
