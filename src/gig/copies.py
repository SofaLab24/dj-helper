"""Makes a copy of a playlist for one export, smaller or for an older player, and throws it away again.

This is the only code that deletes finished music files, and only those that it converted itself: listed in its memory of that copy,
directly in the folder of that copy, and only while the original is there. See Copies._remove. Originals are only ever read.
"""
import contextlib
import json
import multiprocessing
import os
import threading
import time

import files
from check import realquality as q

from . import convert

SMALL, ANY = 'MP3 320', 'every CDJ and XDJ'         # the kinds of copies. The others are called like the player


class Problem(Exception):
    """Why a copy can't be made, for the screen."""


def _fine(name):
    """Only a name, without any way out of the folder."""
    return isinstance(name, str) and name != '' and name == files.clean(name)


def _files(found, ending):
    """What the memory says about files, without anything that can't be from us."""
    return {name: [was[0], was[1], was[2]] for name, was in (found.items() if isinstance(found, dict) else ())
            if _fine(name) and name.endswith(ending) and isinstance(was, list) and len(was) == 3 and isinstance(was[0], str)}


def _made(found, names):
    """What the memory says about how the converted files were, without anything that can't be right."""
    return {name: s for name, s in (found.items() if isinstance(found, dict) else ())
            if name in names and isinstance(s, list) and len(s) in (2, 4) and all(isinstance(n, int) for n in s)}


def _left(found):
    """What the memory says about tracks that went along with a reason, without damaged entries."""
    return [dict(path=x['path'], new=x['new'], text=x['text'], mark=x['mark'])
            for x in (found if isinstance(found, list) else ())
            if isinstance(x, dict) and all(isinstance(x.get(k), str) for k in ('path', 'new', 'text', 'mark')) and x['path'] and x['text']]


_one_at_a_time = threading.RLock()                  # changes of the memory
MOMENT = .5                 # seconds for another window that only tidies up or deletes a copy


class Copies:
    """memory: the file that remembers them. home: the folder that has a folder for each copy.

    In the memory, each copy has: playlist (its ID), name, kind, folder (only its name), when, deleted,
    files {name of the converted file: [original, size and time of the original]}, and plan, which is the same for
    those that are being made. made {name of the converted file: its size and time} is from when it was converted or used last, and older
    versions didn't write it down. While a new file takes its place, those of the new one come after it. A deleted copy stays in there as long as rekordbox still knows its tracks.
    music: whether it's in home. Without that it's from when they were all in before, and stays there until it's deleted, because
    rekordbox may know its tracks by that path."""

    def __init__(self, memory, home, before=''):
        self._memory, self._home, self._before = memory, home, before or home

    # ------------------------------------------------ the memory

    def _read(self):
        """OSError when it is there but can't be read. Whoever wants to change it has to stop then, or the other copies are forgotten."""
        try:
            return [self._entry(c) for c in files.read(self._memory)['copies'] if isinstance(c, dict) and _fine(c.get('folder'))]
        except (KeyError, TypeError):               # nothing there yet, or damaged
            return []

    def _seen(self):
        """Only to show something, never to change the memory."""
        with contextlib.suppress(OSError):
            return self._read()
        return []

    @staticmethod
    def _entry(c):
        ending = '.mp3' if c.get('kind') == SMALL else ('.aiff', '.mp3')
        when, of, found = c.get('when'), c.get('of'), _files(c.get('files'), ending)
        return dict(playlist=str(c.get('playlist')), name=str(c.get('name')), kind=str(c.get('kind')), folder=c['folder'],
                    when=when if isinstance(when, (int, float)) else 0, deleted=bool(c.get('deleted')), asks=bool(c.get('asks')),
                    music=bool(c.get('music')), of=[p for p in of if isinstance(p, str)] if isinstance(of, list) else [],
                    left=_left(c.get('left')), files=found, made=_made(c.get('made'), found), plan=_files(c.get('plan'), ending))

    def _save(self, copies):
        files.write(self._memory, json.dumps(dict(copies=copies)))

    def _keep(self, copy):
        """Writes down this one, and leaves the others."""
        copy['made'] = {name: s for name, s in copy['made'].items() if name in copy['files']}
        others = [c for c in self._read() if c['folder'].lower() != copy['folder'].lower()]
        self._save([*others, copy])

    # ------------------------------------------------ the folders

    def _folder(self, copy):
        return os.path.join(self._home if copy['music'] else self._before, copy['folder'])

    def _list(self, copy):
        return os.path.join(self._folder(copy), copy['folder'] + '.m3u8')

    def _ours(self, copy):
        """Whether it's a real folder in our own, and not a link to somewhere else."""
        folder = self._folder(copy)
        return _fine(copy['folder']) and os.path.isdir(folder) and not os.path.islink(folder) and not os.path.isjunction(folder)

    def _ours_still(self, copy, name, heard):
        """Whether this converted file is the one that was made, maybe with other tags. heard: from _listen()"""
        stamps = [files.stamp(p) for p in (copy['files'][name][0] if name in copy['files'] else '', os.path.join(self._folder(copy), name))]
        return self._still(copy, name) or heard.get(name) == (*stamps, True)

    def _remove(self, copy, name, original, heard={}):
        """The only place where a music file gets deleted. name: a converted file, or that with .part while it wasn't finished.
        heard: from _listen(). -> '' when it's gone, or why it stays: 'original' when that is gone, 'used', 'odd' when it can't be ours, or 'changed' when it may be another recording"""
        folder, path = self._folder(copy), os.path.join(self._folder(copy), name)
        listed = {**copy['files'], **copy['plan']}
        if not os.path.lexists(folder):
            return ''
        if not self._ours(copy) or not _fine(name) or original != listed.get(name.removesuffix('.part'), [None])[0]:
            return 'odd'
        try:
            if name not in os.listdir(folder):      # exactly this name, and not a short or a similar one
                return ''
            if os.path.islink(path) or not os.path.isfile(path):
                return 'odd'
            if not os.path.isabs(original) or not (files.stamp(original) or [0])[0]:
                return 'original'
            inside = os.path.normcase(os.path.realpath(folder)) + os.sep
            if os.path.samefile(original, path) or os.path.normcase(os.path.realpath(original)).startswith(inside):
                return 'original'                   # then this is the only one there is
            def throw():                            # looks each time, because whoever has it open may be writing into it
                if not name.endswith('.part') and not self._ours_still(copy, name, heard):
                    return 'changed'
                os.remove(path)
                return ''
            return files.patiently(throw)
        except OSError:
            return 'used'

    def _clear(self, copy):
        """The folder goes too, when nothing is left in it. What the owner put there stays."""
        if not copy['files'] and self._ours(copy):
            with contextlib.suppress(OSError):
                os.remove(self._list(copy))
            with contextlib.suppress(OSError):
                os.remove(self._list(copy) + '.new')
            with contextlib.suppress(OSError):
                os.rmdir(self._folder(copy))
        copy['deleted'] = not copy['files']

    def _take_back(self, copy):
        """What was being made goes away. The copy is what it was before."""
        for name, was in copy['plan'].items():
            if self._remove(copy, name + '.part', was[0]):
                copy['files'].setdefault(name, was)     # so it isn't forgotten
        copy['plan'] = {}
        if not copy['files'] and not os.path.isfile(self._list(copy)):      # one in which nothing is converted is a copy too
            self._clear(copy)
        self._keep(copy)

    def _tidy(self):
        """After the PC went off in the middle."""
        with _one_at_a_time, files.alone(self._memory) as alone:      # otherwise a copy is being made, maybe in another window
            for copy in self._read() if alone else ():
                if copy['plan']:
                    self._take_back(copy)

    # ------------------------------------------------ for the window

    def rows(self):
        """The copies that are there, the newest first. state: 'working', 'unfinished' or ''. playlist: the one it was made from"""
        with contextlib.suppress(OSError):
            self._tidy()
        found = []
        for c in self._seen():
            if not c['deleted'] and self._ours(c):
                sizes = [s[0] for s in (files.stamp(os.path.join(self._folder(c), name)) for name in c['files']) if s]
                state = 'working' if c['plan'] else 'unfinished' if c['asks'] or not os.path.isfile(self._list(c)) else ''
                found.append(dict(folder=c['folder'], playlist=c['playlist'], kind=c['kind'], when=c['when'], tracks=len(sizes), size=sum(sizes), state=state, of=c['of'], left=c['left']))
        return sorted(found, key=lambda c: -c['when'])

    def asks(self, folder, yes, left=None):
        """Writes down whether tracks in it still wait for the owner, and which ones went along with a reason."""
        with _one_at_a_time:
            copy = next((c for c in self._seen() if c['folder'] == folder), None)
            if copy:
                clean = copy['left'] if left is None else _left(left)
                if copy['asks'] != yes or copy['left'] != clean:
                    self._keep({**copy, 'asks': yes, 'left': clean})

    def place(self, folder):
        """-> what to show in the Explorer: the playlist file, or the folder when there is none"""
        c = next((c for c in self._seen() if c['folder'] == folder and self._ours(c)), None)
        return c and next((p for p in (self._list(c), self._folder(c)) if os.path.exists(p)), None)

    def places(self):
        """-> {folder: its copy}, also for those that rekordbox may still know after they were deleted"""
        return {os.path.normcase(os.path.normpath(os.path.join(home, c['folder']))): c for c in self._seen() for home in (self._before, self._home)}

    def without(self, tracks, playlists):
        """The library without the copies that were imported. A playlist of the owner with a converted track in it stays, without
        that track. tracks, playlists: from rekordbox.read()"""
        copies = self._seen()
        if not copies:
            return tracks, playlists
        places = self.places()
        known = {p: places.get(os.path.normcase(os.path.dirname(p))) for p in tracks}
        hidden = {p['id'] for p in playlists if any(known[t] and p['name'].startswith(known[t]['folder']) for t in p['tracks'])}
        names = {p['name'] for p in playlists}      # nothing in a copy has to be converted, so its name tells too
        inside = {c['folder']: {os.path.normcase(t) for t, _ in self.tracks(c['folder'])} for c in copies if c['folder'] in names}
        hidden |= {p['id'] for p in playlists if any(os.path.normcase(t) in inside.get(p['name'], ()) for t in p['tracks'])}
        still = {c['folder'] for c in known.values() if c}
        if any(c['deleted'] and c['folder'] not in still for c in copies):      # rekordbox forgot them, so we can too
            with _one_at_a_time, contextlib.suppress(OSError):
                self._save([c for c in self._read() if not c['deleted'] or c['folder'] in still])
        return ({p: [i for i in ids if i not in hidden] for p, ids in tracks.items() if not known[p]},
                [dict(p, holds=[i for i in p['holds'] if i not in hidden], tracks=[t for t in p['tracks'] if not known[t]])
                 for p in playlists if p['id'] not in hidden])

    def delete(self, folder, same=lambda original, new: False):
        """same: like in start(). -> None when it isn't there, otherwise the names of the files that stay, by the reason.
        Problem when a copy is being made, maybe in another window. Then nothing is deleted"""
        def known():
            return next((c for c in self._read() if c['folder'] == folder and not c['deleted']), None)
        before = known()
        heard = self._listen(before, same) if before and not before['plan'] else {}     # first, because it may take a moment
        with _one_at_a_time:
            self._tidy()
            with files.alone(self._memory, MOMENT) as alone:
                copy = known()
                if not copy:
                    return None
                if not alone:
                    raise Problem('DJ Helper is making this copy. Stop it first, or wait until it is ready.' if copy['plan'] else
                                  'DJ Helper is making a copy. Wait until it is ready, then press Delete this copy again.')
                if not before or copy['when'] != before['when']:
                    raise Problem('This copy was updated just now, so nothing was deleted. Press Delete this copy again if you still want that.')
                return self._throw_away(copy, heard)

    def _throw_away(self, copy, heard):
        """-> like delete()"""
        stay = {}
        for name, was in list(copy['files'].items()):
            why = self._remove(copy, name + '.part', was[0]) or self._remove(copy, name, was[0], heard)
            if why:
                stay.setdefault(why, []).append(name)
            if why in ('', 'changed'):              # it's the owner's now
                del copy['files'][name]
        self._clear(copy)
        self._keep(copy)
        return stay

    def follow(self, before, now):
        """DJ Helper moved this file. The copies that use it, as it is or converted, have to find it, and _remove needs it."""
        def same(path):
            return os.path.normcase(path) == os.path.normcase(before)
        with _one_at_a_time:
            copies = self._read()
            moved = [was for c in copies for was in (*c['files'].values(), *c['plan'].values()) if same(was[0])]
            for was in moved:
                was[0] = now
            of_moved = False
            for c in copies:
                if any(map(same, c['of'])):
                    c['of'] = [os.path.normcase(now) if same(p) else p for p in c['of']]
                    of_moved = True
                for item in c['left']:
                    for key in ('path', 'new'):
                        if item[key] and same(item[key]):
                            item[key] = now
                            of_moved = True
            if moved or of_moved:
                self._save(copies)
            for c in copies:
                with contextlib.suppress(OSError, ValueError):
                    with open(self._list(c), encoding='utf-8', newline='') as f:
                        lines = f.read().split('\r\n')
                    if any(map(same, lines)) and self._ours(c):
                        files.write(self._list(c), '\r\n'.join(now if same(line) else line for line in lines))

    def swap(self, playlists, before, now):
        """This track got another file in these playlists. Their copies still match."""
        ids, old, fresh = {str(p) for p in playlists}, os.path.normcase(before), os.path.normcase(now)
        if not ids or old == fresh:
            return
        with _one_at_a_time:
            copies = self._read()
            changed = False
            for c in copies:
                if c['playlist'] in ids and any(os.path.normcase(p) == old for p in c['of']):
                    c['of'] = [fresh if os.path.normcase(p) == old else p for p in c['of']]
                    changed = True
            if changed:
                self._save(copies)

    def _still(self, copy, name):
        """Whether this converted file is as it was. Without the stamp of an older version, only a date after the copy was made tells that it isn't"""
        now, then = files.stamp(os.path.join(self._folder(copy), name)), copy['made'].get(name)
        return now in (then[:2], then[2:]) if now and then else not (now and copy['when'] and now[1] > copy['when'] * 1e9)

    def _listen(self, copy, same):
        """Takes a moment for each file that somebody changed, so nobody may hold _one_at_a_time. same: like in start(). -> {converted file that was changed: the stamps of
        the original and of itself, and whether they sound the same}, or None when it was stopped"""
        found = {}
        for name, was in copy['files'].items() if self._ours(copy) else ():
            path = os.path.join(self._folder(copy), name)
            stamps = [files.stamp(p) for p in (was[0], path)]
            if None not in stamps and not self._still(copy, name):      # without the original nobody can tell, and it may be the only one there is
                sounds = same(was[0], path)
                if sounds is None:
                    return None
                if stamps == [files.stamp(p) for p in (was[0], path)]:
                    found[name] = (*stamps, sounds)
        return found

    def start(self, playlist, name, kind, tracks, into, of=None, same=lambda original, new: False):
        """Writes down what will be made. tracks: the results of all tracks, in their order. into(r): the ending of what it's
        converted into, or ''. of: the paths of the playlist in their order. same: whether two files are the same recording,
        or None when it was stopped. It may take a moment. What is converted stays when it's stopped, and the next one uses it. -> a Run, or None when it was stopped"""
        changed = self._listen(self._one(self._read(), str(playlist), name, kind), same)
        if changed is None:
            return None
        with _one_at_a_time:
            self._tidy()
            alone = files.alone(self._memory, MOMENT)
            try:
                if not alone.__enter__():
                    raise Problem('DJ Helper is making another copy. Wait until it is ready.')
                return Run(self, alone, *self._plan(str(playlist), name, kind, tracks, into, changed), same, [n for n, (*_, sounds) in changed.items() if not sounds], of=of)
            except BaseException:
                alone.__exit__(None, None, None)
                raise

    def called(self, playlist, name, kind):
        """What the folder and the playlist of this copy are called, or will be."""
        return self._one(self._seen(), str(playlist), name, kind)['folder']

    def tracks(self, folder):
        """-> its tracks in their order, as the path and the original. That is '' for one that wasn't converted"""
        c = next((c for c in self._seen() if c['folder'] == folder and not c['deleted'] and self._ours(c)), None)
        try:
            paths = self._lines(c)
        except (OSError, ValueError, TypeError):        # it was deleted, or never finished
            return []
        made = {os.path.normcase(os.path.join(self._folder(c), n)): was[0] for n, was in c['files'].items()}
        return [(p, made.get(os.path.normcase(p), '')) for p in paths]

    def _lines(self, c):
        with open(self._list(c), encoding='utf-8', newline='') as f:
            return [line for line in f.read().split('\r\n') if line and line[0] != '#']

    def converted(self):
        """-> the files that were converted for the copies: path, original, the folder of the copy, and whether nobody changed it. Without those whose original changed"""
        return [(os.path.join(self._folder(c), name), was[0], c['folder'], self._still(c, name)) for c in self._seen() if not c['deleted'] and self._ours(c)
                for name, was in c['files'].items() if files.stamp(was[0]) == was[1:]]

    def originals(self):
        """The tracks of the owner that a copy needs, without capitals: _remove() only deletes a converted file while its original is there,
        and what didn't have to be converted is in the playlist file as it is. OSError when anything of that can't be read"""
        needs = set()
        for c in self._read():
            needs.update(was[0] for was in (*c['files'].values(), *c['plan'].values()))
            if os.path.lexists(self._list(c)):
                try:
                    needs.update(self._lines(c))
                except ValueError as e:
                    raise OSError(0, f"{c['folder']}.m3u8 is damaged") from e
        return set(map(os.path.normcase, needs))

    def _one(self, copies, playlist, name, kind):
        """-> this copy: the one from before, or a new one that isn't in the memory yet. One that is there keeps its name when the playlist
        gets another one. When there are more, it's the one with the name of the playlist, otherwise the newest"""
        same = [c for c in copies if (c['playlist'], c['kind']) == (playlist, kind)]
        copy = max((c for c in same if not c['deleted'] and self._ours(c)), key=lambda c: (c['name'] == name, c['when']), default=None)
        copy = copy or next((c for c in same if c['name'] == name), None)
        if copy and (copy['deleted'] or not os.path.lexists(self._folder(copy))):
            copy['music'] = True                    # nothing is left in the old place
        if copy and os.path.lexists(self._folder(copy)) and not self._ours(copy):
            copy = None
        if not copy:
            stem, end, taken = files.clean(name, 60) or 'Playlist', f' ({kind})', {c['folder'].lower() for c in copies}
            folder = files.free(stem, end, lambda n: n.lower() in taken or os.path.lexists(os.path.join(self._home, n)))
            copy = dict(playlist=playlist, name=name, kind=kind, folder=folder, when=0, deleted=False, asks=False, music=True, of=[], left=[], files={}, made={}, plan={})
        return copy

    def _plan(self, playlist, name, kind, tracks, into, changed):
        """changed: from _listen(). -> the copy, and its tracks as (path, result, name of the converted file or '')"""
        copy = self._one(self._read(), playlist, name, kind)
        folder = self._folder(copy)
        there = {n.lower() for n in os.listdir(folder)} if os.path.isdir(folder) else set()
        for n, (_, stamp, sounds) in changed.items():
            if sounds and n in copy['files']:       # only its tags are different
                copy['made'][n] = stamp
            elif not sounds:                        # it's the owner's now, so nothing here uses or deletes it anymore
                copy['files'].pop(n, None)
        names = {}                                  # original -> ending -> the converted file from before
        for n, was in copy['files'].items():
            names.setdefault(os.path.normcase(was[0]), {})[os.path.splitext(n)[1]] = n
        taken, items, need, done = there | {n.lower() for n in copy['files']}, [], 0, {}
        for r in tracks:
            key, new = os.path.normcase(r['path']), ''
            if key in done:
                items.append(done[key])
                continue
            ending, had = into(r), names.get(key, {})
            if ending or r['verdict'] == q.MISSING and had:
                stamp, new = files.stamp(r['path']), had.get(ending, '') if ending else next(iter(had.values()))
                if stamp and (new.lower() not in there or copy['files'][new][1:] != stamp):
                    new = new or convert.new_name(r['path'], folder, ending, taken)
                    copy['plan'][new] = [r['path'], *stamp]
                    need += convert.will_take(r, new.endswith('.mp3'))
            done[key] = r['path'], r, new
            items.append(done[key])
        try:
            convert.check_space(need, os.path.dirname(folder))
            copy['deleted'] = False
            self._keep(copy)
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            raise Problem(f"DJ Helper can't write into {os.path.dirname(folder)}: {e.strerror}") from e
        return copy, items


class Run:
    """One copy that is being made. state: 'working', then 'done', 'stopped' or 'failed'. text: why it failed.
    why: path -> what went wrong with this track: 'broken', 'missing', 'used' or 'changed'. ready: the paths of the originals that are converted.
    stays: the names of the files that may be another recording now, so they aren't part of the copy anymore"""

    def __init__(self, copies, alone, copy, items, same, stays, of=None):
        self._same, self.stays = same, stays
        self._copies, self._alone, self._copy, self._items = copies, alone, copy, items
        self._of = list(of) if of is not None else None
        self._named = set()                         # the converted files that have their name already
        self._stop = multiprocessing.Event()
        self.folder = copy['folder']
        self.state, self.text, self.why, self.ready = 'working', '', {}, set()

    def stop(self):
        self._stop.set()

    def work(self):
        """Takes as long as it takes."""
        state = 'failed'
        try:
            results = self._convert()
            heard = None if self._stop.is_set() else self._copies._listen(self._copy, self._same)       # what was changed while it converted
            with _one_at_a_time:
                if heard is None or self._stop.is_set():
                    self._copies._take_back(self._copy)
                    state = 'stopped'
                elif 'full' in results.values():
                    self._copies._take_back(self._copy)
                    self.text = 'The disk is full. Make some space, then start again.'
                else:
                    self._finish(results, heard)
                    state = 'done'
        except Exception as e:
            self.text = f'The copy could not be made: {getattr(e, "strerror", None) or e}'
        finally:
            self._alone.__exit__(None, None, None)
            self.state = state

    def _convert(self):
        """-> {name: what convert.one() says}"""
        folder, results = self._copies._folder(self._copy), {}

        def heard(name, why):
            results[name] = why
            if not why:
                self._name(name)
                self.ready.add(self._copy['plan'][name][0])
        if self._stop.is_set():
            return results
        convert.several({name: (was[0], os.path.join(folder, name), name.endswith('.mp3')) for name, was in self._copy['plan'].items()}, self._stop, heard)
        return results

    def _name(self, name):
        """The converted file gets its name now, so that it's still there after stopping, or when the PC goes off. The playlist file
        doesn't know it yet. One that was there before has to wait, because the playlist file uses it. First the memory: a file
        that it knows and that isn't there is just converted again."""
        copy, path = self._copy, os.path.join(self._copies._folder(self._copy), name)
        with _one_at_a_time, contextlib.suppress(OSError):
            if name not in copy['files']:
                copy['files'][name] = copy['plan'][name]
                copy['made'][name] = files.stamp(path + '.part')
                self._copies._keep(copy)
                files.patiently(os.rename, path + '.part', path)
                self._named.add(name)

    def _finish(self, results, heard):
        """Those that take the place of one from before get their names, and the playlist file is written. When the PC goes off
        in the middle of this, the playlist file is missing, and the originals have no time in the memory, so that they are converted again.
        heard: from Copies._listen()"""
        copies, copy = self._copies, self._copy
        folder, plan, before = copies._folder(copy), copy['plan'], copy['files']
        for name, why in results.items():
            if why:
                self.why[plan[name][0]] = 'broken'
                copies._remove(copy, name + '.part', plan[name][0])     # still there after a crash
        made = {name: was for name, was in plan.items() if not results[name]}
        there = {name: files.stamp(os.path.join(folder, name)) for name in made if name not in self._named}
        for name in [n for n, stamp in there.items() if stamp and not copies._ours_still(copy, n, heard)]:
            copies._remove(copy, name + '.part', plan[name][0])     # the next copy makes it under another name
            self.why[plan[name][0]] = 'changed'
            self.stays.append(name)
            del made[name], there[name]
            before.pop(name, None)
        copy['files'] = {**before, **{name: [made[name][0], 0, 0] for name in there}}
        copy['made'].update({name: [*(stamp or []), *files.stamp(os.path.join(folder, name + '.part'))] for name, stamp in there.items()})
        with contextlib.suppress(FileNotFoundError):
            os.remove(copies._list(copy))
        copies._keep(copy)
        for name, was in made.items():
            path = os.path.join(folder, name)
            try:
                if name in there:
                    def put():                      # looks each time, like in Copies._remove()
                        if files.stamp(path) != there[name]:
                            raise OSError
                        os.replace(path + '.part', path)
                    new = files.stamp(path + '.part')
                    files.patiently(put)
                    copy['made'][name] = new
                copy['files'][name] = was
            except OSError:                         # the one from before is playing somewhere. It stays
                copies._remove(copy, name + '.part', was[0])
                self.why[was[0]] = 'used'
                copy['made'][name] = there[name] or copy['made'][name]
        lines, used = ['#EXTM3U'], set()
        for path, r, name in self._items:
            here = name and name in copy['files'] and (name not in plan or name in made) and os.path.isfile(os.path.join(folder, name))
            if not here and not os.path.isfile(path):
                self.why[path] = 'missing'
                continue
            if here:
                used.add(name)
            lines += [f"#EXTINF:{round(r['seconds']) or -1},{r['search']}", os.path.join(folder, name) if here else path]
        for name, was in list(copy['files'].items()):       # of tracks that left the playlist
            why = 'used' if name in used else copies._remove(copy, name, was[0], heard)
            if why == 'changed':
                self.stays.append(name)
            if why in ('', 'changed'):
                del copy['files'][name]
        files.write(copies._list(copy), '\r\n'.join(lines) + '\r\n')
        for name in copy['files']:                  # from now on it's known for those from an older version too
            if name not in copy['made'] and (stamp := files.stamp(os.path.join(folder, name))):
                copy['made'][name] = stamp
        copy.update(plan={}, when=time.time(), left=[], **({'of': self._of} if self._of is not None else {}))
        copies._keep(copy)
