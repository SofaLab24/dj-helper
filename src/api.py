"""What the page can ask for: everything behind the buttons. gig.py, soulseek.py, copies.py and replace.py do the long work."""
import base64
import contextlib
import itertools
import os
import re
import struct
import subprocess
import threading
import time
import zlib
from concurrent.futures import ProcessPoolExecutor

import webview

import copies
import files
import players
import realquality as q
import rekordbox
import settings
from checked import Checked, about
from players import refused

LIBRARY = 'your rekordbox library'      # what the page calls it too. Anything else is the path of a folder


def png(img):
    """One grey value per point."""
    h, w = img.shape
    rows = b''.join(b'\0' + row.tobytes() for row in img)

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 3)) + chunk(b'IEND', b''))


def file_name(name):
    """A name Windows accepts. The end stays when it is too long: the playlist and the quality are there."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', name)[-100:].strip(' .') + '.txt'


def _same(a, b):
    return os.path.normcase(a) == os.path.normcase(b)


def apart(work, *args):
    """In another process, because a damaged file can crash the one that reads it."""
    with ProcessPoolExecutor(1) as pool:
        return pool.submit(work, *args).result()


class Api:
    """Everything the page can call. Only touches files that were part of the scan or that were found on Soulseek."""

    def __init__(self):
        self._window = self._finder = None
        self._replacing = threading.Lock()      # one file at a time
        self._changes = {}                      # new file -> what it replaced, for Undo. The last one is at the end
        self._added = set()                     # new files that we put into the collection
        self._checked = Checked()
        self._kept = None                       # the memory of what was found and converted
        self._gig = None                        # the playlist that is getting ready for a gig or the upgrade, now or the last time
        self._stop = threading.Event()
        self._reset('')

    def _reset(self, folder):
        self._folder, self._results, self._paths, self._playlists = folder, [], set(), []
        self._rows = {}                         # path -> the result, also for tracks that were replaced
        self._found, self._news = [], []        # what the check found and what a run changed after that. The page has seen some of it
        self._total, self._state, self._error = 0, 'scanning' if folder else 'idle', ''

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
        def find():
            return {p: dict(folder=os.path.dirname(os.path.relpath(p, folder))) for p in q.find_audio(folder)}, []
        return self._start(os.path.normpath(folder), find)

    def which_library(self):
        """The rekordbox library to use, and whether it was chosen by hand."""
        chosen = settings.load().get('library')
        if chosen and os.path.isfile(chosen):
            return dict(path=chosen, chosen=True)
        return dict(path=rekordbox.find(), chosen=False)

    def choose_library(self):
        """-> None if cancelled, otherwise what went wrong, or '' if it can be used"""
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
                was = self.which_library()['path']
                settings.save(library=None if usual and _same(path, usual) else path)
                if not was or not _same(path, was):
                    self._changes, self._added, self._gig = {}, set(), None     # they belong to the other one
        except (RuntimeError, OSError) as e:
            return str(e)
        return ''

    def library(self):
        def find():
            with self._replacing:               # a change that is just being made counts
                tracks, playlists = self._copies().without(*rekordbox.read(self.which_library()['path']))
            here, new = {os.path.normcase(p) for p in tracks}, files.load(settings.beside('replaced.json'))
            return {p: dict(lists=ids) for p, ids in tracks.items()     # without those that were replaced and are in no playlist
                    if ids or os.path.normcase(new.get(os.path.normcase(p), '')) not in here}, playlists
        return self._start(LIBRARY, find)

    def _start(self, folder, find):
        """find() -> {path: extra facts about that track}, playlists"""
        self._stop.set()
        self._stop = stop = threading.Event()
        self._reset(folder)
        results, paths, rows, seen = self._results, self._paths, self._rows, self._found

        def work():
            error = ''
            try:
                found, playlists = find()
                paths.update(found)
                if self._stop is stop:
                    self._total, self._playlists = len(found), playlists
                stamps, checked = {p: files.stamp(p) for p in found}, self._checked.tracks()
                gone = [q.result(p, q.MISSING, f'This file is gone. It was at {p}') for p, s in stamps.items() if not s]
                same = {p: dict(checked[p][1]) for p, s in stamps.items() if s and p in checked and checked[p][0] == s}
                for r in itertools.chain(gone, same.values(), q.scan([p for p, s in stamps.items() if s and p not in same], stop)):
                    if r['path'] not in same and r['verdict'] not in (q.MISSING, q.ERROR):
                        self._checked.add(stamps[r['path']], r)
                    r.update(found[r['path']], **about(r['path'], r))
                    if folder == LIBRARY:
                        self._can_undo(r)
                    rows[r['path']] = r
                    results.append(r)
                    seen.append(r)
            except Exception as e:
                error = str(e)
            if self._stop is stop:      # not replaced by a newer scan
                self._error, self._state = error, 'done'
            self._checked.save()
        threading.Thread(target=work, daemon=True).start()
        return self._folder

    def cancel(self):
        self._stop.set()

    def status(self, seen):
        """seen: how many results the page has. The playlists come with the first ones."""
        state, results = self._state, self._found[seen:]        # in this order, so 'done' never misses any
        return dict(state=state, total=self._total, error=self._error, folder=self._folder, stopped=self._stop.is_set(),
                    results=results, playlists=[] if seen else self._playlists)

    def changed(self, seen):
        """What a run changed in the list since the page looked the last time: the path of the old track, and the tracks that are
        different now. Those that are gone have away"""
        return self._news[seen:]

    def spectrogram(self, path):
        if path not in self._paths:
            return None
        try:
            return 'data:image/png;base64,' + base64.b64encode(png(q.spectrogram(path, 640, 336))).decode()
        except Exception:
            return None

    def _known(self, path):
        return bool(path) and (path in self._paths or bool(self._gig) and any(t['new'] == path for t in self._gig.status()['tracks'])
                               or bool(self._finder) and any(v['new'] == path for v in self._new_tracks(self._finder.status())))

    def play(self, path):
        if self._known(path):
            os.startfile(path)

    def reveal(self, path):
        if self._known(path):
            subprocess.Popen(f'explorer /select,"{path}"')

    def export(self, name, paths):
        """A text file to copy from: one track per line, each of them once."""
        picked = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=file_name(name),
                                                 file_types=('Text file (*.txt)',))
        if not picked:
            return None
        path = picked if isinstance(picked, str) else picked[0]
        if not path.lower().endswith('.txt'):   # it gets opened, so it has to be a text file
            path += '.txt'
        names = {r['path']: r['search'] for r in self._results}
        lines = {}
        for p in paths:
            if p in names:
                lines.setdefault(names[p].casefold(), names[p])
        try:
            with open(path, 'w', encoding='utf-8', errors='replace', newline='\r\n') as f:
                f.writelines(line + '\n' for line in lines.values())
        except OSError as e:
            return f'Could not save: {e.strerror}'
        with contextlib.suppress(OSError):      # it is saved, also when nothing can open it
            os.startfile(path)
        return f"{len(lines)} track{'' if len(lines) == 1 else 's'} saved to {path}"

    # a copy of a playlist for one export. The page calls a copy by the name of its folder

    def _copies(self):
        return copies.Copies(settings.beside('copies.json'), settings.new_files(), settings.old_files())

    def _whole(self, playlist):
        """-> the playlist, and what is known about its tracks now, in their order"""
        p = next(p for p in self._playlists if p['id'] == playlist)
        rows = [self._rows.get(t) for t in p['tracks']]
        if None in rows:
            raise copies.Problem('This playlist was only checked in part. Press Look again in the settings first.')
        return p, rows

    def copies(self):
        return self._copies().rows()

    def copy_tracks(self, folder):
        """The tracks of a copy in their order, like the results in status(). Only reads a file that nobody knows yet."""
        import gig
        found = []
        for path, original in self._copies().tracks(folder):
            was = original and (self._rows.get(original) or self._checked.result(original))
            r = self._rows.get(path) or was and q.state(was) != 'broken' and gig.turned(was, path) or self._checked.result(path)
            self._paths.add(path)
            found.append({**{k: r[k] for k in q.result('', '')}, **about(path, r)})
        return found

    def show_copy(self, folder):
        path = self._copies().place(folder)
        if path:
            subprocess.Popen(f'explorer /select,"{path}"')

    def delete_copy(self, folder):
        """-> the names of the files that stay, by the reason. None when there is no such copy"""
        try:
            return self._copies().delete(folder)
        except OSError as e:
            return f"DJ Helper can't write down what it deleted: {e.strerror}"

    # a playlist that gets ready for a gig. gig.py decides everything. goal: a dict with sound, player and into

    def _memory(self):
        import gig
        self._kept = self._kept or gig.Memory(settings.beside('gig.json'))
        return self._kept

    def _getting(self):
        """Why something else can't be started now, or ''"""
        if not self._gig or not self._gig.working():
            return ''
        what = 'upgrading tracks' if self._gig.upgrades() else f'getting {self._gig.name} ready'
        return f'DJ Helper is {what}. Wait until it is finished, or stop it'

    def choices(self):
        """What there is on this PC and for the player to choose from."""
        return dict(players=list(players.PLAYERS), rekordbox=bool(rekordbox.program()))

    def open_rekordbox(self):
        if program := rekordbox.program():
            os.startfile(program)

    def plan(self, playlist, goal=None):
        """What would happen. goal: what was changed in it, the rest is what this playlist had the last time. Reads no music files, so
        it can be asked at every click. -> goal, tracks, size and seconds, like in gig.plan(), and what a copy
        will be called. Or why there is none, as text"""
        import gig
        try:
            p, tracks = self._whole(playlist)
        except copies.Problem as e:
            return str(e)
        goal = gig.goal(settings.load(), playlist, goal)
        return dict(goal=goal, copy=self._copies().called(playlist, p['name'], gig.kind(goal)), **gig.plan(tracks, goal, self._found_before))

    def _found_before(self, path):
        """-> the result for the better version that is there already, or None. Without reading it"""
        new = self._memory().get(path, 'found')
        known = new and self._checked.tracks().get(new)
        return {**known[1], 'size': files.size(known[0])} if known and known[0] == files.stamp(new) else None

    def get_ready(self, playlist, goal=None, alone=False):
        """Starts. alone: without Soulseek. -> '', 'login' when that is needed first, or why it can't as text"""
        import gig
        if not self._replacing.acquire(blocking=False):
            return 'DJ Helper is busy with your library. Try again in a moment'
        try:
            if why := self._getting():
                return why
            p, tracks = self._whole(playlist)
            goal = gig.goal(settings.load(), playlist, goal)
            run = gig.Run(self, p, tracks, goal, alone)
            if run.searches() and not alone and not self._logged_in():
                return 'login'
            goals = settings.load().get('goals')
            with contextlib.suppress(OSError):      # then it's only not remembered
                settings.save(goal=goal, goals={**(goals if isinstance(goals, dict) else {}), playlist: goal})
            self._gig = run
        except copies.Problem as e:
            return str(e)
        finally:
            self._replacing.release()
        threading.Thread(target=run.work, daemon=True).start()
        return ''

    def getting_ready(self):
        """How far it is, see gig.Run.status()."""
        return self._gig.status() if self._gig else dict(state='idle')

    def stop_getting_ready(self):
        if self._gig:
            self._gig.stop()

    def skip_soulseek(self):
        """While a gig waits for it. The rest gets done without it."""
        if self._gig and not self._gig.upgrades():
            self._gig.alone = True

    def answer(self, path, what, alone=False):
        """For a track that waits for the owner: 'good' or 'fake', 'use' or 'keep'. -> the same as get_ready()"""
        with self._replacing:
            if not self._gig or not self._gig.asks(path, what):
                return ''
            self._gig.alone = self._gig.alone or alone
            if what == 'fake' and not self._gig.alone and not self._logged_in():
                return 'login'
            goes_on = self._gig.answer(path, what)
        if goes_on:
            threading.Thread(target=self._gig.work, daemon=True).start()
        return ''

    def upgrade(self, paths, place):
        """Finds better versions of these, and puts them into every playlist that has the old one. Outside of the library they only
        go to the new files. More of them can join while it works. place: the playlist where the button was, or None
        -> the same as get_ready()"""
        import gig
        while self._gig and self._gig.upgrades() and self._gig.stopping():
            time.sleep(.05)                     # it only cleans up
        with self._replacing:                   # a track that is just being replaced is fine in a moment
            goal, wanted = gig.upgrade(settings.load(), self._folder == LIBRARY), set(paths)
            tracks = [r for r in self._results if r['path'] in wanted and r['search'] and gig.what(r, goal) == 'find']
            if not tracks:
                return ''
            if any(not self._memory().get(r['path'], 'found') for r in tracks) and not self._logged_in():
                return 'login'
            was = self._gig.join(tracks) if self._gig and self._gig.upgrades() else ''
            if was in ('working', 'rekordbox'):
                return ''
            if was != 'almost':
                if why := self._getting():
                    return why
                self._gig = gig.Run(self, dict(id=place, name=''), tracks, goal)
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
        self.stop_finding()
        soulseek.forget_login()
        settings.save(share='')

    def choose_share(self):
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if picked:
            settings.save(share=os.path.normpath(picked[0]))

    def share_nothing(self):
        settings.save(share='')

    def _find_better(self, wanted, types, refuse, mp3_first):
        """For a run. wanted, refuse: like in soulseek.Finder.start()"""
        self._soulseek().start(wanted, 320, settings.new_files(), types, settings.load().get('share', ''), refuse, mp3_first)

    def _soulseek(self):
        import soulseek
        self._finder = self._finder or soulseek.Finder(settings.beside('soulseek.json'))
        return self._finder

    def _logged_in(self):
        import soulseek
        return bool(soulseek.load_login())

    def _types(self, player):
        """What a new file may be when nothing gets converted."""
        import soulseek
        return soulseek.TYPES + (('.flac',) if player and 'FLAC' in players.PLAYERS[player][1] else ())

    def look(self, text):
        """A search by hand, for a new track. -> 'login' when that is needed first, 'short' when nothing was sent, or ''"""
        if sum(c.isalnum() for c in text) < 3:
            return 'short'
        if not (self._finder and self._finder.knows(text)) and not self._logged_in():
            return 'login'
        self._good_enough()
        self._soulseek().look(text.strip(), settings.new_files(), settings.load().get('share', ''))
        return ''

    def _good_enough(self):
        """Which versions of new tracks are shown. -> the player that has to take them"""
        import gig
        player = gig.goal(settings.load(), None)['player']
        self._soulseek().good_enough(320, self._types(player))
        return player

    def download(self, paths):
        """Versions of new tracks. -> 'login' when that is needed first, or ''"""
        if not self._logged_in():
            return 'login'
        player = self._good_enough()
        self._soulseek().download(paths, settings.new_files(), settings.load().get('share', ''), lambda r: refused(r, player))
        return ''

    def finding(self):
        """The searches by hand, and their downloads."""
        if not self._finder:                    # nothing was looked for yet
            return dict(state='idle', new=[])
        s = self._finder.status()
        self._new_tracks(s)
        return dict(state=s['state'], text=s['text'], new=s['new'])

    def _new_tracks(self, status):
        """The versions of all searches by hand. A file that was moved or deleted is gone from its row."""
        found = [v for s in status['new'] for v in s['versions']]
        for v in found:
            v['new'] = v['new'] if os.path.isfile(v['new']) else ''
        return found

    def _cues(self, path):
        """What the owner should know about them, or ''. Stops when rekordbox is open."""
        import replace
        cues = replace.cues(self.which_library()['path'], path)
        return '' if not cues else 'Has 1 cue, and it stays with the old track' if cues == 1 else f'Has {cues} cues, and they stay with the old track'

    def _same(self, path, new):
        """Whether it's the same recording for sure."""
        import replace
        try:
            return apart(replace.compare, path, new) is not None
        except Exception:                       # one of them can't be read
            return False

    # what is in the list is always what another check would show: a track that was replaced only has the playlists that are
    # left, without any it is gone, and the new one is a track of its own

    def undo(self, path, playlists):
        """Takes back the last change that put this new track into one of these playlists, or into any for None.
        -> the tracks that are different now, and those that are gone have away. Or why it can't, as text"""
        import replace
        with self._replacing:
            if self._gig and not self._gig.upgrades() and (why := self._getting()):     # it may need this file
                return why
            r = next((r for r in self._results if r['path'] == path), None)
            c = next((c for c in reversed(self._changes.get(path, [])) if playlists is None or c['lists'] & set(playlists)), None)
            if not r or not c:
                return []
            try:
                return self._take_back(r, c)
            except (replace.Stop, replace.NotThere) as e:
                return str(e) or "It isn't in your rekordbox library"
            except OSError as e:
                return files.went_wrong(e)

    def _swap(self, old, fresh, playlists, how):
        """Changes the library. fresh: the result for the new file. -> where the new file is now"""
        import replace
        results = self._results
        new, added, places = replace.put(self.which_library()['path'], old, fresh['path'], settings.beside('Library copies'), playlists)
        self._follow(fresh['path'], new)
        if rows := self._now_is(results, old, {**fresh, 'path': new}, added, places, how):
            self._news.append(dict(old=old, rows=rows))
        return new

    def _follow(self, before, now):
        """A file of ours was moved. Everything that remembers it has to know."""
        if now != before:
            with contextlib.suppress(OSError):
                self._copies().follow(before, now)
            with contextlib.suppress(OSError):
                self._memory().follow(before, now)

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

    def _now_is(self, results, old, fresh, added, places, how):
        """After a change. fresh: the result for the new file. how: 'Replaced' or 'Converted'"""
        new = fresh['path']
        self._remember(old, new)
        if self._results is not results:        # another check was started, and that sees it by itself
            return None
        self._paths.add(new)
        if added:
            self._added.add(new)
        lists, same, there = {p for p, *_ in places}, [r for r in results if _same(r['path'], old)], next((r for r in results if _same(r['path'], new)), None)
        if not same:                            # the check was stopped before it came to this one
            return None
        if not there:
            there = {**fresh, **about(new, fresh),
                     **({'lists': []} if 'lists' in same[0] else {'folder': same[0]['folder']})}
            results.append(there)
            self._rows[new] = there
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
            tracks[:] = [there['path'] if _same(t, old) else t for t in tracks if taken or not _same(t, old)]
        self._changes.setdefault(there['path'], []).append(dict(old=old, lists=lists, places=places, lost=lost, how=how))
        self._can_undo(there)
        return [*(r if r in results else {**r, 'away': True} for r in same), there]

    def _take_back(self, r, c):
        import replace
        new, old, results = r['path'], c['old'], self._results
        needed = any(x['old'] == new for changes in self._changes.values() for x in changes)     # for the Undo of another track
        where, left = replace.take_back(self.which_library()['path'], new, c['places'], new in self._added and not needed, settings.new_files(), settings.beside('Library copies'))
        self._follow(new, where)
        self._changes[new].remove(c)
        for n, (was, lists) in enumerate(c['lost']):        # there may have been another check since then
            c['lost'][n] = self._rows.setdefault(was['path'], {'lists': [], **was}), lists
            self._paths.add(was['path'])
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
        if not r.get('lists') and files.load(settings.beside('replaced.json')).get(os.path.normcase(old)) == new:
            self._remember(old, None)
        if left or 'lists' not in r:
            results.remove(r)
            self._added.discard(new)
        self._can_undo(r)
        return [r if r in results else {**r, 'away': True}, *(was for was, _ in c['lost'])]

    def _in(self, r, plus=(), minus=()):
        """Which playlists the track is in now, in their order."""
        if 'lists' in r:
            now = {*r['lists'], *plus} - {*minus}
            r['lists'] = [p['id'] for p in self._playlists if p['id'] in now]

    def _tracks(self, playlist):
        return next((p['tracks'] for p in self._playlists if p['id'] == playlist), [])

    def _can_undo(self, r):
        """For the page: how it got there, what it was before, and the playlists of each change that can be taken back."""
        changes = self._changes.get(r['path'], [])
        was = changes and changes[-1]['lost'] and changes[-1]['lost'][0][0]
        r.update(became=changes[-1]['how'] if changes else '', was=dict(name=was['name'], state=was['state']) if was else None,
                 undo=[sorted(c['lists']) for c in changes])

    def _remember(self, path, new):
        """So that the old track isn't there again after the next check."""
        with contextlib.suppress(OSError):
            files.save(settings.beside('replaced.json'), **{os.path.normcase(path): new})

    def stop_finding(self):
        if self._finder:
            self._finder.stop()
