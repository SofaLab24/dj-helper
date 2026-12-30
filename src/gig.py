"""Gets a playlist ready for a gig: every track good enough, and in a format that the player takes. An upgrade of single tracks is the
same work without the converting.

what() decides what happens to a track, plan() says it for a whole playlist, and a Run does it. The work itself is somewhere else:
soulseek.py looks for better versions, copies.py converts and makes the copy, and app.py puts a file into the library.
Like everywhere, the music is only read.
"""
import contextlib
import json
import multiprocessing
import os
import threading

import copies
import players
import realquality as q
import replace
import soulseek

SMALL, BETTER = copies.SMALL, '320+'        # the sounds to choose from
UPGRADE = 'upgrade'                         # in the place of a sound: only bad tracks get a better one, and nothing is converted
COPY, HERE, LOOSE = 'copy', 'here', 'loose'     # where it goes. loose: a better version only goes into the downloads
OPEN = 'Close rekordbox, then it goes on by itself'
ENDINGS = {'mp3': '.mp3', 'aiff': '.aiff'}
TYPES = (*soulseek.TYPES, '.flac')          # always, because FLAC can be converted
LENGTH = 6 * 60             # seconds, for a track when nobody knows how long it is
LOSSLESS = 176400           # bytes a second of a 16-bit AIFF
LOGIN = 60                  # seconds before the first search, and for the last download
WORK = dict(mp3=.015, aiff=.002)    # seconds that it takes to convert a second of sound, for one of the workers
LOOK, ASK = 3, .5           # seconds until it looks again if rekordbox is closed, and how far the search is


# ---------------------------------------------------------------- what happens to a track

def what(r, goal, said='', none=False):
    """r: the result of the check. said: 'good' or 'fake', when the owner decided. none: nobody has a better one, or the owner
    doesn't want it. -> 'find', 'ask', 'mp3', 'aiff', or '' when it goes along as it is"""
    if goal['sound'] == UPGRADE:
        return 'find' if q.state(r) in ('fake', 'low', 'broken') and not none else ''
    lossless, no = r['claims'].endswith(' lossless'), players.refused(r, goal['player'], False)
    into = 'mp3' if goal['sound'] == SMALL or not lossless else 'aiff'
    gone = r['verdict'] in (q.MISSING, q.ERROR)
    if none:                                        # it doesn't get any better, but at least it plays, and is small when that's wanted
        return into if (no or lossless and goal['sound'] == SMALL) and not gone and not r.get('broken') else ''
    if gone or r['stops']:      # both answers would lead to this too, so nobody has to be asked
        return 'find'
    if said == 'fake':
        return 'find'
    if not q.good_enough(r) and said != 'good':
        return 'ask' if r['verdict'] == q.CHECK else 'find'
    if lossless and goal['sound'] == SMALL or no:
        return into if lossless and not r.get('broken') else 'find'
    return ''


def goal(settings, playlist, changed=None):
    """What this playlist should become: what it had the last time, or the last one of all, with what was changed now."""
    g = dict(sound=BETTER, player=settings.get('player'), into=COPY)
    goals = settings.get('goals')
    for more in (isinstance(goals, dict) and goals.get(playlist) or settings.get('goal'), changed):
        g.update(more if isinstance(more, dict) else {})
    return dict(sound=g['sound'] if g['sound'] in (SMALL, BETTER) else BETTER, player=g['player'] if g['player'] in list(players.PLAYERS) else '',
                into=HERE if g['into'] == HERE else COPY)


def upgrade(settings, library):
    """The goal of an upgrade. library: whether there are playlists to put it into"""
    return {**goal(settings, None), 'sound': UPGRADE, 'into': HERE if library else LOOSE}


def kind(goal):
    """What a copy for it is called."""
    return SMALL if goal['sound'] == SMALL else goal['player'] or copies.ANY


def turned(r, path):
    """The result for a file that was converted from the one of r, without reading it. It isn't worth more than before."""
    small, rate, channels = path.lower().endswith('.mp3'), copies._rate(r['rate']), min(2, r['channels'])
    bits = 0 if small else 24 if r['bits'] > 16 else 16
    return {**r, 'path': path, 'claims': 'MP3 320' if small else 'AIFF lossless', 'kbps': 320 if small else round(rate * bits * channels / 1000),
            'rate': rate, 'channels': channels, 'bits': bits, 'problems': [],
            **(dict(verdict=q.OK, level=320) if small and q.good_enough(r) else {})}       # a WAV that sounds like a 320 is honest as one


def plan(tracks, goal, found):
    """tracks: the results of all tracks. found(path): the result for a better version that is there already, or None.
    -> tracks: path and what happens to each of them, size: bytes of the whole playlist afterwards, seconds: about how long it takes.
    A better version that isn't there yet counts as an MP3 320, or as a 16-bit AIFF when lossless ones are looked for first. That's
    rather too large, but nobody wants to find out while exporting to the stick."""
    rows, size, searches, work = [], 0, 0, 0
    for r in {os.path.normcase(r['path']): r for r in tracks}.values():     # one that is in it twice counts once
        do = what(r, goal)
        rows.append(dict(path=r['path'], do=do))
        if do == 'find':
            new = found(r['path'])
            if not new or what(new, goal) == 'find':
                searches += 1
                size += int((r['seconds'] or LENGTH) * (40000 if goal['sound'] == SMALL else LOSSLESS))
                continue
            r, do = new, what(new, goal)
        size += copies.will_take(r, do == 'mp3') if do in ENDINGS else r['size']
        work += r['seconds'] * WORK.get(do, 0)
    seconds = searches * soulseek.SEARCH_GAP + (LOGIN if searches else 0) + work / max(1, q.WORKERS / 2)
    return dict(tracks=rows, size=size, seconds=round(seconds))


# ---------------------------------------------------------------- what it remembers

class Memory:
    """New files that belong to an old one, by the way they came: 'found' on Soulseek, or converted, which is the ending. 'same' is
    a found one that is the same recording, or that the owner wants anyway. None of them counts when a file has changed since."""

    def __init__(self, path):
        self._path, self._lock = path, threading.Lock()
        self._all = self._read()

    def _read(self):
        """-> {how: {old path: [stamp of the old file, new path, stamp of the new file]}}"""
        try:
            with open(self._path, encoding='utf-8') as f:
                return {how: {old: list(e) for old, e in found.items() if len(e) == 3 and isinstance(e[1], str)} for how, found in json.load(f).items()}
        except (OSError, ValueError, TypeError, AttributeError):    # nothing there yet, or damaged
            return {}

    def _save(self):
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        copies._write(self._path, json.dumps(self._all))

    def get(self, old, how):
        """-> the new file, or None"""
        with self._lock:
            was, new, then = self._all.get(how, {}).get(os.path.normcase(old), (None, '', None))
        return new if then and copies._stamp(new) == then and copies._stamp(old) == was else None

    def keep(self, old, how, new):
        with self._lock:
            self._all = self._read() or self._all   # DJ Helper can be open twice
            self._all.setdefault(how, {})[os.path.normcase(old)] = [copies._stamp(old), new, copies._stamp(new)]
            self._save()

    def follow(self, before, now):
        """This file was moved."""
        with self._lock:
            self._all, a, b, stamp = self._read() or self._all, os.path.normcase(before), os.path.normcase(now), copies._stamp(now)
            for found in self._all.values():
                if a in found:
                    found[b] = [stamp, *found.pop(a)[1:]]
                for e in found.values():
                    if os.path.normcase(e[1]) == a:
                        e[1:] = now, stamp
            self._save()


# ---------------------------------------------------------------- doing it

class _Failed(Exception):
    """Why it can't go on, for the screen."""


class _Track:
    def __init__(self, r, do):
        self.path, self.r, self.do = r['path'], r, do       # r: the file that is in the playlist now. do: what the plan said
        self.said = ''              # what the owner said about its sound
        self.new, self.sure = None, False       # the result for a better version, and whether it may be used
        self.none = ''              # why there is no better version
        self.broken = False         # the file that goes along can't be converted
        self.ask = ''               # what the owner has to decide: 'sound' or 'new'
        self.cues = self.agreed = ''        # what the owner should know about them, and what was agreed to
        self.state, self.text = 'ask' if do == 'ask' else 'waiting', ''


class Run:
    """One playlist, or an upgrade of some tracks. For that one, playlist is only the place where the owner pressed the button.
    state: 'working', 'rekordbox' while it waits until that is closed, 'almost' while only the owner is left to decide something,
    'done', 'stopped' or 'failed'. api: the Api of app.py, which has the library, the finder and the copies.
    alone: this time without Soulseek"""

    def __init__(self, api, playlist, tracks, goal, alone=False):
        self.alone = alone
        self._api, self._id, self._goal, self.name = api, playlist['id'], goal, playlist['name']
        self._order, self._tracks = [os.path.normcase(r['path']) for r in tracks], {}
        for r in tracks:
            self._tracks.setdefault(os.path.normcase(r['path']), _Track(r, what(r, goal)))
        for t in self._all():
            if t.do == 'ask':
                t.ask, t.text = 'sound', t.r['reason']
        self._lock, self._stop, self._again = threading.Lock(), multiprocessing.Event(), False
        self._making = None                         # the copy
        self.login = False                          # whether it failed because of the login
        self.state, self.text, self.file = 'working', '', ''
        self.folder = api._copies().called(self._id, self.name, kind(goal)) if goal['into'] == COPY else ''

    # ------------------------------------------------ for the window

    def working(self):
        return self.state in ('working', 'rekordbox')

    def stopping(self):
        return self._stop.is_set() and self.working()

    def upgrades(self):
        return self._goal['sound'] == UPGRADE

    def join(self, tracks):
        """More of them for an upgrade. -> the state it was in: after 'almost' somebody has to start work() again, and when it was
        over, nothing joined"""
        with self._lock:
            was = self.state
            if self.working() or was == 'almost':
                had = self._tracks if self.working() else {key: t for key, t in self._tracks.items() if t.ask}
                more = {os.path.normcase(r['path']): _Track(r, 'find') for r in tracks}
                self._tracks = {**had, **{key: t for key, t in more.items() if key not in had or had[key].state == 'ready'}}
                self.state, self._again = 'working' if was == 'almost' else was, True
            return was

    def searches(self):
        """Whether something has to be found that isn't there yet."""
        return any(t.do == 'find' and not self._api._memory().get(t.path, 'found') for t in self._all())

    def status(self):
        """tracks: only those with something to do. do: like in what(). state: waiting, looking, downloading or checking like in
        soulseek.py, converting, ask, or ready. ask: 'sound' for Good or Fake, 'new' for Use it or Keep the old one. new: the better
        version, or what took the place of the track. text: what the owner should know. folder: what the copy is called, from the start.
        file: its playlist file, when it's ready. login: only a new login helps"""
        tracks = [t for t in self._all() if t.do]
        rows = [dict(path=t.path, do=t.do, state='ready' if self._finished(t) else t.state, text=t.text, ask=t.ask,
                     new=t.new['path'] if t.new else t.r['path'] if t.r['path'] != t.path else '') for t in tracks]
        return dict(state=self.state, text=self.text, playlist=self._id, name=self.name, goal=self._goal, file=self.file, folder=self.folder, login=self.login,
                    done=sum(r['state'] == 'ready' for r in rows), total=len(rows), tracks=rows)

    def _finished(self, t):
        making = self._making                       # work() may end it right now
        return t.state == 'ready' or bool(making and self._do(t)[0]['path'] in making.ready)

    def stop(self):
        self._stop.set()
        if making := self._making:
            making.stop()
        with self._lock:
            if self.state == 'almost':
                self.state = 'stopped'

    def asks(self, path, answer):
        t = self._tracks.get(os.path.normcase(path or ''))
        return bool(t and t.ask) and self.state in ('working', 'rekordbox', 'almost') and answer in (('good', 'fake') if t.ask == 'sound' else ('use', 'keep'))

    def answer(self, path, answer):
        """-> whether work() has to be started again for it"""
        t = self._tracks[os.path.normcase(path)]
        if answer == 'use':
            t.sure, t.agreed = True, t.cues
            if t.new:
                self._remember(t.path, 'same', t.new['path'])
        elif answer == 'keep' and (t.cues or not t.new):    # it can't be converted either without losing the cues
            t.new, t.state = None, 'ready'
        elif answer == 'keep':
            t.new, t.none = None, 'You kept the old one'
        else:
            t.said = answer
        with self._lock:
            t.ask, t.text = '', t.none or ('You kept the old one' if answer == 'keep' else '')
            t.state = 'ready' if t.state == 'ready' else 'waiting'
            goes_on, self._again = self.state == 'almost', True
            if goes_on:
                self.state = 'working'
        return goes_on

    # ------------------------------------------------ the work

    def _all(self):
        return list(self._tracks.values())          # a copy, because more can join

    def _do(self, t):
        """-> the result for the file that goes along, and what has to happen to it"""
        if t.new and t.sure:
            do = what(t.new, self._goal)
            return t.new, '' if t.broken or do == 'find' else do
        return t.r, what({**t.r, 'broken': t.broken}, self._goal, t.said, bool(t.none))

    def _missing(self):
        """What has to be found now."""
        return [t for t in self._all() if t.state != 'ready' and not t.ask and not t.new and self._do(t)[1] == 'find']

    def _remember(self, old, how, new):
        with contextlib.suppress(OSError):          # then it's found or converted again, some other time
            self._api._memory().keep(old, how, new)

    def work(self):
        """Takes as long as it takes. What needs no answer gets finished, and answers that come meanwhile count."""
        try:
            while True:
                self._again = False
                self._find()
                if not self._stop.is_set():
                    self._copy() if self._goal['into'] == COPY else self._here()
                with self._lock:
                    if not self._stop.is_set() and (self._again or self._missing()):    # one that couldn't be converted has to be found
                        continue
                    self.text = ''
                    self.state = 'stopped' if self._stop.is_set() else 'almost' if any(t.ask for t in self._all()) else 'done'
                    return
        except _Failed as e:
            self.text = str(e)
        except copies.NoSpace as e:
            self.text = f'There is not enough space on the disk. It needs {e.need / 1e9:.1f} GB, and {e.free / 1e9:.1f} GB are free'
        except Exception as e:
            self.text = f'It could not be finished: {getattr(e, "strerror", None) or e}'
        finally:
            self._api._checked.save()               # the results of the new files, so that the plan knows them the next time
        self.state = 'failed'

    # ------------------------------------------------ better versions

    def _find(self):
        for t in self._missing():
            new = self._api._memory().get(t.path, 'found')
            if new and not self._stop.is_set():
                self._take(t, new)
        left = {t.path: t for t in self._missing()}
        if not left or self._stop.is_set():
            return
        if self.alone or not self._api._logged_in():
            for t in left.values():
                t.none = t.text = 'Log in to Soulseek to look for a better one'
            return
        finder, types = self._api._soulseek(), self._api._types(self._goal['player']) if self.upgrades() else TYPES
        self._api._find_better([{**t.r, 'lossless': self._picky(t)} for t in left.values()], types, self._useless, self._goal['sound'] == SMALL)
        while True:
            s = finder.status()                     # it may be busy with new tracks after this
            over = not s['better'] and (s['done'] >= s['total'] or s['state'] not in ('connecting', 'working', 'pausing'))
            s = finder.status()                     # it may have finished one in between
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
                            t.none = t.text = 'Nobody has a better one'
                elif row['state'] in ('not found', 'only fakes'):
                    del left[t.path]
                    t.none = t.text = 'Nobody has a better one' + (f'. {row["text"]}' if row['text'][:1].isdigit() else '')      # like "2 not good enough"
                    t.state = 'waiting'
            if self._stop.is_set():
                return finder.stop()
            if over:
                break
            if self.alone:                          # the owner doesn't want to wait for Soulseek
                finder.stop()
                s['text'] = 'Soulseek could not be reached'
                break
            waits = self._soon() if self.upgrades() else ''
            self.state, self.text = 'rekordbox' if waits == OPEN else 'working', waits or (s['text'] if s['state'] == 'pausing' else '')
            self._stop.wait(ASK)
        self.state, self.text = 'working', ''
        if s['state'] == 'stopped' and s['done'] < s['total']:      # by somebody else, like logging out
            self._stop.set()
        elif s['done'] < s['total'] and (s['state'] == 'login' or self.upgrades()):
            self.login = s['state'] == 'login'
            raise _Failed(s['text'])
        elif s['done'] < s['total']:                # a gig gets ready anyway, and the next Start looks for them again
            for t in left.values():
                t.none = t.text = s['text'] or 'Nobody has a better one'
                t.state = 'waiting'
        else:
            for t in left.values():                 # searched for today already, and nobody knows anymore what was there
                t.none, t.state = t.text or 'Nobody has a better one', 'waiting'

    def _picky(self, t):
        """Whether only a lossless file is better than this one: a fake that sounds like a 320."""
        return self.upgrades() and t.r['verdict'] == q.FAKE and q.good_enough(t.r)

    def _useless(self, r):
        """A file that somebody has. For an upgrade it also has to play as it is."""
        return what(r, self._goal) == 'find' or self.upgrades() and players.refused(r, self._goal['player'])

    def _take(self, t, new):
        """A better version is here. Is it the same recording?"""
        r = self._api._result(new)
        if self._useless(r) or self._picky(t) and q.bars(r) != '3':     # it was found for another player, or is damaged by now
            return
        t.new, t.broken, t.state, t.text = r, False, 'waiting', ''
        self._remember(t.path, 'found', new)
        t.state, doubt = 'checking', ''
        if self._goal['into'] != LOOSE and self._api._memory().get(t.path, 'same') != new:
            if not os.path.isfile(t.path):
                doubt = 'Your old file is gone, so there is nothing to compare. Listen to the new one first'
            elif not self._api._same(t.path, new):
                doubt = 'May be another version. Listen before you use it'
            else:
                self._remember(t.path, 'same', new)
        t.sure, t.state = not doubt, 'waiting'
        if doubt:
            with contextlib.suppress(replace.Stop, replace.NotThere):       # rekordbox is open: it asks for them later
                t.cues = self._api._cues(t.path) if self._goal['into'] == HERE else ''
            self._ask(t, '. '.join(filter(None, (t.cues, doubt))))

    def _ask(self, t, text):
        t.ask, t.state, t.text = 'new', 'ask', text

    # ------------------------------------------------ into a copy

    def _copy(self):
        """All of it, also the tracks that wait for an answer: until then the old file goes along."""
        tracks = [(t, *self._do(t)) for t in (self._tracks[key] for key in self._order)]
        into = {os.path.normcase(r['path']): ENDINGS.get(do, '') for _, r, do in tracks}
        try:
            run = self._api._copies().start(self._id, self.name, kind(self._goal), [r for _, r, _ in tracks],
                                            lambda r: into[os.path.normcase(r['path'])], keeps=True)
        except copies.Problem as e:
            raise _Failed(str(e)) from e
        for t, _, do in tracks:
            if do in ENDINGS and t.state != 'ready':
                t.state = 'converting'
        self._making = run
        if self._stop.is_set():
            run.stop()
        run.work()
        if run.state == 'failed':
            raise _Failed(run.text)
        if run.state != 'done':
            return
        self.file, self.folder = run.file, run.folder
        for t, r, do in tracks:
            why = run.why.get(r['path'])
            if do in ENDINGS and why == 'broken':
                self._broke(t)
            elif not t.ask and self._do(t) == (r, do):      # otherwise an answer came in the meantime
                t.state = 'ready'
            if why == 'missing' and not t.ask:
                t.text = "Your file is gone, so it isn't in the copy"
            elif why == 'used':
                t.text = 'Another program uses the converted file, so the copy still has the one from before'
        self._making = None
        with contextlib.suppress(OSError):          # so that it doesn't look ready after the app was closed
            self._api._copies().asks(self.folder, self._again or any(t.ask for t in self._all()))

    def _broke(self, t):
        """Only another file helps, if there is one."""
        t.broken, t.state = True, 'waiting'
        if t.new or t.none:
            t.state, t.text = 'ready', "It can't be converted, so it goes along as it is"

    # ------------------------------------------------ into the playlist itself

    def _here(self):
        """First everything that takes long. rekordbox only has to be closed for the end."""
        self._settle()
        if self._left() and replace.is_closed():
            for t in self._left():                  # so that nothing gets converted in vain
                self._cues(t)
        self._convert()
        for t in self._left():
            while True:
                self._wait()
                if self._stop.is_set() or self._again:      # somebody wants more, so that goes on first
                    return
                if self._in(t):
                    break

    def _settle(self):
        """Where there is nothing to do, or nothing that can be done."""
        for t in self._all():
            if t.state != 'ready' and not t.ask and (not t.new or self._goal['into'] == LOOSE) and not self._do(t)[1]:
                t.state = 'ready'

    def _soon(self):
        """An upgrade goes in as soon as it's found, while the others are still looked for. -> what it waits for, or ''"""
        self._settle()
        for t in self._left():
            if not replace.is_closed():
                return OPEN
            try:
                self._in(t)
            except _Failed as e:                    # it tries again until everything is found
                return str(e)
        return ''

    def _in(self, t):
        """-> whether that's settled, one way or the other. Otherwise rekordbox or a check was started just now"""
        try:
            with self._api._replacing:
                if self._api._state == 'scanning':
                    return False
                self._put(t)
        except replace.Stop as e:
            if replace.is_closed():
                raise _Failed(str(e)) from e
            return False
        except replace.NotThere as e:
            t.state, t.text = 'ready', str(e) or "It isn't in your rekordbox library"
        except OSError as e:
            t.state, t.text = 'ready', self._api._went_wrong(e)
        return True

    def _left(self):
        """What isn't in the playlist yet and doesn't wait for an answer."""
        return [t for t in self._all() if t.state != 'ready' and not t.ask and self._do(t)[1] != 'find']

    def _convert(self):
        jobs, need = {}, 0
        for t in self._left():
            r, do = self._do(t)
            if do in ENDINGS and not self._stop.is_set() and not self._api._converted_before(r['path'], self._goal['player'], ENDINGS[do]):
                jobs[r['path']] = t
                need += copies.will_take(r, do == 'mp3')
                t.state = 'converting'
        if not jobs or self._stop.is_set():
            return
        full = []

        def heard(path, new, why):
            if why == 'broken':
                self._broke(jobs[path])
                if jobs[path].new:                  # it still has to go into the playlists
                    jobs[path].state = 'waiting'
            elif why == 'full':
                full.append(path)
            elif not why:
                jobs[path].state = 'waiting'
                self._remember(path, os.path.splitext(new)[1], new)
        copies.check_space(need, self._api._new_files())
        copies.many({path: self._do(t)[1] == 'mp3' for path, t in jobs.items()}, self._api._new_files(), self._stop, heard)
        if full:
            raise _Failed('The disk is full. Make some space, then start again.')

    def _wait(self):
        """Until rekordbox is closed, and no check is running, because that has just read the playlists."""
        while not self._stop.is_set() and not self._again:
            if not replace.is_closed():
                self.state, self.text = 'rekordbox', OPEN
                self._stop.wait(LOOK)
            elif self._api._state == 'scanning':
                self._stop.wait(.3)
            else:
                break
        self.state, self.text = 'working', ''

    def _cues(self, t):
        """-> whether the owner has to decide first, because the cues stay with the old track"""
        r, do = self._do(t)
        if r is t.new or do in ENDINGS:
            try:
                t.cues = self._api._cues(t.r['path'])
            except (replace.Stop, replace.NotThere):        # _put() says why
                return False
            if t.cues and t.cues != t.agreed:
                self._ask(t, t.cues)
        return bool(t.ask)

    def _put(self, t):
        if self._cues(t):
            return
        if t.new:                                   # into every playlist that has the old one
            new = self._api._swap(t.r['path'], t.new, None, 'Replaced')
            t.r, t.new, t.sure = {**t.new, 'path': new}, None, False
            t.none = "It can't be converted, so it goes along as it is" if t.broken else ''
        r, do = self._do(t)
        fresh = do in ENDINGS and self._api._converted_before(r['path'], self._goal['player'], ENDINGS[do])
        if fresh:                                   # only into this one
            new = self._api._swap(r['path'], fresh, [self._id], 'Converted')
            t.r = {**fresh, 'path': new}
        elif do in ENDINGS:
            t.none = 'The converted file is gone. Start again to make it once more'
        t.state, t.text = 'ready', t.none
