"""What the list shows after one check, and how it changes when a track is replaced or put back."""
import contextlib
import itertools
import os
import threading

import files
import settings
from check import realquality as q
from check.checked import about

LIBRARY = 'your rekordbox library'      # what the page calls it too. Anything else is the path of a folder


def _texts(x):
    return isinstance(x, list) and all(isinstance(t, str) for t in x)


def _fine(c):
    """Whether this can be a change that now_is() or comes() wrote down. The file may be damaged."""
    with contextlib.suppress(KeyError, TypeError, ValueError):
        if not isinstance(c['library'], str) or not _texts(c['lists']) or not isinstance(c['added'], bool) or 'group' in c and not isinstance(c['group'], str):
            return False
        if c['how'] == 'Added':
            return _texts(c.get('kept', [])) and (c['old'], c['stamp'], c['lost']) == ('', None, []) and len(c['places']) < 2 and all(isinstance(p, str) and type(n) is int for p, n in c['places'])
        return (os.path.isabs(c['old']) and '\0' not in c['old'] and c['old'].lower().endswith(q.AUDIO) and c['how'] in ('Replaced', 'Converted', 'Same')
                and (c['stamp'] is None or [type(n) for n in c['stamp']] == [int, int])
                and all(isinstance(p, str) and type(n) is int and isinstance(was, str) and isinstance(taken, bool) for p, n, was, taken in c['places'])
                and all(files.same(path, c['old']) and _texts(lists) for path, lists in c['lost']))
    return False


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
        self.left_out = []                      # tracks of the library that were replaced and are in no playlist
        self.changes = before.changes if before else {}     # new file -> what it replaced in this library, for Undo. The last one is at the end
        self.added = before.added if before else set()      # new files that we put into the collection
        self._checked = None                    # the results of earlier checks

    def check(self, find, checked):
        """find(self) -> {path: extra facts about that track}, playlists. checked: the results of earlier checks"""
        self._checked = checked
        try:
            found, playlists = find(self)
            self.paths.update(found)
            self.total, self.playlists = len(found), playlists
            if self.folder == LIBRARY:          # first what was replaced, because the new ones tell what they were before
                for r in self._results({path for changes in self.changes.values() for c in changes for path, _ in c['lost']}):
                    self._keep_old(r)
            for r in self._results(found):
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

    def _results(self, paths):
        """Of the check, with what the owner said. Those that nobody has to read come first."""
        checked = self._checked
        stamps, known = {p: files.stamp(p) for p in paths}, checked.tracks()
        gone = [q.result(p, q.MISSING, f'This file is gone. It was at {p}') for p, s in stamps.items() if not s]
        same = {p: dict(known[p][1]) for p, s in stamps.items() if s and p in known and known[p][0] == s}
        for r in itertools.chain(gone, same.values(), q.scan([p for p, s in stamps.items() if s and p not in same], self.stop)):
            if r['path'] not in same and r['verdict'] not in (q.MISSING, q.ERROR):
                checked.add(stamps[r['path']], r)
            if q.complete(r):
                r['said'] = checked.said(r['path'])
            yield r

    def _keep_old(self, r):
        """A track that was replaced isn't in the list, but it can be played and come back. r: the result of its check"""
        self.paths.add(r['path'])
        self.rows[r['path']] = {**r, **about(r['path'], r), 'lists': []}

    def recall(self):
        """Adds the changes of this library from before the app was closed. What is damaged counts as not there."""
        for new, was in files.load(settings.beside('undo.json')).items():
            if new not in self.changes and isinstance(was, list):
                self.changes[new] = [c for c in was if _fine(c) and files.same(c['library'], self.library or '')]
                if any(c['added'] for c in self.changes[new]):
                    self.added.add(new)

    def _write(self, new):
        """What can be taken back from this file. Without it, Undo is only there until the app is closed."""
        path = settings.beside('undo.json')
        was = files.load(path).get(new)
        others = [c for c in was if _fine(c) and not files.same(c['library'], self.library)] if isinstance(was, list) else []
        with contextlib.suppress(OSError):
            files.save(path, **{new: others + self.changes[new] or None})

    def say(self, path, what):
        """The owner's answer about a track. what: 'good', 'fake', or '' to take it back. -> what is different in its rows now. [] is for
        a track that can't be marked"""
        rows = [r for r in list(self.rows.values()) if files.same(r['path'], path) and q.complete(r)]
        for r in rows:
            r['said'] = what
            r.update(state=q.state(r), bars=q.bars(r))
        return [{k: r[k] for k in ('path', 'said', 'state', 'bars')} for r in rows]

    def now_is(self, old, fresh, added, places, how, doubt='', group=''):
        """After a change. fresh: the result for the new file. how: 'Replaced', 'Converted' or 'Same'. doubt: like in Api._swap()"""
        new, results = fresh['path'], self.results
        self.paths.add(new)
        if added:
            self.added.add(new)
        lists, same = {p for p, *_ in places}, [r for r in results if files.same(r['path'], old)]
        there = next((r for r in results if files.same(r['path'], new)), None)
        c = dict(library=self.library, old=old, stamp=files.stamp(old), now=files.stamp(new), how=how, lists=sorted(lists), places=[list(p) for p in places],
                 lost=[[old, sorted(lists)]], added=new in self.added, **({'doubt': doubt} if doubt else {}), **({'group': group} if group else {}))
        if not same:                            # the check was stopped before it came to this one
            self._change(new, c)
            return
        if not there:
            there = {**fresh, **about(new, fresh),
                     **({'lists': []} if 'lists' in same[0] else {'folder': same[0]['folder']})}
            results.append(there)
            self.rows[new] = there
        lost = []
        for r in same:                          # more than one when rekordbox has it as Song.wav and as SONG.wav
            r['back'] = False
            lost.append([r['path'], sorted(lists & set(r.get('lists', lists)))])
            self._in(r, minus=lists)
            if not r.get('lists'):
                results.remove(r)
        self._in(there, plus=lists)
        for playlist, _, _, taken in places:
            tracks = self._tracks(playlist)
            tracks[:] = [there['path'] if files.same(t, old) else t for t in tracks if taken or not files.same(t, old)]
        self._change(there['path'], {**c, 'lost': lost})
        self._can_undo(there)
        self.news.append(dict(old=old, new=added, how=how, rows=[*(r if r in results else {**r, 'away': True} for r in same), there]))

    def _change(self, new, c):
        self.changes.setdefault(new, []).append(c)
        self._write(new)

    def comes(self, fresh, place, added, group='', below='', kept=()):
        """After a track was put in that takes the place of no other one. fresh: the result for its file. place: the playlist and the number
        in it, or None when it only went into the collection. added: whether it wasn't in the collection before.
        below: the track that it is right below, otherwise it's at the end. kept: the files that keep their cues until it has them too"""
        new, lists = fresh['path'], {place[0]} if place else set()
        self.paths.add(new)
        if added:
            self.added.add(new)
        c = dict(library=self.library, old='', stamp=None, how='Added', lists=sorted(lists), places=[list(place)] if place else [], lost=[], added=new in self.added,
                 **({'group': group} if group else {}), **({'kept': list(kept)} if kept else {}))
        if self.folder != LIBRARY:                  # the next check of the library shows it, and then Undo is there too
            self._change(new, c)
            return
        r = next((r for r in self.results if files.same(r['path'], new)), None)
        if not r:
            r = self.rows[new] = {**fresh, **about(new, fresh), 'lists': []}
            self.results.append(r)
        self._in(r, plus=lists)
        if place:
            tracks = self._tracks(place[0])
            tracks.insert(next((i + 1 for i, t in enumerate(tracks) if below and files.same(t, below)), len(tracks)), r['path'])
        self._change(r['path'], c)
        self._can_undo(r)
        self.news.append(dict(old='', new=added, rows=[r], **({'twin': below} if below else {})))

    def goes(self, r, c, left):
        """After the Undo of comes(). -> like put_back()"""
        self.changes[r['path']].remove(c)
        self._write(r['path'])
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
        self._write(new)
        still = {p for p, *_ in c['places'] if 'lists' not in r or p in r['lists']}      # where rekordbox took it out, nothing comes back
        places, back = [p for p in c['places'] if p[0] in still], []
        for path, lists in c['lost']:
            if path not in self.rows:           # the check was stopped before it came to this one
                self._keep_old(self._checked.result(path))
            back.append((self.rows[path], still & set(lists)))
        for playlist, number, _, taken in reversed(places):
            tracks = self._tracks(playlist)
            if taken:
                tracks[:] = [old if t == new else t for t in tracks]
            else:
                tracks.insert(number - 1, old)
        self._in(r, minus={p for p, _, _, taken in places if taken})
        for was, lists in back:
            was['back'] = True                  # so that the button for all of them leaves it alone
            self._in(was, plus=lists)
            self._can_undo(was)
            if was not in results:
                results.append(was)
        if left or 'lists' not in r:
            results.remove(r)
            self.added.discard(new)
        self._can_undo(r)
        return [r if r in results else {**r, 'away': True}, *(was for was, _ in back)]

    def _in(self, r, plus=(), minus=()):
        """Which playlists the track is in now, in their order."""
        if 'lists' in r:
            now = {*r['lists'], *plus} - {*minus}
            r['lists'] = [p['id'] for p in self.playlists if p['id'] in now]

    def _tracks(self, playlist):
        return next((p['tracks'] for p in self.playlists if p['id'] == playlist), [])

    def offered(self, new):
        """The changes that can be taken back: those whose old file is there, or was gone already at the time."""
        return [c for c in self.changes.get(new, []) if not c['stamp'] or files.stamp(c['old'])]

    def upgrades(self, new, seen=()):
        """The changes that put a better file in the place of a track, also when that one was converted or replaced afterwards."""
        for c in self.offered(new):
            if c['how'] == 'Replaced':
                yield c
            if c['how'] != 'Added' and c['old'] not in seen:
                yield from self.upgrades(c['old'], (*seen, new, c['old']))

    def went(self, gone=()):
        """These old files were deleted. -> the tracks in the list that are different now, and those that are gone have away"""
        gone = set(map(os.path.normcase, gone))
        rows = [{**r, 'away': True} for r in self.results if os.path.normcase(r['path']) in gone]
        self.results[:] = [r for r in self.results if os.path.normcase(r['path']) not in gone]
        for r in self.results:
            if r.get('undo'):
                before = dict(r)
                self._can_undo(r)
                if r != before:
                    rows.append(r)
        return rows

    def _can_undo(self, r):
        """For the page: how it got there, if it's better than what it was once, what it was before, and the playlists of each change that can
        be taken back. both: whether the last one is from Keep both.
        The path of the old one is '' when there is nothing to play."""
        changes = self.offered(r['path'])
        last = changes[-1] if changes else None
        group = [c for c in changes if last.get('group') and c.get('group') == last['group']] if last else []
        lead = next((c for c in reversed(group) if c['how'] != 'Added'), last)
        olds = {os.path.normcase(c['old']) for c in (group or ([last] if last else [])) if c['old']}
        was = lead and next((self.rows[path] for path, _ in lead['lost'] if path in self.rows), None)
        r.update(became=lead['how'] if lead else '', doubt=str(lead.get('doubt', '')) if lead else '', upgraded=any(self.upgrades(r['path'])),
                 undo=[c['lists'] for c in changes], both=bool(last and last.get('kept')), many=len(olds) > 1,
                 was=dict(name=was['name'], state=was['state'], path=was['path'] if files.stamp(was['path']) else '') if was else None)
