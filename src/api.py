"""What the page can ask for: everything behind the buttons. gig/, soulseek/ and library/replace.py do the long work."""
import base64
import collections
import contextlib
import os
import struct
import subprocess
import threading
import time
import uuid
import zlib
from concurrent.futures import ProcessPoolExecutor

import webview

import activity
import files
import settings
from check import players
from check import realquality as q
from check.checked import Checked, about
from check.players import refused
from gig import convert, copies, plan
from library import bin, rekordbox
from library.adding import Adding
from library.versions import Versions
from tracks import LIBRARY, Tracks


def png(img):
    """One grey value per point."""
    h, w = img.shape
    rows = b''.join(b'\0' + row.tobytes() for row in img)

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 3)) + chunk(b'IEND', b''))


def stem(path):
    """What a track is called in Activity."""
    return os.path.splitext(os.path.basename(path))[0]


def _diff(before, now):
    """How a playlist changed since a copy was made, without capitals. A track in it twice counts twice.
    -> (added, removed, changed)"""
    a, b = [os.path.normcase(p) for p in before], [os.path.normcase(p) for p in now]
    if a == b:
        return 0, 0, False
    was, is_now = collections.Counter(a), collections.Counter(b)
    return sum((is_now - was).values()), sum((was - is_now).values()), True


def apart(work, *args):
    """In another process, because a damaged file can crash the one that reads it."""
    with ProcessPoolExecutor(1) as pool:
        return pool.submit(work, *args).result()


class Api:
    """Everything the page can call. Only touches files that were part of the scan or that were found on Soulseek."""

    def __init__(self):
        self._window = self._finder = None
        self._replacing = threading.Lock()      # one file at a time
        self._checked = Checked()
        self._kept = None                       # the memory of what was found and converted
        self._gig = None                        # the playlist that is getting ready for a gig or the upgrade, now or the last time
        self._list = Tracks()
        self._activity = activity.Activity()
        self._adding = Adding(self)             # new tracks on their way into a playlist
        self._files = Versions(self)            # which files are the same track

    def _open(self, dropped=''):
        """What is there without a click: the folder that was dropped on the .exe, or the library. Without them, the start screen."""
        if os.path.isdir(dropped):
            self.scan(dropped)
        elif self.which_library()['path']:
            self.library()

    def choose(self):
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return self.scan(picked[0]) if picked else None

    def scan(self, folder):
        def find(_):
            return {p: dict(folder=os.path.dirname(os.path.relpath(p, folder))) for p in q.find_audio(folder)}, []
        return self._start(os.path.normpath(folder), find)

    def which_library(self):
        """The rekordbox library to use, and whether it was chosen by hand."""
        chosen = settings.load().get('library')
        if chosen and os.path.isfile(chosen):
            return dict(path=chosen, chosen=True)
        return dict(path=rekordbox.find(), chosen=False)

    def choose_library(self):
        """For the next library(). -> None if cancelled, otherwise what went wrong, or '' if it can be used"""
        if why := self._getting():
            return why
        usual = rekordbox.find()
        picked = self._window.create_file_dialog(webview.FileDialog.OPEN, directory=os.path.dirname(usual or rekordbox.ROOT),
                                                 file_types=('rekordbox library (*.db)',))
        if not picked:
            return None
        path = os.path.normpath(picked[0])
        try:
            rekordbox.read(path)
            with self._replacing:
                if why := self._getting():              # it started while the dialog was open
                    return why
                settings.save(library=None if usual and files.same(path, usual) else path)
        except (RuntimeError, OSError) as e:
            return str(e)
        return ''

    def library(self):
        """Reads the chosen one. While tracks are being changed it stays the same, whatever another window has chosen."""
        def find(now):
            with self._replacing:               # a change that is just being made counts
                if self._list is not now:       # another check was started
                    return {}, []
                was = now.library
                if not was or not self._getting():
                    path = self.which_library()['path'] or was
                    if was and not files.same(was, path):
                        self._leave()           # written down for the old one
                        now.changes, now.added, self._gig = {}, set(), None     # they belong to the other one
                    now.library = path
                now.recall()
                tracks, playlists = self._copies().without(*rekordbox.read(now.library))
                self._adding.recall(now.library)
            here, new = {os.path.normcase(p) for p in tracks}, files.load(settings.beside('replaced.json'))
            now.left_out = [p for p, ids in tracks.items() if not ids and os.path.normcase(new.get(os.path.normcase(p), '')) in here]
            return {p: dict(lists=ids) for p, ids in tracks.items() if p not in now.left_out}, playlists
        return self._start(LIBRARY, find)

    def _start(self, folder, find):
        """find: for Tracks.check()"""
        self._list.stop.set()
        self._list = new = Tracks(folder, self._list)
        threading.Thread(target=lambda: new.check(find, self._checked), daemon=True).start()
        return folder

    def cancel(self):
        self._list.stop.set()

    def status(self, seen):
        """seen: how many results the page has. The playlists come with the first ones. tried: why an upgrade leaves a track out, or ''"""
        now = self._list
        state, results = now.state, now.found[seen:]            # in this order, so 'done' never misses any
        return dict(state=state, total=now.total, error=now.error, folder=now.folder, stopped=now.stop.is_set(),
                    results=self._with_tried(results), playlists=[] if seen else now.playlists)

    def _with_tried(self, rows):
        return [{**r, 'tried': self._memory().tried(r['path'])} for r in rows]

    def tried(self):
        """After a gig, which searches and asks too: path -> why an upgrade leaves this track out"""
        return {r['path']: r['tried'] for r in self._with_tried(list(self._list.results)) if r['tried']}

    def changed(self, seen):
        """What a run changed in the list since the page looked the last time: the path of the old track, and the tracks that are
        different now. Those that are gone have away"""
        return self._list.news[seen:]

    def versions(self):
        """Which files are the same track, see Versions.shown() in library/versions.py."""
        return self._files.shown()

    def same_track(self, pair, what):
        """The owner's answer about two files, see Versions.say(). -> why it can't be written down, or ''"""
        try:
            self._files.say(pair, what)
        except OSError as e:
            return files.went_wrong(e)
        return ''

    def library_changed(self):
        """Whether versions() may count other cues now. Quick, for when the owner comes back from rekordbox."""
        return self._files.changed()

    def keep_both(self, paths):
        """The owner keeps these files although the new one has the cues by now, so nothing reminds of them anymore."""
        from gig.run import KEPT_BOTH
        with self._replacing:
            for path in paths:
                if path in self._list.rows:
                    self._rest(path, KEPT_BOTH)

    # what the app did

    def activity(self):
        """What is over, the newest first. what: 'upgrade', 'new', 'gig', 'same', 'convert', or 'both' for what Keep both put into a playlist. state: 'done' or 'failed', and text says why. For a gig that is
        done, text is what it was for. place: the playlist where the button was. was, now: the bars. path: the new file, or the track that
        stays. paths: what a gig put into the playlists, the last one first, because the ones before may only come back after it"""
        return self._activity.shown(self._whose())

    def _whose(self):
        """The library that it belongs to. In a folder that was opened first, nothing was read from it yet."""
        return self._list.library or self.which_library()['path'] or ''

    def _write_down(self, *entries):
        now = self._list
        return self._activity.add(self._whose(), now.changes if now.library else None, *entries)

    def _ended(self, run, state, text):
        """A run comes to its end. The page doesn't know yet, so that everything is there when it asks. text: why it failed"""
        if run.upgrades() or run.same():
            self._write_down(*run.outcomes(state, text))
        elif state in ('done', 'failed') or state == 'stopped' and run.puts:       # stopped: only what is in the playlist already, for Undo all
            s = run.status()
            ids = self._write_down(dict(what='gig', state='done' if state == 'done' else 'failed', name=s['name'], place=s['playlist'],
                                        text={'done': plan.kind(s['goal']), 'stopped': 'You stopped it'}.get(state, text),
                                        into=s['goal']['into'], path=s['folder'], puts=run.puts))
            run.written = ids if state == 'done' else []

    def spectrogram(self, path):
        if path not in self._list.paths:
            return None
        try:
            return 'data:image/png;base64,' + base64.b64encode(png(q.spectrogram(path, 640, 336))).decode()
        except Exception:
            return None

    def _known(self, path):
        return bool(path) and (path in self._list.paths or bool(self._gig) and any(t['new'] == path for t in self._gig.status()['tracks'])
                               or bool(self._finder) and any(v['new'] == path for v in self._versions()) or self._adding.knows(path))

    def play(self, path):
        if self._known(path):
            os.startfile(path)

    def reveal(self, path):
        if self._known(path):
            subprocess.Popen(f'explorer /select,"{path}"')

    # a copy of a playlist for one export. The page calls a copy by the name of its folder

    def _copies(self):
        return copies.Copies(settings.beside('copies.json'), settings.new_files(), settings.old_files())

    def _whole(self, playlist):
        """-> the playlist, and what is known about its tracks now, in their order"""
        p = next(p for p in self._list.playlists if p['id'] == playlist)
        rows = [self._list.rows.get(t) for t in p['tracks']]
        if None in rows:
            raise copies.Problem('This playlist was only checked in part. Press Look again in the settings first.')
        return p, rows

    def copies(self):
        playlists = {p['id']: p['tracks'] for p in self._list.playlists}
        found = []
        for c in self._copies().rows():
            of = c.pop('of', [])
            more = dict(goal=plan.choices(c['kind']))
            if not c['state'] and of and c['playlist'] in playlists:
                added, removed, diff = _diff(of, playlists[c['playlist']])
                if diff:
                    more.update(state='changed', added=added, removed=removed)
            found.append({**c, **more})
        return found

    def copy_tracks(self, folder):
        """The tracks of a copy in their order, like the results in status(). Only reads a file that nobody knows yet."""
        found = []
        for path, original in self._copies().tracks(folder):
            was = original and (self._list.rows.get(original) or self._checked.result(original))
            r = self._list.rows.get(path) or was and q.state(was) != 'broken' and plan.turned(was, path) or self._checked.result(path)
            self._list.paths.add(path)
            found.append({**{k: r[k] for k in q.result('', '')}, **about(path, r), 'original': original or path})
        return found

    def show_copy(self, folder):
        path = self._copies().place(folder)
        if path:
            subprocess.Popen(f'explorer /select,"{path}"')

    def delete_copy(self, folder):
        """-> the names of the files that stay, by the reason. None when there is no such copy"""
        try:
            stays = self._copies().delete(folder)
            if self._gig and self._gig.folder == folder:
                self._gig.gone = True
            return stays
        except OSError as e:
            return f"DJ Helper can't write down what it deleted: {e.strerror}"

    # a playlist that gets ready for a gig. gig/plan.py decides, and gig/run.py does it. goal: a dict with sound, player and into

    def _memory(self):
        from gig.run import Memory
        self._kept = self._kept or Memory(settings.beside('gig.json'))
        return self._kept

    def _rest(self, path, why):
        """An upgrade leaves this track out because of that, or '' when it counts again."""
        with contextlib.suppress(OSError):
            self._memory().rest(path, why)
        if self._gig and (self._gig.upgrades() or self._gig.same()):
            self._gig.says(path, why)

    def _getting(self):
        """Why something else can't be started now, or ''"""
        if not self._gig or not self._gig.working():
            return ''
        what = 'upgrading tracks' if self._gig.upgrades() else ('converting tracks' if self._gig.converts() else 'putting the same file everywhere') if self._gig.same() else f'getting {self._gig.name} ready'
        return f'DJ Helper is {what}. Wait until it is finished, or stop it'

    def choices(self):
        """What there is on this PC and for the player to choose from."""
        return dict(players=list(players.PLAYERS), rekordbox=bool(rekordbox.program()))

    def open_rekordbox(self):
        if program := rekordbox.program():
            os.startfile(program)

    def plan(self, playlist, goal=None):
        """What would happen. goal: what was changed in it, the rest is what this playlist had the last time. Reads no music files, so
        it can be asked at every click. -> goal, tracks, size and seconds, like in plan.playlist(), what a copy
        will be called, and its kind. Or why there is none, as text"""
        try:
            p, tracks = self._whole(playlist)
        except copies.Problem as e:
            return str(e)
        goal = plan.goal(settings.load(), playlist, goal)
        kind = plan.kind(goal)
        return dict(goal=goal, kind=kind, copy=self._copies().called(playlist, p['name'], kind), **plan.playlist(tracks, goal, self._found_before, self._memory().kept, self._yours(), self._made_from))

    def _found_before(self, path):
        """-> the result for the better version that is there already, or None. Without reading it"""
        new = self._memory().get(path, 'found')
        known = new and self._checked.tracks().get(new)
        return {**known[1], 'size': files.size(known[0]), 'said': self._checked.said(new)} if known and known[0] == files.stamp(new) else None

    def _made_from(self, path, ending):
        """-> the files that this one was converted into before. Without reading them"""
        found = files.load(settings.beside('replaced.json')).get(os.path.normcase(path)), self._memory().get(path, ending)
        return [new for new in found if isinstance(new, str) and new.lower().endswith(ending) and files.stamp(new)]

    def _yours(self, of=None):
        """of: from Versions.yours(), when somebody has it already. -> a function: the result of a track, a goal, and paths that are no use -> the best other file of the track that can take its place, whether it's the
        same recording for sure, and the paths of all files that are. Or None. Reads no music files"""
        of, memory, playable = of or self._files.yours(), self._memory(), lambda r: not plan.what(r, dict(sound=plan.UPGRADE), mine=True)

        def best(r, goal, no=()):
            found, same = of(r['path'])
            fits = [f for f in found if f['r']['path'] not in no and files.stamp(f['r']['path']) and plan.helps(r, f['r'], goal, mine=True)]
            if fits and (chosen := memory.get(r['path'], 'chosen')):        # what the owner has picked counts more
                before = self._found_before(r['path'])
                if picked := [f for f in fits if files.same(f['r']['path'], chosen)]:
                    fits = picked
                elif before and files.same(before['path'], chosen) and plan.settles(before, goal) and plan.helps(r, before, goal):
                    return None
            if not fits:
                return None
            new = max(fits, key=lambda f: (q.bars(f['r']) == '3', not memory.kept(f['r']['path']), f['sure'], f['cues'], len(f['r'].get('lists') or []), playable(f['r'])))      # like betterFile() in the page
            return new['r'], new['sure'], same
        return best

    def _stays_put(self, path):
        """Whether a file can go into a playlist without being moved, or may be moved because the app made it. Not when it's the owner's and rekordbox doesn't know it."""
        from library import replace
        homes = [os.path.normcase(os.path.join(home, '')) for home in (settings.new_files(), settings.old_files())]
        if os.path.normcase(path).startswith(tuple(homes)):
            return True
        try:
            return replace.cues(self._library(), path) is not None
        except replace.NotThere:
            return False

    def get_ready(self, playlist, goal=None, alone=False):
        """Starts. alone: without Soulseek. -> '', 'login' when that is needed first, or why it can't as text"""
        from gig.run import Run
        if not self._replacing.acquire(blocking=self._files.reading):       # a file that is only read is done in a moment
            return 'DJ Helper is busy with your library. Try again in a moment'
        try:
            if why := self._getting():
                return why
            p, tracks = self._whole(playlist)
            goal = plan.goal(settings.load(), playlist, goal)
            run = Run(self, p, tracks, goal, alone)
            if run.searches() and not alone and not self._logged_in():
                return 'login'
            goals = settings.load().get('goals')
            with contextlib.suppress(OSError):      # then it's only not remembered
                settings.save(goal=goal, goals={**(goals if isinstance(goals, dict) else {}), playlist: goal})
            self._leave()
            self._gig = run
        except copies.Problem as e:
            return str(e)
        finally:
            self._replacing.release()
        threading.Thread(target=run.work, daemon=True).start()
        return ''

    def getting_ready(self):
        """How far it is, see Run.status() in gig/run.py."""
        return self._gig.status() if self._gig else dict(state='idle')

    def stop_getting_ready(self):
        if self._gig:
            self._gig.stop()

    def _leave(self):
        """Something else starts, or the app closes. What waits for an answer is written down, so that it doesn't just disappear."""
        if self._gig:
            self._gig.leave()

    def skip_soulseek(self):
        """While a gig waits for it. The rest gets done without it."""
        if self._gig and not self._gig.upgrades() and not self._gig.same():
            self._gig.alone = True

    def answer(self, path, what, alone=False, place=None):
        """What the owner decided about a track. 'use' or 'keep' is for a run that asks. 'good' or 'fake' counts in the list and is
        remembered, and a gig that asks gets it too. '' takes that back, and the gig asks again. alone: the gig goes on without Soulseek. place: the playlist where Keep both was pressed, or None
        -> rows: what is different in the list, see Tracks.say(). gig: whether a gig or an upgrade goes on with it. login: whether the gig needs that
        first, and still asks. Or why it can't, as text"""
        rows, login = [], False
        with self._replacing:
            run = self._gig
            now = run.heard(path) if run and not what else None
            if now and now != path and now in self._list.rows:
                return 'The new one is in the playlist already. Undo is in its row'
            if run and not what and not now and run.works_on(path):
                return self._getting()
            gig = run if run and (now == path or run.asks(path, what)) else None
            if gig and what == 'fake' and not gig.alone and not alone and not gig.has(path) and not self._logged_in():
                gig, login = None, True
            if what in ('good', 'fake', '') and path in self._list.rows:
                rows = self._list.say(path, what)
                if rows:
                    self._checked.say(path, what)
                    self._rest(path, '')        # something else is wanted now
            goes_on = gig and (gig.answer(path, what, alone, place) if what else gig.take_back(path))
            if goes_on and not what:
                self._activity.forget(gig.written)      # it's written down again when it's done
        if goes_on:
            threading.Thread(target=gig.work, daemon=True).start()
        return dict(rows=rows, gig=bool(gig), login=login)

    def upgrade(self, paths, place, also=None):
        """Finds better versions of these, or a lossless one of an MP3 320, and puts them into every playlist that has the old one. Outside of the library they only
        go to the new files. More of them can join while it works. place: the playlist where the button was, or None
        -> the same as get_ready()"""
        from gig.run import Run
        while self._gig and self._gig.upgrades() and self._gig.stopping():
            time.sleep(.05)                     # it only cleans up
        with self._replacing:                   # a track that is just being replaced is fine in a moment
            goal, wanted = plan.upgrade(settings.load(), self._list.folder == LIBRARY), set(paths)
            tracks = [r for r in self._list.results if r['path'] in wanted and r['search'] and plan.what(r, goal) == 'find']
            if not tracks:
                return ''
            yours = self._yours()
            there = lambda r: yours(r, goal) or (new := self._memory().get(r['path'], 'found')) and (q.state(r) != 'good' or q.bars(self._checked.result(new)) == '3')
            if not all(map(there, tracks)) and not self._logged_in():
                return 'login'
            was = self._gig.join(tracks, place, also) if self._gig and self._gig.upgrades() else ''
            if was in ('working', 'rekordbox'):
                return ''
            if was != 'almost':
                if why := self._getting():
                    return why
                self._leave()
                self._gig = Run(self, dict(id=place, name=''), tracks, goal, also=also)
        threading.Thread(target=self._gig.work, daemon=True).start()
        return ''

    def same_everywhere(self, tracks, place=None):
        """Puts the best file of each track into every playlist that has one of its files. tracks: [[winner_path, [old_path, ...]], ...].
        -> why it can't, as text, or ''"""
        from gig.run import Run
        while self._gig and self._gig.same() and self._gig.stopping():
            time.sleep(.05)
        with self._replacing:
            if self._list.folder != LIBRARY or not self._list.library:
                return ''
            shown = {r['path']: r for r in self._list.results}
            items = [(shown[win], [shown[p] for p in olds if p in shown and p != win]) for win, olds in tracks if win in shown]
            items = [(win, olds) for win, olds in items if olds or win.get('lists') and q.state(win) == 'good' and q.bars(win) == '3' and convert.into(win, False) == '.aiff']
            if not items:
                return ''
            goal = plan.same(settings.load())
            was = self._gig.join(items, place) if self._gig and self._gig.same() else ''
            if was in ('working', 'rekordbox'):
                return ''
            if was != 'almost':
                if why := self._getting():
                    return why
                self._leave()
                self._gig = Run(self, dict(id=place, name=''), items, goal)
        threading.Thread(target=self._gig.work, daemon=True).start()
        return ''

    # soulseek is only imported in these, so that opening the app doesn't wait for it

    def account(self):
        import soulseek
        login = soulseek.load_login()
        return dict(name=login[0] if login else '', share=settings.load().get('share', ''))

    def log_in(self, name, password):
        """-> what went wrong, or ''. Soulseek itself only sees it when the search starts."""
        import soulseek
        if not name.strip() or not password:
            return 'Type a name and a password.'
        try:
            soulseek.save_login(name.strip(), password)
        except (OSError, ValueError):
            return 'Windows could not save this login.'
        return ''

    def log_out(self):
        import soulseek
        self._adding.stop()
        if self._finder:
            self._finder.stop()                     # everything
        soulseek.forget_login()
        settings.save(share='')

    def choose_share(self):
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if picked:
            settings.save(share=os.path.normpath(picked[0]))

    def share_nothing(self):
        settings.save(share='')

    def _find_better(self, wanted, refuse, small):
        """For a run. wanted, refuse, small: like in soulseek.Finder.start()"""
        self._soulseek().start(wanted, 320, settings.new_files(), settings.load().get('share', ''), refuse, small)

    def _soulseek(self):
        import soulseek
        self._finder = self._finder or soulseek.Finder(settings.beside('soulseek.json'), into=convert.into, convert=convert.alone)
        return self._finder

    def _logged_in(self):
        import soulseek
        return bool(soulseek.load_login())

    def look(self, text, fresh=False):
        """A search by hand, for a new track. fresh: also when it's there from before. -> 'login' when that is needed first, 'short' when nothing was sent, or ''"""
        if sum(c.isalnum() for c in text) < 3:
            return 'short'
        if (fresh or not (self._finder and self._finder.knows(text))) and not self._logged_in():
            return 'login'
        self._soulseek().look(text.strip(), settings.new_files(), settings.load().get('share', ''), fresh)
        return ''

    def download(self, paths, small=False):
        """Versions of new tracks, as MP3 320 when small, otherwise as AIFF. -> 'login' when that is needed first, or ''"""
        if not self._logged_in():
            return 'login'
        player = plan.goal(settings.load(), None)['player']
        self._soulseek().download(paths, settings.new_files(), settings.load().get('share', ''),
                                  lambda r: not convert.lossless(r) and refused(r, player), small)
        return ''

    def add(self, path, playlist, have='', small=None):
        """A version of a new track goes to the end of this playlist, or only into the collection for None. small: like in download(), or None for
        what is there already. have: the path of the same track in the list. With small the new one takes its place in every playlist, and in
        this one too. Without it, that one is put in and nothing is downloaded.
        -> 'login' when a download needs that first, or ''"""
        now, version = self._list, next((v for v in self._versions() if v['path'] == path), None)
        if not version or now.folder != LIBRARY or not now.library or have and have not in now.rows \
                or playlist is not None and not any(p['id'] == playlist and not p['folder'] for p in now.playlists):
            return ''
        into = '' if small is None else 'mp3' if small else 'aiff'
        there = version['new'] and version['into'] == into or small is None and (have or version['new'])
        if not there and self.download([path], bool(small)):
            return 'login'
        self._adding.add(path, playlist, have, into, version)
        return ''

    def finding(self):
        """The searches by hand, their downloads, and what is on its way into a playlist: adds is like in Adding.status(), or None.
        state: like in soulseek/, or 'rekordbox' while something waits until that is closed"""
        adds = self._adding.status()
        if not self._finder and not adds:       # nothing was looked for yet, and nothing waits
            return dict(state='idle', new=[])
        s = self._finder.status() if self._finder else dict(state='idle', text='', new=[])
        for v in self._new_tracks(s):
            v['adds'] = adds.get(v['path'])
        waiting = [{**v, 'adds': adds.get(v['path'])} for v in self._adding.versions()]
        state, text, states = s['state'], s['text'], {a['state'] for a in adds.values()}
        if 'rekordbox' in states:
            state, text = 'rekordbox', next(a['text'] for a in adds.values() if a['state'] == 'rekordbox')
        elif states and state in ('idle', 'done', 'stopped'):
            state, text = ('working', '') if states != {'failed'} else ('problem', next(a['text'] for a in adds.values()))
        return dict(state=state, text=text, new=s['new'], waiting=waiting)

    def _new_tracks(self, status):
        """The versions of all searches by hand. A file that was moved or deleted by somebody else is gone from its row.
        into: 'aiff' or 'mp3', what it is or becomes"""
        found = [v for s in status['new'] for v in s['versions']]
        for v in found:
            v['new'] = v['new'] if os.path.isfile(v['new']) else ''
            v['into'] = {'.aiff': 'aiff', '.aif': 'aiff', '.mp3': 'mp3'}.get(os.path.splitext(v['new'])[1].lower(), v.get('into', ''))
        return found

    def _versions(self):
        return self._new_tracks(self._finder.status()) if self._finder else []

    def _library(self):
        """-> the library of the list, which is the only one that may be changed"""
        from library import replace
        path = self._list.library
        if not path or not os.path.isfile(path):
            raise replace.Stop("Your rekordbox library isn't there anymore. Is its drive plugged in?")
        return path

    def _cue_count(self, path):
        from library import replace
        return replace.cues(self._library(), path)

    def _cues(self, path):
        """What the owner should know about them, or ''. Stops when rekordbox is open."""
        cues = self._cue_count(path)
        return '' if not cues else 'Has 1 cue, and it stays with the old track' if cues == 1 else f'Has {cues} cues, and they stay with the old track'

    def _same(self, path, new):
        """Whether it's the same recording for sure."""
        from library import replace
        try:
            return apart(replace.compare, path, new) is not None
        except Exception:                       # one of them can't be read
            return False

    def undo(self, path, playlists, gig=False):
        """Takes back the last change that put this new track into one of these playlists, or into any for None. gig: everything that a gig
        changed goes back. That says nothing about this track, so the next upgrade may bring a better one again.
        -> the tracks that are different now, and those that are gone have away. Or why it can't, as text"""
        from gig.run import GIG
        from library import replace
        with self._replacing:
            if self._gig and not self._gig.upgrades() and not self._gig.same() and (why := self._getting()):     # it may need this file
                return why
            now = self._list
            r = next((r for r in now.results if r['path'] == path), None)
            offered = now.offered(path)
            c = next((c for c in reversed(offered) if playlists is None or set(c['lists']) & set(playlists)), None)
            if not r or not c:
                return 'The old file is gone. If it is in the Recycle Bin, restore it there first' if r and r['undo'] and not offered else []
            group = [x for x in reversed(offered) if x.get('group') == c['group']] if c.get('group') else [c]
            solo_convert = bool(c.get('group')) and not c['group'].startswith(GIG) and all(x['how'] == 'Converted' for x in group)
            rows = {}
            try:
                for i, x in enumerate(group):
                    for row in self._take_back(now, r, x, gig, last=i == len(group) - 1, solo_convert=solo_convert):
                        rows[os.path.normcase(row['path'])] = row
                    if self._gig:               # a gig that isn't over yet writes them down later
                        left = activity.without(self._gig.puts, path, x['lists'])
                        self._gig.gone = self._gig.gone or left != self._gig.puts
                        self._gig.puts = left
                    self._activity.gone(self._whose(), path, x['lists'])
            except (replace.Stop, replace.NotThere) as e:
                return str(e) or "It isn't in your rekordbox library"
            except OSError as e:
                return files.went_wrong(e)
            return list(rows.values())

    # the old versions. Nothing else takes away music of the owner, so a file stays when anything about it isn't sure

    def old_versions(self):
        """The fakes and the tracks below 320 that the upgraded tracks in the list replaced, each of them once. why: '' when it can go to the Recycle Bin.
        -> new, old, size, cues, doubt and why. doubt: nobody knows if the new one is the same version. new has all tracks that took its place. Or why none of them can go, as text. Copies the library, so only ask when it's shown"""
        from library import replace
        now, wanted, doubts = self._list, {}, {}
        kept = {os.path.normcase(c['old']) for changes in list(now.changes.values()) for c in changes if c['how'] in ('Converted', 'Same')}
        for r in list(now.results):
            ups = list(now.upgrades(r['path'])) if r.get('upgraded') else []
            doubt = next((c['doubt'] for c in ups if c.get('doubt')), '')      # also of one in between: the first one may be another version too then
            for c in ups:
                key = os.path.normcase(c['old'])
                if key not in kept and q.state(self._checked.result(c['old'])) in ('fake', 'low'):
                    wanted.setdefault(key, []).append((r['path'], c))
                    doubts[key] = doubts.get(key) or doubt
        if not wanted:
            return []
        try:
            library = self._library()
            used = {os.path.normcase(p) for p, lists in rekordbox.read(library)[0].items() if lists}
            cues = [(os.path.normcase(p), n) for p, n in rekordbox.cues(library).items()]
            originals = self._copies().originals()
        except (RuntimeError, replace.Stop) as e:
            return str(e)
        except OSError as e:
            return f"DJ Helper can't read which copies it made: {e.strerror}"
        return [dict(new=[new for new, _ in changes], old=changes[-1][1]['old'], size=files.size(files.stamp(changes[-1][1]['old'])), cues=sum(n for p, n in cues if p == key), doubt=doubts[key],
                     why=next(filter(None, (self._stays(new, c, used, originals) for new, c in changes)), ''))
                for key, changes in wanted.items()]

    def _stays(self, new, c, used, originals):
        """Why this old file can't go, or ''. used, originals: the paths that are in a playlist, and those that a copy needs"""
        old = c['old']
        try:
            if os.path.samefile(new, old):
                return 'The new file is gone'
        except OSError:                         # one of them isn't there, or nobody can tell
            return 'The new file is gone'
        if not q.good_enough(self._checked.result(new)):
            return "The new one isn't good enough"
        if os.path.normcase(old) in used:
            return "It's in a playlist again"
        if files.stamp(old) != c['stamp']:
            return 'It changed since you upgraded it'
        if os.path.normcase(old) in originals:
            return 'A copy of a playlist was made from it'
        return '' if bin.holds(old) else 'Its drive has no Recycle Bin'

    def delete_old(self, olds, cues=False, doubt=False):
        """Puts these old versions into the Recycle Bin, if they still can go. cues: also those with cues. doubt: also
        those whose new one may be another version. Only the button of one track says so.
        -> rows: the tracks that are different now, like in undo(). text: what happened"""
        with self._replacing:
            if why := self._getting():
                return dict(rows=[], text=why)
            now, found = self._list, self.old_versions()
            if isinstance(found, str):
                return dict(rows=[], text=found)
            found, gone, stay = {os.path.normcase(f['old']): f for f in found}, [], []
            for key in dict.fromkeys(map(os.path.normcase, olds)):
                if why := self._throw(found.get(key), cues, doubt):
                    stay.append(why)
                else:
                    gone.append(found[key]['old'])
            text = [('The old version is' if len(gone) == 1 else f'{len(gone)} old versions are') + ' in the Recycle Bin. To take '
                    + ('it' if len(gone) == 1 else 'them') + ' out of rekordbox too, plug in your drives and choose File > Display All Missing Files there.'] if gone else []
            if stay:
                text.append(f"{len(stay)} {'stays' if len(stay) == 1 else 'stay'}: {stay[0]}.")
            return dict(rows=now.went(), text=' '.join(text))

    @staticmethod
    def _throw(f, cues, doubt):
        """f: from old_versions(), or None. -> why it stays, or '' when it's in the Recycle Bin"""
        if not f:
            return "It isn't an old version anymore"
        if f['why'] or f['cues'] and not cues:
            return f['why'] or 'It has cues'
        if f['doubt'] and not doubt:
            return 'The new one may be another version'
        if files.used(f['old']):
            return 'Another program uses it'
        try:
            bin.throw(f['old'])
        except OSError:
            return "Windows couldn't put it into the Recycle Bin"
        return ''

    def _unify(self, winner, olds, target, place):
        """Puts target into every playlist of olds (and of winner when target was converted from it), as one undoable press."""
        from gig.run import SET
        group, puts, current = uuid.uuid4().hex, [], target
        swaps = ([(winner, 'Converted')] if not files.same(winner['path'], target['path']) else []) + [(old, 'Same') for old in olds]
        worst = min(olds, key=lambda r: ('broken', 'fake', 'unsure', 'low', 'good').index(q.state(r))) if olds else winner
        was, now = q.bars(worst), q.bars(target)
        if not files.same(winner['path'], target['path']):
            self._rest(winner['path'], '')
        for old in olds:
            if self._memory().tried(old['path']) == SET:        # nobody waits for its cues anymore
                self._rest(old['path'], '')
        try:
            for old, how in swaps:
                if files.same(old['path'], current['path']):        # it was made from the winner some other time, and is in a playlist already
                    continue
                path = self._swap(old['path'], current, how, group=group, puts=puts)
                current = {**current, 'path': path}
        finally:
            if puts:
                self._write_down(dict(what='same' if olds else 'convert', name=stem(winner['path']), place=place, was='' if was == now else was, now=now, path=current['path'], puts=puts))

    def _put_below(self, old, fresh, playlist, kept):
        """After Keep both: the new file goes right below the old one, so that the owner finds it. fresh: its result. kept: the files that keep
        their cues, and the first one is what it was made from. Changes the library"""
        from library import replace
        now = self._list
        new, added, place = replace.put_below(self._library(), old, fresh['path'], playlist, settings.beside('Library copies'))
        self._follow(fresh['path'], new)
        if said := self._checked.said(kept[0]):     # it sounds the same
            self._checked.say(new, said)
            fresh = {**fresh, 'said': said}
        if place:
            self._write_down(dict(what='both', name=stem(old), place=playlist, now=q.bars(fresh), path=new, puts=[[new, [playlist]]]))
            if self._list is now:               # like in _swap()
                now.comes({**fresh, 'path': new}, place, added, below=old, kept=kept)
        return new

    def _take_yours(self, old, yours, target, others, place, doubt, group):
        """A better file of the owner goes into the playlists of old and of these others, as one undoable press. target: yours, or what it was converted into.
        group: from Run._group(). -> like _swap()"""
        from gig.run import SET
        from library import replace
        puts, current = [] if self._gig.upgrades() else None, target        # a gig writes them down when it's done
        was = q.bars(self._list.rows.get(old) or self._checked.result(old))
        if self._memory().tried(old) == SET:        # nobody waits for its cues anymore
            self._rest(old, '')
        try:
            for path, how in [*((p, 'Converted' if files.same(p, yours) else 'Same') for p in others), (old, 'Replaced')]:
                try:
                    current = {**current, 'path': self._swap(path, current, how, doubt if how == 'Replaced' else '', group=group, puts=puts)}
                except replace.NotThere:            # the owner took that one out of rekordbox since the check
                    if path == old:
                        raise
        finally:
            if puts:
                self._write_down(dict(what='upgrade', name=stem(old), place=place, was=was, now=q.bars(target), path=current['path'], text=doubt, puts=puts))
        return current['path']

    def _swap_and_add(self, old, better, playlist, doubt, place):
        """Replaces old everywhere and adds the new file to playlist too, as one undoable press."""
        group, puts = uuid.uuid4().hex, []
        old_r = self._list.rows.get(old) or self._checked.result(old)
        new = self._swap(old, better, 'Replaced', doubt, group=group, puts=puts)
        try:
            if not self._is_in(new, playlist):
                self._put_in(new, playlist, None, group=group, puts=puts)
        finally:
            if puts:
                self._write_down(dict(what='upgrade', name=stem(old), place=place, was=q.bars(old_r), now=q.bars(better), path=new, text=doubt, puts=puts))
        return new

    def _swap(self, old, fresh, how, doubt='', group='', puts=None):
        """Changes the library. fresh: the result for the new file. doubt: what the owner should know next to Undo -> where the new file is now"""
        from gig.run import SET
        from library import replace
        now = self._list
        playlists = {p['id'] for p in now.playlists if not p['folder']} if now.folder == LIBRARY else None
        new, added, places = replace.put(self._library(), old, fresh['path'], settings.beside('Library copies'), playlists)
        self._follow(fresh['path'], new)
        self._swapped([p for p, _, _, taken in places if taken], old, new)
        self._remember(old, new)
        if how == 'Converted' and (said := self._checked.said(old)):        # it sounds the same
            self._checked.say(new, said)
            fresh = {**fresh, 'said': said}
        if how == 'Converted' and (why := self._memory().tried(old)) and why != SET:      # that one is about the old file: the new one gets the cues
            self._rest(new, why)
        put = [new, sorted({p for p, *_ in places})]
        if puts is not None:
            puts.append(put)
        elif self._gig and not self._gig.upgrades() and not self._gig.same():
            self._gig.puts.append([*put, *([group] if group else [])])
        elif self._gig and how == 'Replaced':
            self._write_down(dict(what='upgrade', name=stem(old), place=self._gig.place(old), was=q.bars(now.rows.get(old) or self._checked.result(old)),
                                  now=q.bars(fresh), path=new, text=doubt, puts=[put]))
        if self._list is now:                   # otherwise another check was started, and that sees it by itself
            now.now_is(old, {**fresh, 'path': new}, added, places, how, doubt, group)
        return new

    def _folder_of(self, playlist):
        """-> the folder where most tracks of this playlist are, or '' without any. Not the one of a copy, because that gets deleted"""
        paths = next((p['tracks'] for p in self._list.playlists if p['id'] == playlist), [])
        folders = [os.path.dirname(p) for p in paths if os.path.isfile(p)]
        names, copies = {os.path.normcase(f): f for f in folders}, self._copies().places()
        return next((names[f] for f, _ in collections.Counter(map(os.path.normcase, folders)).most_common() if f not in copies), '')

    def _found_for(self, old, new):
        """A download that takes the place of this track. It's written down first, so that an upgrade uses it whatever happens. -> why that
        can't start now, or ''"""
        for how in ('chosen', 'found'):         # in this order, because an upgrade that runs takes it as soon as it's found. With only one of them it asks or searches
            with contextlib.suppress(OSError):
                if self._memory().get(old, how) != new:
                    self._memory().keep(old, how, new)
        if self._list.folder != LIBRARY:
            return 'Waits until you open your rekordbox library again'
        if self._gig and not self._gig.upgrades() and (self._gig.working() or self._gig.state == 'almost'):
            return ('Waits until converting is finished' if self._gig.converts() else 'Waits until Same file everywhere is finished') if self._gig.same() else f'Waits until {self._gig.name} is ready for the gig'
        return ''

    def _is_in(self, path, playlist):
        """Whether this track of the list is in the playlist, or in the collection for None."""
        from library import replace
        r = next((r for r in self._list.results if r['path'] == path), None)
        if not r:
            raise replace.NotThere
        return playlist is None or playlist in r['lists']

    def _put_in(self, path, playlist, folder, group='', puts=None):
        """A new track goes into the library. folder: like in replace.add()"""
        from library import replace
        now = self._list
        fresh = folder is None and now.rows.get(path) or self._checked.result(path)
        new, added, place = replace.add(self._library(), path, playlist, folder, settings.beside('Library copies'))
        self._follow(path, new)
        put = [new, [place[0]] if place else []]
        if puts is not None:
            puts.append(put)
        else:
            self._write_down(dict(what='new', name=stem(new), place=playlist, now=q.bars(fresh), path=new, puts=[put]))
        if self._list is now:                   # like in _swap()
            now.comes({**fresh, 'path': new}, place, added, group)

    def _swapped(self, playlists, before, now):
        """Another file took the place of this track in these playlists, so their copies still match."""
        with contextlib.suppress(OSError):
            self._copies().swap(playlists, before, now)

    def _follow(self, before, now):
        """A file of ours was moved. Everything that remembers it has to know."""
        if now != before:
            self._checked.follow(before, now)
            self._files.follow(before, now)
            with contextlib.suppress(OSError):
                self._copies().follow(before, now)
            with contextlib.suppress(OSError):
                self._memory().follow(before, now)
            if self._finder:
                self._finder.follow(before, now)
            self._adding.follow(before, now)
            if self._gig and not self._gig.upgrades() and not self._gig.same():      # it may make its copy again
                self._gig.follow(before, now)

    def _converted_before(self, old, player, ending):
        """-> the result for a file that was made from this one and can take its place again, or None"""
        was, there = files.stamp(old), files.load(settings.beside('replaced.json')).get(os.path.normcase(old))
        if not was or there and (files.stamp(there) or was)[1] <= was[1]:     # the old one was changed after that
            there = None
        for new in (there, self._memory().get(old, ending)):
            if new and was and new.lower().endswith(ending):
                r = self._checked.result(new)
                if r['verdict'] != q.ERROR and not r['stops'] and not refused(r, player, False):
                    return r

    def _take_back(self, now, r, c, gig, last=True, solo_convert=False):
        from gig.run import KEPT, KEPT_BOTH, SET
        from library import replace
        new, old = r['path'], c['old']
        if c['how'] == 'Added':
            stays = any(not other['lists'] for other in now.changes[new] if other is not c)     # it was also added to the collection alone
            where, left = replace.take_out(self._library(), new, next(iter(c['places']), None), last and now.can_leave(new) and not stays,
                                           settings.new_files(), settings.beside('Library copies'))
            self._follow(new, where)
            kept = c.get('kept', [])
            for path in kept:                       # with only one there is no second version anymore
                if self._memory().tried(path) in (SET, KEPT_BOTH):
                    self._rest(path, KEPT_BOTH if len(kept) > 1 else KEPT)
            return now.goes(r, c, left) + self._with_tried([now.rows[p] for p in kept if now.rows.get(p) in now.results])
        kept = self._memory().tried(new) if self._memory().kept(new) else ''        # before the file moves
        still = [p for p, _, _, taken in c['places'] if taken and ('lists' not in r or p in r['lists'])]
        where, left = replace.take_back(self._library(), new, c['places'], last and now.can_leave(new), settings.new_files(), settings.beside('Library copies'))
        self._swapped(still, new, old)
        self._follow(new, where)
        rows = now.put_back(r, c, left)
        if (not r.get('lists') or c['how'] == 'Same') and files.load(settings.beside('replaced.json')).get(os.path.normcase(old)) == new:
            self._remember(old, None)
        if c.get('doubt'):                      # it was the wrong one, so nothing puts it in again by itself
            with contextlib.suppress(OSError):
                self._memory().forget(old)
        if c['how'] == 'Same' and not gig:
            self._rest(old, 'You kept both')
        elif c['how'] == 'Replaced' and not gig or c['how'] == 'Converted' and (kept or solo_convert and not gig):      # otherwise the next upgrade or convert puts the new one in again
            self._rest(old, kept if c['how'] == 'Converted' and kept else 'You kept the old one')
        return self._with_tried(rows)

    def _remember(self, path, new):
        """So that the old track isn't there again after the next check."""
        with contextlib.suppress(OSError):
            files.save(settings.beside('replaced.json'), **{os.path.normcase(path): new})

    def stop_finding(self, paths=None, text=''):
        """Only the new tracks, or only the versions with these paths, or only the search for this text. A gig or an upgrade goes on."""
        if not text:
            self._adding.stop(paths)
        if self._finder:
            self._finder.stop_new(paths, text)
