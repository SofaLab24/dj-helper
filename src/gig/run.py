"""Gets a playlist ready for a gig: every track good enough, and in a format that the player takes. An upgrade of single tracks is the
same work, and only what comes from Soulseek is converted for it.

plan.py decides what happens to each track, and a Run does it. The work itself is somewhere else: soulseek/ looks for better versions,
convert.py converts, copies.py makes the copy, and api.py puts a file into the library. A Memory knows the new files from before.
Like everywhere, the music is only read.
"""
import contextlib
import json
import multiprocessing
import os
import threading
import time
import uuid

import files
import settings
from check import realquality as q
from library import replace

from . import convert, copies, plan

SPARE = "Nobody has it lossless, so it's an MP3 320 now"
GONE = 'The converted file is gone. Start again to make it once more'
OTHER = 'May be another version'
LEFT = "Your file is gone, so it isn't in the copy"
SKIPPED, LOGIN = 'Not searched, because you pressed Skip', 'Log in to Soulseek to look for a better one'
KEPT, KEPT_BOTH, WEEK = 'You kept the old one', 'You kept both', 7 * 86400     # what nobody had is worth another search after a week
SET = f'{KEPT_BOTH}. Set the cues'      # until the new file has as many as this one. The page knows it too
GIG = 'gig '                # how the groups of a Run begin, see Run._group(). Convert makes its own
LOOK, ASK = 3, .5           # seconds until it looks again if rekordbox is closed, and how far the search is


# ---------------------------------------------------------------- what it remembers

class Memory:
    """New files that belong to an old one, by the way they came: 'found' on Soulseek, or converted, which is the ending. 'same' is
    a found one whose sound was compared and is the same. 'chosen' is one that the owner wants, whatever the sound says. 'tried' has no new file, only why an upgrade leaves the old
    one out, and since when. None of them counts when a file has changed since."""

    def __init__(self, path):
        self._path, self._lock = path, threading.Lock()
        self._all = {}
        with contextlib.suppress(OSError):
            self._all = self._read()

    def _read(self):
        """-> {how: {old path: [stamp of the old file, new path, stamp of the new file]}}, and for 'tried' [stamp, why, when].
        OSError when it is there but can't be read"""
        try:
            return {how: {old: list(e) for old, e in found.items() if len(e) == 3 and isinstance(e[1], str)}
                    for how, found in files.read(self._path).items()}
        except (TypeError, AttributeError):         # damaged
            return {}

    @contextlib.contextmanager
    def _change(self):
        """OSError when it can't be read or saved. Then the change only counts until the app is closed, and the file stays as it was."""
        with self._lock, files.alone(self._path, 2):    # DJ Helper can be open twice
            busy = None
            try:
                self._all = self._read() or self._all
            except OSError as e:
                busy = e
            yield
            if busy:
                raise busy
            files.write(self._path, json.dumps(self._all))

    def get(self, old, how):
        """-> the new file, or None"""
        with self._lock:
            was, new, then = self._all.get(how, {}).get(os.path.normcase(old), (None, '', None))
        return new if then and files.stamp(new) == then and files.stamp(old) == was else None

    def then(self):
        """-> {new path without capitals: its stamps when it was found or converted}"""
        found = {}
        with self._lock:
            for how, entries in self._all.items():
                for _, new, then in entries.values() if how != 'tried' else ():
                    found.setdefault(os.path.normcase(new), []).append(then)
        return found

    def downloaded(self):
        """-> the files that were found on Soulseek for a track, without capitals. Also those that are gone or have changed since"""
        with self._lock:
            return {os.path.normcase(new) for _, new, _ in self._all.get('found', {}).values()}

    def keep(self, old, how, new):
        with self._change():
            self._all.setdefault(how, {})[os.path.normcase(old)] = [files.stamp(old), new, files.stamp(new)]
            if how == 'found' and self._all.get('tried', {}).get(os.path.normcase(old), (None, ''))[1].startswith('Nobody'):
                del self._all['tried'][os.path.normcase(old)]       # somebody has it now

    def forget(self, old):
        """The file that was found for it is the wrong one."""
        with self._change():
            for how in ('chosen', 'found'):
                self._all.get(how, {}).pop(os.path.normcase(old), None)

    def tried(self, path):
        """-> why an upgrade leaves this track out: the owner kept it, or nobody had a better one in the last week. Or ''"""
        with self._lock:
            e = self._all.get('tried', {}).get(os.path.normcase(path))
        return e[1] if e and self._counts(e) and files.stamp(path) == e[0] else ''

    def kept(self, path):
        """Whether the owner kept this one, so that a gig doesn't ask again. Not when it's gone, because then there is nothing to keep"""
        return self.tried(path).startswith('You kept') and files.stamp(path) is not None

    @staticmethod
    def _counts(e):
        _, why, when = e
        return why.startswith('You kept') or why.startswith('Nobody') and isinstance(when, (int, float)) and 0 <= time.time() - when <= WEEK

    def rest(self, path, why):
        """An upgrade leaves this track out from now on, see tried(). why: '' when it counts again"""
        with self._change():
            tried = {p: e for p, e in self._all.get('tried', {}).items() if self._counts(e)}
            tried.pop(os.path.normcase(path), None)
            self._all['tried'] = {**tried, **({os.path.normcase(path): [files.stamp(path), why, time.time()]} if why else {})}

    def follow(self, before, now):
        """This file was moved."""
        with self._change():
            a, b = os.path.normcase(before), os.path.normcase(now)
            for how, found in self._all.items():
                if a in found:
                    was, *rest = found.pop(a)
                    found[b] = [files.stamp(now) if how == 'tried' else files.followed(was, now), *rest]
                for e in found.values():
                    if os.path.normcase(e[1]) == a:
                        e[1:] = now, files.followed(e[2], now)


# ---------------------------------------------------------------- doing it

class _Failed(Exception):
    """Why it can't go on, for the screen."""


class _Track:
    def __init__(self, r, do, place, olds=(), also=None):
        self.place = place          # the playlist where the button was
        self.path, self.r, self.do = r['path'], dict(r), do     # r: the file that is in the playlist now. do: what the plan said.
                                    # A copy, so that an answer in the list doesn't change what is just being done
        self.olds, self.also = [dict(x) for x in olds], also    # olds: the other files replaced by this winner. also: playlist to add to
        self.new, self.sure = None, False       # the result for a better version, and whether it may be used
        self.none = ''              # why there is no better version
        self.doubt = ''             # the owner chose it, but it may be another recording
        self.mine = None            # when new is a file that the owner had already: the paths of all files that are the same recording
        self.unfit = set()          # files of the owner that turned out to be no use
        self.broken = False         # the file that goes along can't be converted
        self.ask = ''               # what the owner has to decide: 'sound', 'new' or 'same'
        self.kept = self.told = self.done = False       # whether the owner kept the old one, whether outcomes() had it, and whether Same finished
        self.cues = self.agreed = ''        # what the owner should know about them, and what was agreed to
        self.about, self.fine = {}, {}      # the same by file, for the last question and for what was agreed to: path -> what it has
        self.most, self.target = '', ''     # for Keep both: the file with the most cues, and the new one that should get them
        self.below = None                   # where the new one goes then: the file above it, and the playlist
        self.state, self.text = 'waiting', ''
        if do == 'ask':
            self.ask, self.state, self.text = 'sound', 'ask', r['reason']


class Run:
    """One playlist, or an upgrade of some tracks. For that one, playlist is only the place where the owner pressed the button.
    state: 'working', 'rekordbox' while it waits until that is closed, 'almost' while only the owner is left to decide something,
    'done', 'stopped' or 'failed'. api: the Api of api.py, which has the library, the finder and the copies.
    alone: this time without Soulseek"""

    def __init__(self, api, playlist, tracks, goal, alone=False, also=None):
        self.alone = alone
        self._api, self._id, self._goal, self.name = api, playlist['id'], goal, playlist['name']
        self._order, self._tracks = [], {}
        for item in tracks:
            r, olds = item if self.same() else (item, ())
            key = os.path.normcase(r['path'])
            self._order.append(key)
            self._tracks.setdefault(key, _Track(r, plan.what(r, goal), self._id, olds, (also or {}).get(r['path'])))
        for t in self._all():
            if t.do == 'find' and not self.upgrades() and api._memory().kept(t.path):
                t.none = t.text = api._memory().tried(t.path)       # do stays, so that the last page lists it
        self._yours = api._yours() if not self.same() else None     # the better files that the owner has, as they were at the start
        self._groups = {}                           # new file -> what makes all of its changes in this run one Undo
        self._prepared = set()                      # the tracks whose file from the owner is converted
        self._lock, self._stop, self._again = threading.Lock(), multiprocessing.Event(), False
        self._wake = threading.Event()              # set when something changed, so that nobody sleeps on, see _sleep()
        self._making = None                         # the copy
        self.stays = []                             # files in its folder that may be another recording now
        self._dropped = set()                       # the files of tracks that the owner stopped, see drop()
        self._ending = None                         # the last one of them, while something is still done with it
        self.puts = []                              # what a gig put into the library, like in activity.without()
        self.written = []                           # its entries in Activity, once it's done
        self.gone = False                           # whether its copy was deleted, or something that it put into the library was taken back
        self._skipped = None                        # the track where the owner pressed Skip
        self._whole = goal['sound'] == plan.WHOLE
        self.login = False                          # whether it failed because of the login
        self.state, self.text = 'working', ''
        self.folder = api._copies().called(self._id, self.name, plan.kind(goal)) if goal['into'] == plan.COPY else ''

    # ------------------------------------------------ for the window

    def working(self):
        return self.state in ('working', 'rekordbox')

    def stopping(self):
        return self._stop.is_set() and self.working()

    def upgrades(self):
        return self._goal['sound'] == plan.UPGRADE

    def same(self):
        return self._goal['sound'] == plan.SAME

    def converts(self):
        return self.same() and any(not t.olds for t in self._all())

    def _single(self):
        return self._goal['sound'] in (plan.UPGRADE, plan.SAME)

    def join(self, tracks, place=None, also=None):
        """More of them for an upgrade or Same file everywhere. -> the state it was in: after 'almost' somebody has to start work() again, and when it was
        over, nothing joined"""
        with self._lock:
            was = self.state
            if self.working() or was == 'almost':
                had = self._tracks if self.working() else {key: t for key, t in self._tracks.items() if t.ask}
                more = {}
                for item in tracks:
                    r, olds = item if self.same() else (item, ())
                    more[os.path.normcase(r['path'])] = _Track(r, plan.what(r, self._goal) if self.same() else 'find', place, olds, (also or {}).get(r['path']))
                self._yours = self._api._yours() if not self.same() else None
                self._dropped -= {*more}
                self._tracks = {**had, **{key: t for key, t in more.items() if key not in had or had[key].state == 'ready'}}
                self.state, self._again = 'working' if was == 'almost' else was, True
                self._wake.set()
            return was

    def place(self, path):
        """The playlist where the button was, for this track."""
        t = self._tracks.get(os.path.normcase(path))
        return t.place if t else self._id

    def outcomes(self, state, text):
        """For Activity: the tracks of an upgrade or Same file everywhere that are finished since the last time, each of them once. Those that went into the library
        were written down right then, and so was what _settle() finished. state, text: how the run ends"""
        return [e for t in self._all() if not (t.told or state == 'stopped' and t.state != 'ready' or t.ask and state != 'failed')
                for e in self._outcome(t, t.state == 'ready', text)]

    def _outcome(self, t, ready, text=''):
        """-> its entry for Activity, or nothing. into says that it was only a download, also when it didn't work. ready: otherwise text says why it isn't"""
        t.told, loose = True, self._goal['into'] == plan.LOOSE
        new = t.new if ready and loose else None
        why = '' if new else t.none or (t.text if ready else text)
        if t.kept or t.done or t.r['path'] != t.path or not (new or why):
            return []
        return [dict(what=('same' if t.olds else 'convert') if self.same() else 'upgrade', state='done' if new else 'failed', name=os.path.splitext(os.path.basename(t.path))[0], place=t.place,
                     was=q.bars(t.r), now=q.bars(new) if new else '', path=new['path'] if new else t.path, text=why, into=plan.LOOSE if loose else '')]

    def searches(self):
        """Whether something has to be found that isn't there yet."""
        return any(t.do == 'find' and not t.none and not self._mine(t) and not ((r := self._api._found_before(t.path)) and plan.settles(r, self._goal) and self._helps(t, r)) for t in self._all())

    def has(self, path):
        """Whether the owner has a better file already, when this track is a fake."""
        t = self._track(path)
        return bool(self._yours({**t.r, 'said': 'fake'}, self._goal, t.unfit))

    def status(self):
        """tracks: only those with something to do or to know. target: after Keep both, the file that should get the cues. do: like in plan.what(). state: waiting, looking, downloading or checking like in
        soulseek/, converting, ask, or ready. ask: 'sound' for Good or Fake, 'new' for Use new or Keep old. new: the better
        version, or what took the place of the track. text: what the owner should know. folder: what the copy is called, from the start.
        kind: what it's for. login: only a new login helps. place: the playlist where the button was
        stays: how many files in the folder of the copy aren't part of it anymore, because they may be another recording.
        'stopping' is the last one that the owner stopped, as long as this still cleans up and nothing else can start"""
        tracks, ending = [t for t in self._all() if t.do or t.olds or t.text], self._ending if self.working() and not self._unfinished() else None
        def same_extra(t):
            now_bars = '3' if q.bars(t.r) == '3' else '2'
            worst = min(t.olds, key=lambda o: ('broken', 'fake', 'unsure', 'low', 'good').index(q.state(o))) if t.olds else t.r
            was = q.bars(worst)
            return dict(olds=[o['path'] for o in t.olds], target=t.target, as_='AIFF' if now_bars == '3' else 'MP3 320', was='' if was == now_bars else was)
        rows = [dict(path=t.path, place=t.place, do=t.do, state='stopping' if t is ending else 'ready' if self._finished(t) else t.state, text=t.text, ask=t.ask,
                     new=t.new['path'] if t.new else t.r['path'] if t.r['path'] != t.path else '',
                     **(same_extra(t) if self.same() else {})) for t in [*tracks, *([ending] if ending else [])]]
        return dict(state=self.state, text=self.text, playlist=self._id, name=self.name, goal=self._goal, folder=self.folder,
                    kind=plan.kind(self._goal) if self.folder else '', login=self.login, stays=len(self.stays),
                    done=sum(r['state'] == 'ready' for r in rows), total=len(rows), tracks=rows)

    def _unfinished(self):
        return [t for t in self._all() if t.state != 'ready' and not t.ask]

    def _finished(self, t):
        making = self._making                       # work() may end it right now
        return t.state == 'ready' or bool(making and self._do(t)[0]['path'] in making.ready)

    def stop(self):
        """What an upgrade or Same file everywhere asked can still be answered after this."""
        self._end(None if self._single() else ('stopped', ''))

    def drop(self, path):
        """Ends only this track of an upgrade or Same file everywhere, and the others go on. Not when it's in the playlists already, or has a question.
        Nobody may put a file into the library meanwhile, so that nothing is left halfway"""
        with self._lock:
            key = os.path.normcase(path)
            t = self._tracks.get(key)
            if not t or not self._single() or not self.working() or t.ask or t.state == 'ready':
                return
            del self._tracks[key]                   # whatever is still done with it doesn't count anymore, see _counts()
            self._dropped.update((key, os.path.normcase(t.r['path'])))
            self._again = True
            self._ending = None if self._unfinished() else t
            if self.state == 'rekordbox' and not self._left():      # nothing waits for that now
                self.state, self.text = 'working', ''
            self._wake.set()

    def leave(self):
        """Something else starts, or the app closes: nobody can answer anymore."""
        self._end(('failed', 'Not answered'))

    def _end(self, almost):
        """almost: what outcomes() gets when only answers are missing. None: it goes on waiting for them"""
        with self._lock:
            if self.working():
                self._stop.set()
                self._wake.set()
                if making := self._making:
                    making.stop()
            elif self.state == 'almost' and almost:
                self._api._ended(self, *almost)
                self.state = 'stopped'

    def _track(self, path):
        key = os.path.normcase(path or '')
        if key in self._tracks:
            return self._tracks[key]
        return next((t for t in self._all() if any(os.path.normcase(o['path']) == key for o in t.olds)), None)

    def asks(self, path, answer):
        t = self._track(path)
        return bool(t and t.ask) and self.state in ('working', 'rekordbox', 'almost') and answer in (('good', 'fake') if t.ask == 'sound' else ('use', 'keep'))

    def needs(self):
        """The files that it may still use after an answer."""
        return [p for t in self._all() if t.ask and self.state in ('working', 'rekordbox', 'almost')
                for p in (t.path, t.r['path'], *(o['path'] for o in t.olds), *([t.new['path']] if t.new else []), *(t.mine or []))]

    def works_on(self, path):
        t = self._track(path)
        return bool(t) and t.state != 'ready' and t.ask != 'sound' and self.working()

    def heard(self, path):
        """-> the file that is there now for a track that was good or fake for the owner in this gig, or None when that can't be taken back here"""
        t = self._tracks.get(os.path.normcase(path or ''))
        there = self.state in ('working', 'rekordbox', 'almost') or self.state == 'done' and not self.gone
        return t.r['path'] if t and there and t.do == 'ask' and t.ask != 'sound' else None

    def take_back(self, path):
        """Good or Fake was wrong, so it asks again. -> like answer()"""
        key = os.path.normcase(path)
        if key == self._skipped:
            self.alone, self._skipped = False, None
        with self._lock:
            t = self._tracks[key]                   # a new one, so that whatever is still done with the old one doesn't count, see _counts()
            self._tracks[key] = _Track({**t.r, 'said': ''}, 'ask', t.place)
            goes_on, self._again = not self.working(), True
            self._wake.set()
            if goes_on:
                self.state = 'working'
        return goes_on

    def follow(self, before, now):
        """This file was moved."""
        a, b = os.path.normcase(before), os.path.normcase(now)
        for t in self._all():
            t.path = now if os.path.normcase(t.path) == a else t.path
            if os.path.normcase(t.r['path']) == a:
                t.r = {**t.r, 'path': now}
            if t.new and os.path.normcase(t.new['path']) == a:
                t.new = {**t.new, 'path': now}
        self._order = [b if key == a else key for key in self._order]
        self._tracks = {b if key == a else key: t for key, t in self._tracks.items()}
        self._skipped = b if self._skipped == a else self._skipped
        self._dropped = {b if key == a else key for key in self._dropped}

    def answer(self, path, answer, alone=False, place=None):
        """alone: from now on without Soulseek. place: the playlist where Keep both was pressed. -> whether work() has to be started again for it"""
        t = self._track(path)
        if alone and not self.alone:
            self.alone, self._skipped = True, os.path.normcase(t.path)
        if t.ask == 'same':
            if answer == 'keep':
                target = self._made(t) if self._do(t)[1] in plan.ENDINGS else t.r
                if target and self._lists(target['path']):
                    self._kept(t, target['path'])
                else:                               # it has to be converted, or is in no playlist
                    lists = self._lists(t.most)
                    t.below = t.most, place if place in lists else next(iter(lists), None)
            else:
                t.sure, t.agreed = True, t.cues
                for o in t.olds or [t.r]:
                    self._wanted(o['path'])
            with self._lock:
                t.ask, t.text = '', SET if t.kept else ''
                t.state = 'ready' if t.state == 'ready' else 'waiting'
                goes_on, self._again = self.state == 'almost', True
                self._wake.set()
                if goes_on:
                    self.state = 'working'
            return goes_on
        if answer == 'keep' and t.new:
            self._rest(t, KEPT)
        if answer == 'use':
            t.sure, t.agreed, t.fine = True, t.cues, t.about
            if t.new:
                self._remember(t.path, 'chosen', t.new['path'])
                self._wanted(t.path)
        elif answer == 'keep' and (t.cues or not t.new):    # it can't be converted either without losing the cues
            t.none = '' if t.new else t.none
            t.new, t.state = None, 'ready'
        elif answer == 'keep':
            t.new, t.none = None, KEPT
        else:
            t.r = {**t.r, 'said': answer}
        t.kept = answer == 'keep'
        with self._lock:
            t.ask, t.text = '', t.none or (KEPT if answer == 'keep' else '')
            t.state = 'ready' if t.state == 'ready' else 'waiting'
            goes_on, self._again = self.state == 'almost', True
            self._wake.set()
            if goes_on:
                self.state = 'working'
        return goes_on

    def _wanted(self, path):
        """An upgrade doesn't leave it out anymore. The reminder to set the cues stays until the new file is in, because the owner can still stop it."""
        if self._api._memory().tried(path) != SET:
            self._rest_path(path, '')

    def _lists(self, path):
        """The playlists that this file is in now."""
        return (self._api._list.rows.get(path) or {}).get('lists') or []

    def _kept(self, t, target):
        """After Keep both: every other file of the track waits until this one has the cues."""
        for r in (t.r, *t.olds):
            if not files.same(r['path'], target):
                self._rest_path(r['path'], SET)
        t.target, t.kept, t.state = target, True, 'ready'

    def says(self, path, why):
        """The reason of a finished track is another one now, or '' when it counts again."""
        t = self._track(path)
        if t and t.state == 'ready':
            t.text = why

    # ------------------------------------------------ the work

    def _all(self):
        return list(self._tracks.values())          # a copy, because more can join

    def _counts(self, t):
        """Not when its answer was taken back, or the owner stopped it."""
        return self._tracks.get(os.path.normcase(t.path)) is t

    def _do(self, t):
        """-> the result for the file that goes along, and what has to happen to it"""
        if t.new and t.sure:
            do = plan.what(t.new, self._goal, found=True, mine=t.mine is not None)
            return t.new, '' if t.broken or do == 'find' else do
        return t.r, plan.what({**t.r, 'broken': t.broken}, self._goal, bool(t.none))

    def _mine(self, t):
        """-> like Api._yours(). Not when a version was just chosen for it, which also goes into another playlist"""
        return None if t.also else self._yours(t.r, self._goal, t.unfit)

    def _drop(self, t):
        """The file of the owner is no use after all, so the next one gets its turn, or a search."""
        t.unfit.add(t.new['path'])
        t.new, t.mine, t.sure, t.broken, t.state, t.text = None, None, False, False, 'waiting', ''

    def _missing(self):
        """What has to be found now."""
        return [t for t in self._all() if t.state != 'ready' and not t.ask and not t.new and self._do(t)[1] == 'find']

    def _remember(self, old, how, new):
        with contextlib.suppress(OSError):          # then it's found or converted again, some other time
            self._api._memory().keep(old, how, new)

    def _rest(self, t, why):
        self._rest_path(t.path, why)

    def _rest_path(self, path, why):
        with contextlib.suppress(OSError):          # then it only counts until the app is closed
            self._api._memory().rest(path, why)

    def work(self):
        """Takes as long as it takes. What needs no answer gets finished, and answers that come meanwhile count."""
        try:
            while True:
                self._again, self._ending = False, None
                self._find()
                if not self._stop.is_set():
                    self._copy() if self._goal['into'] == plan.COPY else self._here()
                with self._lock:
                    if not self._stop.is_set() and (self._again or self._missing()):    # one that couldn't be converted has to be found
                        continue
                    if self._stop.is_set() and self._single() and any(t.ask for t in self._all()):     # only what it asked is left
                        self._stop.clear()
                        self._tracks = {key: t for key, t in self._tracks.items() if t.ask or t.state == 'ready'}
                    state = 'stopped' if self._stop.is_set() else 'almost' if any(t.ask for t in self._all()) else 'done'
                    self._api._ended(self, state, '')
                    self.state, self.text = state, ''
                    return
        except _Failed as e:
            self.text = str(e)
        except convert.NoSpace as e:
            self.text = f'There is not enough space on the disk. It needs {e.need / 1e9:.1f} GB, and {e.free / 1e9:.1f} GB are free'
        except Exception as e:
            self.text = f'It could not be finished: {getattr(e, "strerror", None) or e}'
        finally:
            self._api._checked.save()               # the results of the new files, so that the plan knows them the next time
        self._api._ended(self, 'stopped' if self._stop.is_set() else 'failed', self.text)
        self.state = 'failed'

    # ------------------------------------------------ better versions

    def _find(self):
        """First what the owner has, then what was found before, then a search. An MP3 from before only counts when that brings nothing lossless."""
        spare = {}
        for t in self._all():                       # the Skip may be taken back by now, or the owner logged in
            if t.none in (SKIPPED, LOGIN) and not self.alone and not self.upgrades():
                t.none, t.text, t.state = '', '', 'waiting'
        self._take_mine()
        for t in self._missing():
            new = self._api._memory().get(t.path, 'found')
            if new and not self._stop.is_set():
                if self._whole and not plan.settles(self._api._checked.result(new), self._goal):
                    spare[t.path] = new
                else:
                    self._take(t, new)
        self._search(spare)
        for t in self._all():
            if t.path in spare and not t.new and not t.ask and not self._stop.is_set():
                self._take(t, spare[t.path])

    def _take_mine(self):
        for t in self._missing():
            while not t.new and not self._stop.is_set() and (mine := self._mine(t)):
                self._take(t, mine[0]['path'], mine)

    def _search(self, spare):
        """spare: the tracks for which only a lossless file helps, because an MP3 is there already"""
        left = {t.path: t for t in self._missing()}
        if not left or self._stop.is_set():
            return
        if self.upgrades():
            self._prepare()                         # the disk may be full, and then there is no need to search
            if self._stop.is_set():
                return
        if self.alone or not self._api._logged_in():
            for t in left.values():
                t.none = t.text = SKIPPED if self.alone else LOGIN
            return
        finder = self._api._soulseek()
        self._api._find_better([{**t.r, 'path': t.path, 'lossless': self._picky(t) or t.path in spare} for t in left.values()],      # t.r may be converted by now
                               self._useless, self._goal['sound'] == plan.SMALL)
        while True:
            s = finder.status()                     # it may be busy with new tracks after this
            over = not s['better'] and (s['done'] >= s['total'] or s['state'] not in ('connecting', 'working', 'pausing'))
            s = finder.status()                     # it may have finished one in between
            if back := [path for path, t in left.items() if not self._counts(t)]:
                for path in back:
                    del left[path]
                if not left:                        # nobody needs the search anymore
                    self.state, self.text = 'working', ''
                    return finder.stop_better()
                for path in back if self.upgrades() else ():        # a gig may still want it
                    finder.stop_better(path)
            for row in s['tracks']:
                t = left.get(row['path'])
                if not t:
                    continue
                t.state, t.text = row['state'], row['text']
                if row['state'] == 'found':
                    del left[t.path]
                    self._remember(t.path, 'found', row['new'])
                    if not self._stop.is_set():
                        self._take(t, row['new'])
                        if not t.new:
                            t.none = t.text = self._nobody(t)
                            self._searched(t, spare)
                elif row['state'] in ('not found', 'only fakes'):
                    del left[t.path]
                    t.none = t.text = self._nobody(t) + (f'. {row["text"]}' if row['text'][:1].isdigit() else '')      # like "2 not good enough"
                    t.state = 'waiting'
                    self._searched(t, spare)
            if self._stop.is_set():
                return finder.stop_better()
            if self.upgrades():
                self._take_mine()                   # of those that joined
                for path in [path for path, t in left.items() if t.new]:
                    del left[path]
            for t in self._missing() if self.upgrades() else ():        # the new tracks bring some too, and nobody has to look for those
                if new := self._api._memory().get(t.path, 'found'):
                    self._take(t, new)
                    if t.new:
                        left.pop(t.path, None)
            if over:
                break
            if self.alone:                          # the owner doesn't want to wait for Soulseek
                finder.stop_better()
                s['text'] = 'Soulseek could not be reached'
                break
            try:
                waits = self._soon() if self.upgrades() else ''
            except Exception:
                finder.stop_better()
                raise
            self._tells(waits, s['text'] if s['state'] == 'pausing' else '')
            self._sleep(ASK)
        self.state, self.text = 'working', ''
        if s['state'] == 'stopped' and s['done'] < s['total']:      # by somebody else, like logging out
            self._stop.set()
        elif s['done'] < s['total'] and (s['state'] == 'login' or self.upgrades()):
            self.login = s['state'] == 'login'
            raise _Failed(s['text'])
        elif s['done'] < s['total']:                # a gig gets ready anyway, and the next Start looks for them again
            for t in left.values():
                t.none = t.text = s['text'] or self._nobody(t)
                t.state = 'waiting'
        else:
            for t in left.values():                 # nobody knows what became of them
                t.none, t.state = t.text or self._nobody(t), 'waiting'

    def _searched(self, t, spare):
        """Nobody has a better one. An upgrade doesn't have to search again, if it would have looked for the same: a gig also looks for good
        tracks that won't play, and only for a lossless one of a fake when an MP3 is there already."""
        if self._counts(t) and (self.upgrades() or (not t.broken if self._whole and self._picky(t) else q.state(t.r) in ('fake', 'low', 'broken') and t.path not in spare)):
            self._rest(t, self._nobody(t))

    def _picky(self, t):
        return plan.picky(t.r, self._goal)

    def _nobody(self, t):
        return 'Nobody has it lossless' if self._picky(t) and (self._whole or q.state(t.r) == 'good') else 'Nobody has a better one'

    def _useless(self, r):
        return plan.useless(r, self._goal)

    def _helps(self, t, r):
        return plan.helps(t.r, r, self._goal)

    def _take(self, t, new, mine=None):
        """A better version is here. Is it the same recording? mine: from _mine()"""
        r = self._api._checked.result(new)
        if not (plan.helps(t.r, r, self._goal, mine=True) if mine else self._helps(t, r)):        # it was found for another player, or is damaged by now
            if mine:
                t.unfit.add(new)
            return
        t.mine = mine[2] if mine else None
        t.new, t.broken, t.state, t.text = r, False, 'waiting', ''
        if not mine:
            self._remember(t.path, 'found', new)
        t.state, doubt, chosen = 'checking', '', self._api._memory().get(t.path, 'chosen') == new
        if self._goal['into'] != plan.LOOSE and not (mine and mine[1]) and self._api._memory().get(t.path, 'same') != new:
            if not os.path.isfile(t.path):
                doubt = 'Your old file is gone, so there is nothing to compare. Listen to the new one first'
            elif not self._api._same(t.path, new):
                doubt = f'{OTHER}. Listen before you use it'
            else:
                self._remember(t.path, 'same', new)
        t.doubt, doubt = OTHER if doubt and chosen else '', '' if chosen else doubt     # chosen in a search: it's only said next to Undo
        t.sure, t.state = not doubt, 'waiting'
        if self._whole and q.bars(r) != '3':        # t.none says why, when that wasn't a search
            t.none = t.text = SPARE if not t.none or t.none.startswith(self._nobody(t)) else t.none
        if doubt:
            with contextlib.suppress(replace.Stop, replace.NotThere):       # rekordbox is open: it asks for them later
                t.cues = self._cued(t, t.path) if self._goal['into'] == plan.HERE else ''
            self._ask(t, '. '.join(filter(None, (t.cues, doubt))))

    def _ask(self, t, text):
        t.ask, t.state, t.text = 'new', 'ask', text

    # ------------------------------------------------ into a copy

    def _copy(self):
        """All of it, also the tracks that wait for an answer: until then the old file goes along."""
        tracks = [(t, *self._do(t)) for t in (self._tracks[key] for key in self._order)]
        into, first = {}, {}
        for t, r, do in tracks:                     # a better file of the owner may be in the playlist itself, and then the copy has it once
            key = os.path.normcase(r['path'])
            into[key] = plan.ENDINGS.get(do, '') or into.get(key, '')
            if r is not t.new:
                first[key] = t
        goes = [r for t, r, _ in tracks if t.mine is None or first.setdefault(os.path.normcase(r['path']), t) is t or r is not t.new]
        try:
            run = self._api._copies().start(self._id, self.name, plan.kind(self._goal), goes,
                                            lambda r: into[os.path.normcase(r['path'])], self._order,
                                            self._sounds)
        except copies.Problem as e:
            raise _Failed(str(e)) from e
        if not run:                                 # stopped
            return
        for t, _, do in tracks:
            if do in plan.ENDINGS and t.state != 'ready':
                t.state = 'converting'
        self._making = run
        if self._stop.is_set():
            run.stop()
        run.work()
        if run.state == 'failed':
            raise _Failed(run.text)
        if run.state != 'done':
            return
        self.folder, self.stays = run.folder, [*self.stays, *run.stays]
        for t, r, do in tracks:
            why = run.why.get(r['path'])
            if do in plan.ENDINGS and why == 'broken':
                self._broke(t)
            elif not t.ask and self._do(t) == (r, do):      # otherwise an answer came in the meantime
                t.state = 'ready'
            if why == 'missing' and not t.ask:
                t.text = LEFT
            elif why == 'used':
                t.text = 'Another program uses the converted file, so the copy still has the one from before'
            elif why == 'changed':
                t.text = "Its converted file changed just now, so the copy has the file it was made from. Press Start again to convert it"
            elif t.text == LEFT:                    # it's back
                t.text = t.none
        self._making = None
        left = [dict(path=t.path, new=t.new['path'] if t.new else '', text=t.text, mark='broken' if t.text == LEFT else q.state(self._do(t)[0]))
                for t in self._all() if t.text and not t.ask]
        with contextlib.suppress(OSError):          # so that it doesn't look ready after the app was closed
            self._api._copies().asks(self.folder, self._again or any(t.ask for t in self._all()), left)

    def _sounds(self, a, b):
        """-> whether they are the same recording, or None when it was stopped"""
        same = not self._stop.is_set() and self._api._files.same(a, b)
        return None if self._stop.is_set() else same

    def _broke(self, t):
        """Only another file helps, if there is one."""
        if t.mine is not None and t.new and t.sure:
            return self._drop(t)
        t.broken, t.state = True, 'waiting'
        if self.same():
            t.state, t.text = 'ready', "It can't be converted"
            return
        if not t.new and not t.none and self._api._memory().kept(t.path):
            t.none = self._api._memory().tried(t.path)
        if t.new or t.none:
            t.state, t.text = 'ready', "It can't be converted, so it goes along as it is"

    # ------------------------------------------------ into the playlist itself

    def _here(self):
        """First everything that takes long. rekordbox only has to be closed for the end."""
        self._settle()
        self._prepare()
        for t in self._left():
            while True:
                self._wait()
                if self._stop.is_set() or self._again:      # somebody wants more, so that goes on first
                    return
                if self._in(t):
                    break

    def _prepare(self):
        if self._left() and replace.is_closed():
            for t in self._left():                  # so that nothing gets converted in vain
                if self._stop.is_set():
                    return
                if self._counts(t):                 # it may compare files, and that takes a moment
                    self._cues(t)
        self._convert()
        self._prepared.update(self._left())

    def _settle(self):
        """Where there is nothing to do, or nothing that can be done. Activity has it before the page sees that it's ready, because the page only asks
        once. Nobody can stop one of them in between"""
        with self._lock:
            over = [t for t in self._all() if t.state != 'ready' and not t.ask and not t.olds and (not t.new or self._goal['into'] == plan.LOOSE) and not self._do(t)[1]]
            if self._single():
                self._api._write_down(*(e for t in over for e in self._outcome(t, True)))
            for t in over:
                t.state = 'ready'

    def _soon(self):
        """An upgrade goes in as soon as it's found, while the others are still looked for. -> what it waits for, or ''"""
        self._settle()
        if any(t.mine is not None and t not in self._prepared for t in self._left()):
            self._prepare()
        for t in self._left():
            if self._stop.is_set():
                break
            if not replace.is_closed():
                return replace.OPEN
            try:
                self._in(t)
            except _Failed as e:                    # it tries again until everything is found
                return str(e)
        return ''

    def _in(self, t):
        """-> whether that's settled, one way or the other. Otherwise rekordbox or a check was started just now"""
        try:
            with self._api._replacing:
                if self._api._list.state == 'scanning':
                    return False
                self._put(t)
        except replace.Stop as e:
            if replace.is_closed():
                raise _Failed(str(e)) from e
            return False
        except replace.NotThere as e:
            t.state, t.text = 'ready', str(e) or "It isn't in your rekordbox library"
        except OSError as e:
            t.state, t.text = 'ready', files.went_wrong(e)
        return True

    def _left(self):
        """What isn't in the playlist yet and doesn't wait for an answer."""
        return [t for t in self._all() if t.state != 'ready' and not t.ask and self._do(t)[1] != 'find']

    def _convert(self):
        jobs, need = {}, 0
        for t in self._left():
            r, do = self._do(t)
            if do in plan.ENDINGS and not self._stop.is_set() and self._counts(t) and not self._made(t):
                if r['path'] in jobs:               # two tracks get the same file
                    jobs[r['path']].append(t)
                    continue
                jobs[r['path']] = [t]
                need += convert.will_take(r, do == 'mp3')
                t.state = 'converting'
        if not jobs or self._stop.is_set():
            return
        full = []

        def heard(path, new, why):
            if why == 'broken':
                for t in jobs[path]:
                    self._broke(t)
                    if t.new:                       # it still has to go into the playlists
                        t.state = 'waiting'
            elif why == 'full':
                full.append(path)
            elif not why:
                for t in jobs[path]:
                    t.state = 'waiting'
                self._remember(path, os.path.splitext(new)[1], new)
        convert.check_space(need, settings.new_files())
        convert.many({path: self._do(t)[1] == 'mp3' for path, (t, *_) in jobs.items()}, settings.new_files(), self._stop, heard,
                     lambda path: not any(map(self._counts, jobs[path])))       # another track may need the same file
        if full:
            raise _Failed('The disk is full. Make some space, then start again.')

    def _sleep(self, seconds):
        """Or until something changed. Whoever calls this looks at everything again after it."""
        if self._wake.wait(seconds):
            self._wake.clear()

    def _tells(self, waits, text=''):
        """waits: what the tracks that are found wait for, like from _soon(). Not when the owner stopped the last of them just now. text: otherwise"""
        with self._lock:
            waits = waits if self._left() else ''
            self.state, self.text = 'rekordbox' if waits == replace.OPEN else 'working', waits or text

    def _wait(self):
        """Until rekordbox is closed, and no check is running, because that has just read the playlists."""
        while not self._stop.is_set() and not self._again:
            if not replace.is_closed():
                self._tells(replace.OPEN)
                self._sleep(LOOK)
            elif self._api._list.state == 'scanning':
                self._sleep(.3)
            else:
                break
        self.state, self.text = 'working', ''

    def _cues(self, t):
        """-> whether the owner has to decide first, because the cues stay with the old track"""
        r, do = self._do(t)
        if t.below:                                 # nothing leaves a playlist
            return False
        if self.same():
            def count(path):
                try:
                    return self._api._cue_count(path)
                except replace.NotThere:
                    return 0
            try:
                if do in plan.ENDINGS:
                    made = self._made(t)
                    win, leaving = count(made['path']) if made else 0, [t.r, *t.olds]
                else:
                    win, leaving = count(t.r['path']), list(t.olds)
                losing = [(f, n) for f in leaving if (n := count(f['path'])) > win and self._api._memory().tried(f['path']) != SET]      # the owner knows that one already
            except replace.Stop:
                return False
            if losing:
                fmt = lambda p: os.path.splitext(p)[1].lstrip('.').upper()
                win_fmt = 'AIFF' if do == 'aiff' else fmt(t.r['path'])
                def label(f):
                    ext = fmt(f['path'])
                    if ext != win_fmt:
                        return ext
                    return f'fake {ext}' if q.state(f) == 'fake' else f'old {ext}'
                t.cues = ', '.join(f"{'The' if i == 0 else 'the'} {label(f)} has {n} {'cue' if n == 1 else 'cues'}" for i, (f, n) in enumerate(losing))
                if t.cues != t.agreed:
                    t.most = max(losing, key=lambda x: x[1])[0]['path']
                    t.ask, t.state, t.text = 'same', 'ask', t.cues
            return bool(t.ask)
        if self._leaves(t):
            try:
                t.cues = self._cued(t, t.r['path'])
            except (replace.Stop, replace.NotThere):        # _put() says why
                return False
            if t.cues and not t.about.items() <= t.fine.items():
                self._ask(t, t.cues if r is t.new else f"Has to become an {'MP3 320' if do == 'mp3' else 'AIFF'}. {t.cues}")
        return bool(t.ask)

    def _leaves(self, t):
        """Whether the file of this track leaves its playlists for a better or a converted one. Then it asks about its cues, if there are some"""
        r, do = self._do(t)
        return r is t.new or do in plan.ENDINGS

    def _count(self, path):
        try:
            return self._api._cue_count(path)
        except replace.NotThere:
            return 0

    def _cued(self, t, old):
        """-> what the owner should know about the cues of old, and of the other files that leave a playlist with more cues than the better one has. Or ''.
        t.about says it by file"""
        own, others = self._api._cues(old), {}
        if t.mine is not None and t.new:
            target = self._target(t)
            most = self._count(target['path']) if target else 0
            others = {p: n for p in self._too(t, target['path'] if target else '') if self._asked(t, p) != 'agreed' and (n := self._count(p)) > most}
        t.about = {os.path.normcase(p): what for p, what in {**others, **({old: own} if own else {})}.items()}
        return '. '.join(filter(None, (own, self._say_others(sorted(others.values(), reverse=True)))))

    @staticmethod
    def _say_others(numbers):
        if not numbers:
            return ''
        if len(numbers) > 1:
            return f"Other files of this track have {' and '.join(map(str, numbers))} cues, and they stay with those files"
        return 'Another file of this track has 1 cue, and it stays with that file' if numbers == [1] else f'Another file of this track has {numbers[0]} cues, and they stay with that file'

    def _asked(self, t, path):
        """Whether another track of this run has a question about the cues of this file, so that nobody is asked twice. -> 'agreed' when it may leave its playlists.
        'open' when the owner hasn't said so, or kept it. Or '' """
        key = os.path.normcase(path)
        for o in self._all():
            own = os.path.normcase(o.r['path']) == key
            if o is not t and (own or key in o.about):
                if o.kept or o.ask:
                    return 'open'
                if key in o.fine:
                    return 'agreed'
                if own and o.state != 'ready' and self._leaves(o) and self._count(path):       # it asks as soon as it's its turn
                    return 'open'
        return ''

    def _into(self, t):
        """What the better file of the owner has to be converted into, or ''"""
        return plan.ENDINGS.get(plan.what(t.new, self._goal, found=True, mine=True), '')

    def _target(self, t):
        """-> the result for what goes into the playlists for a better file of the owner, or None when it isn't converted yet"""
        ending = self._into(t)
        return self._api._converted_before(t.new['path'], self._goal['player'], ending) if ending else t.new

    def _too(self, t, target):
        """The other files of the track that leave their playlists for a better one of the owner. Not what the owner kept, stopped or is asked about, and not
        what this run still looks for."""
        looks = {os.path.normcase(o.path) for o in self._all() if o is not t and o.do == 'find' and o.state != 'ready' and o.mine is None and not o.none}
        paths = {os.path.normcase(p): p for p in (*t.mine, *([t.new['path']] if self._into(t) else []))}
        return [p for key, p in paths.items() if key not in looks | self._dropped and not files.same(p, target) and not files.same(p, t.r['path'])
                and self._lists(p) and not self._api._memory().kept(p) and self._asked(t, p) != 'open']

    def _group(self, path):
        """For a change that puts this new file into playlists. Undo takes back all changes with the same one."""
        return self._groups.get(os.path.normcase(path)) or GIG + uuid.uuid4().hex

    def _made(self, t):
        """-> the result for the converted file that goes along, or None"""
        r, do = self._do(t)
        return self._api._converted_before(r['path'], '' if self.same() else self._goal['player'], plan.ENDINGS[do]) if do in plan.ENDINGS else None

    def _put(self, t):
        if not self._counts(t) or self._cues(t) or self._stop.is_set():     # _cues() may compare files, and that takes a moment
            return
        if self.same():
            target = t.r
            if self._do(t)[1] in plan.ENDINGS:
                if not (target := self._made(t)):
                    t.state, t.text = 'ready', GONE
                    return
            if t.below:
                old, playlist = t.below
                self._kept(t, self._api._put_below(old, target, playlist, [r['path'] for r in (t.r, *t.olds)]))
                t.text = SET
                return
            self._api._unify(t.r, t.olds, target, t.place)
            t.r, t.done, t.state, t.text = target, True, 'ready', ''
            return
        if t.new and t.mine is not None:
            return self._put_mine(t)
        if t.new:                                   # into every playlist that has the old one
            better = t.new
            if self._whole:                         # as AIFF right away, so that one Undo is enough
                if self._do(t)[1] in plan.ENDINGS and not (better := self._made(t)):
                    t.state, t.text = 'ready', GONE
                    return
            if t.also:
                new = self._api._swap_and_add(t.r['path'], better, t.also, t.doubt, t.place)
            else:
                new = self._api._swap(t.r['path'], better, 'Replaced', t.doubt)
            if self._api._memory().tried(t.path) == SET:        # nobody waits for its cues anymore
                self._rest(t, '')
            t.r, t.new, t.sure = {**better, 'path': new}, None, False
            t.none = "It can't be converted, so it goes along as it is" if t.broken else t.none
        if fresh := self._made(t):                  # into every playlist too, or the track would be there twice
            group = self._group(fresh['path'])
            new = self._api._swap(t.r['path'], fresh, 'Converted', t.doubt, group=group)
            self._groups[os.path.normcase(new)] = group
            t.r = {**fresh, 'path': new}
        elif self._do(t)[1] in plan.ENDINGS:
            t.none = GONE
        t.state, t.text = 'ready', t.none

    def _put_mine(self, t):
        """A file that the owner had already goes into every playlist of the track."""
        target = self._target(t)
        if not target or not self._api._stays_put(target['path']):      # it's gone, or rekordbox doesn't know it
            self._drop(t)
            self._yours = self._api._yours()        # it may only be somewhere else by now
            return
        self._api._cue_count(t.r['path'])           # when rekordbox doesn't know the old one anymore, nothing changes
        others = self._too(t, target['path'])
        group = self._group(target['path'])
        new = self._api._take_yours(t.r['path'], t.new['path'], target, others, t.place, t.doubt, group)
        self._groups[os.path.normcase(new)] = group
        gone = set(map(os.path.normcase, others))
        for o in self._all():
            if o is t or os.path.normcase(o.r['path']) in gone:
                o.r, o.new, o.mine, o.sure = {**target, 'path': new}, None, None, False
                o.ask, o.none, o.text, o.state, o.done = '', '', '', 'ready', o is not t
