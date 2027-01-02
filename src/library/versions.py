"""Which files are the same track: what the app made or found for another one, and what has the same name, length and sound.
versions.json remembers what the sound and the owner said, so that the same two files are only compared and asked about once."""
import contextlib
import itertools
import os
import shutil
import tempfile
import threading

import files
import settings
from check import realquality as q
from check.checked import about
from check.names import MIXES, words
from gig import plan
from tracks import LIBRARY

from . import rekordbox

APART = 3                       # how many seconds may be between two files of the same track


def _key(path):
    return os.path.normcase(path)


def named(r):
    """What two files of the same track have in common in their names"""
    return words(r['search'] or os.path.splitext(os.path.basename(r['path']))[0]) - MIXES


def alike(rows):
    """rows: {key: result} -> the pairs that may be the same track, by their names and lengths"""
    names = {}
    for key, r in rows.items():
        if r['seconds'] and (name := named(r)):
            names.setdefault(name, []).append(key)
    return [(a, b) for keys in names.values() for a, b in itertools.combinations(keys, 2) if abs(rows[a]['seconds'] - rows[b]['seconds']) <= APART]


def near(rows):
    """The pairs that have another name, but may be the same track all the same, like with "(Clean)" behind it"""
    names, found = sorted((r['seconds'], key, named(r)) for key, r in rows.items() if r['seconds'] and named(r)), []
    for i, (seconds, a, one) in enumerate(names):
        for later, b, two in itertools.islice(names, i + 1, None):
            if later - seconds > 1:
                break
            if one != two and len(one & two) >= .75 * min(len(one), len(two)):
                found.append((a, b))
    return found


def _apart(x, y, other):
    return any(frozenset((a, b)) in other for a in x for b in y)


def together(same, other, yes=(), no=frozenset()):
    """same, other: pairs. yes, no: those where the owner said so, which counts more. -> {key: all keys of its track}. A file belongs to a track
    when it's the same as one of its files, and other than none"""
    tracks = {}
    for pairs, against in ((same, other | no), (yes, no)):
        for a, b in pairs:
            x, y = tracks.setdefault(a, {a}), tracks.setdefault(b, {b})
            if x is not y and not _apart(x, y, against):
                x |= y
                tracks.update(dict.fromkeys(y, x))
    return tracks


def unsure(tracks, pairs, no, listed):
    """What to ask the owner, once for every two tracks. tracks, no: like in together(). pairs: those that nobody is sure about. listed: the keys of the files
    in the list, because the answer changes nothing for the others. -> the pair, and the file in the list that each of the two stands for"""
    asked = set()
    for two in pairs:
        a, b = sorted(two)
        x, y = tracks.get(a, {a}), tracks.get(b, {b})
        both = frozenset((frozenset(x), frozenset(y)))
        shows = [next((k for k in (key, *sorted(track)) if k in listed), None) for key, track in ((a, x), (b, y))]
        if x is not y and None not in shows and both not in asked and not _apart(x, y, no):
            asked.add(both)
            yield (a, b), shows


class Versions:
    """In versions.json, two paths have: their stamps, what the sound said, which is 'same' or 'other', and what the owner said. Before that, it's 'sound'."""

    def __init__(self, api):
        self._api, self._lock = api, threading.Lock()
        self._busy = None                       # the list whose files are being compared
        self.reading = False                    # whether it's the one that holds Api._replacing
        self.skip = set()                       # what couldn't be read or compared. The next start tries again
        self._cues = None, {}                   # the stamps of the library, and what is in it

    def _heard(self):
        """-> {two keys: what the sound said, and the owner}, without files that have changed since"""
        found = {}
        for pair, e in files.load(settings.beside('versions.json')).items():
            two = pair.split('|')
            if len(two) == 2 and isinstance(e, list) and len(e) == 4 and e[2] in ('same', 'other') and e[3] in ('same', 'other', 'sound') and None not in e[:2] and [files.stamp(p) for p in two] == e[:2]:
                found[frozenset(two)] = e[2], e[3]
        return found

    def say(self, pair, what):
        """The owner's answer. pair: from shown(). what: 'same', 'other', or '' to take it back"""
        if frozenset(pair.split('|')) in self._heard():         # otherwise one of them changed, and is compared again
            path = settings.beside('versions.json')
            files.save(path, **{pair: [*files.load(path)[pair][:3], what or 'sound']})

    def follow(self, before, now):
        """This file was moved, and is still the same."""
        a, b, path = _key(before), _key(now), settings.beside('versions.json')
        changes = {}
        for pair, e in files.load(path).items():
            two = pair.split('|')
            if a in two and len(two) == 2 and isinstance(e, list) and len(e) == 4:
                other = 1 - two.index(a)
                (first, one), (second, another) = sorted([(b, files.followed(e[1 - other], now)), (two[other], e[other])], key=lambda x: x[0])
                changes.update({pair: None, f'{first}|{second}': [one, another, *e[2:]]})
        if changes:
            with contextlib.suppress(OSError):
                files.save(path, **changes)

    def _files(self, now):
        """-> every file that is there, by its key: path, r and copy. r is None when nobody has read it yet, and copy is the folder of the copy
        that it belongs to. Then the pairs that are the same for sure, those that are when they sound the same, and those of them that count until somebody has listened. And
        those that the owner is asked about: when they sound different, and when they sound the same"""
        found, made, maybe, fresh, memory = {}, [], [], set(), self._api._memory()
        then, compared = memory.then(), files.load(settings.beside('versions.json'))

        def there(path, copy='', source=None):
            key = _key(path)
            if key not in found and path.lower().endswith(q.AUDIO) and (stamp := files.stamp(path)):
                r, known = now.rows.get(path), self._api._checked.tracks().get(path)
                if not r and known and known[0] == stamp:
                    r = {**known[1], 'said': self._api._checked.said(path)}
                if not r and source and q.state(source) != 'broken':
                    r = plan.turned(source, path)
                found[key] = dict(path=path, r=r, copy=copy)
            return key if key in found else ''

        def touched(c, a, b, new):              # whether the new file changed since. Older versions wrote no now, and then it's only known when it was found, converted or compared
            stamp, two = files.stamp(new), sorted((a, b))
            e = compared.get('|'.join(two))
            return c['now'] != stamp if 'now' in c else any(s != stamp for s in then.get(b, ())) \
                or isinstance(e, list) and len(e) == 4 and e[two.index(b)] != stamp

        for path in [r['path'] for r in list(now.results)] + now.left_out:
            there(path)
        def before(path, seen=()):              # what was there before a file that is deleted by now
            for c in now.changes.get(path, []):
                if c['old'] and c['old'] not in (path, *seen):
                    yield from [there(c['old'])] if files.stamp(c['old']) else before(c['old'], (path, *seen))

        for new, changes in list(now.changes.items()):
            for c in changes:
                if c['old'] and not files.stamp(c['old']) and (b := there(new)):
                    maybe += [(a, b) for a in before(c['old'], (new,)) if a and a != b]
                elif c['old'] and (a := there(c['old'])) and (b := there(new)):
                    unchanged = files.stamp(c['old']) == c['stamp']
                    (made if c['how'] == 'Converted' and unchanged and self._is_still(memory, c, new) else maybe).append((a, b))
                    if not c.get('doubt') and unchanged and not touched(c, a, b, new):       # or the list would have two rows as long as an upgrade works
                        fresh.add(frozenset((a, b)))
        replaced, todo = files.load(settings.beside('replaced.json')), list(found)
        while todo:                             # what was found for a track may have been converted after that
            key = todo.pop()
            f = found[key]
            for how in ('.aiff', '.mp3', 'found', ''):
                new, sure = memory.get(f['path'], how) if how else replaced.get(key), how in plan.ENDINGS.values()
                if isinstance(new, str) and new and _key(new) != key:
                    unseen = _key(new) not in found
                    if b := there(new, source=f['r'] if sure else None):
                        (made if sure else maybe).append((key, b))
                        todo += [b] if unseen else []
        for path, original, copy, still in self._api._copies().converted():
            if (a := _key(original)) in found and (b := there(path, copy, found[a]['r'] if still else None)):
                found[b]['copy'] = copy
                (made if still else maybe).append((a, b))
        sure, results = set(map(frozenset, made)), {b for _, b in made}         # what it was made from is compared, and that's enough
        rows = {k: f['r'] for k, f in found.items() if f['r'] and k not in results}
        named_, others = ([two for two in map(frozenset, pairs) if two not in sure] for pairs in (alike(rows), near(rows)))
        return found, made, [two for two in dict.fromkeys([*map(frozenset, maybe), *named_]) if two not in sure], fresh, named_, others

    @staticmethod
    def _tracks(found, made, maybe, fresh, heard):
        """-> like together(), for what _files() and _heard() know"""
        sounds = lambda two: heard[two][0] if two in heard else 'same' if two in fresh else ''
        yes, no = ({two for two, (_, said) in heard.items() if said == what and two <= found.keys()} for what in ('same', 'other'))
        return together([*made, *(two for two in maybe if sounds(two) == 'same')], {two for two, (sound, _) in heard.items() if sound == 'other'}, yes, no), no

    @staticmethod
    def _sure(found, made, tracks, heard, more=()):
        """-> {key: the keys of all that are the same recording for sure}: one was made from the other, or they sound the same. more: pairs that count too"""
        pairs = [*made, *more, *(tuple(two) for two, (sound, _) in heard.items() if sound == 'same' and two <= found.keys())]
        return together([(a, b) for a, b in pairs if b in tracks.get(a, ())], frozenset())

    def families(self):
        """For the old versions, see old.py. -> the tracks with several files, each as {key: path, r and copy like in _files(), sure, linked, said and known}, and the files that
        may belong to it, but nobody has compared them yet. sure: the keys of all files that are the same recording for sure, or that an upgrade put there without a doubt.
        Those are compared before one of them goes. linked: the keys of all that belong together by what was compared, said, made or replaced, and where nobody changed a file since.
        said: whether the owner said that it's the same track as another one of it. known: whether something like that is about this file as it is now, and another one of the track.
        What an upgrade replaced belongs to the track too, when the sound is another one"""
        now = self._api._list
        if now.folder != LIBRARY or not now.library or now.state != 'done':
            return []
        found, made, maybe, fresh, _, _ = self._files(now)
        heard, memory = self._heard(), self._api._memory()
        tracks, no = self._tracks(found, made, maybe, fresh, heard)
        told = [tuple(two) for two, (sound, who) in heard.items() if two <= found.keys() and (who == 'same' or (sound, who) == ('same', 'sound'))]
        linked = told + [(a, b) for a, b in made if self._made(memory, found[a]['path'], b)]
        put, doubts, about_ = [], set(), {*told, *((b, a) for a, b in linked), *made}         # about_: the first one of each is as it was then
        for new, changes in list(now.changes.items()):
            for c in changes:
                a, b = _key(c['old']), _key(new)
                if c['old'] and a != b and a in found and b in found:
                    put.append((a, b))
                    if c.get('doubt'):
                        doubts.add(frozenset((a, b)))
                    if files.stamp(c['old']) == c['stamp']:
                        about_.add((a, b))
                        if self._is_still(memory, c, new):
                            linked.append((a, b))
        sure = self._sure(found, made, tracks, {two: e for two, e in heard.items() if two not in doubts}, [tuple(two) for two in fresh if two not in heard])
        every = together([(a, b) for t in {id(t): t for t in tracks.values()}.values() for a, b in itertools.pairwise(sorted(t))], no, put, no)
        said, linked = [two for two, (_, who) in heard.items() if who == 'same'], together(linked, no)
        tell = lambda k, t: dict(found[k], sure=sure.get(k, {k}), linked=linked.get(k, {k}), said=any(k in two and two <= t for two in said), known=any(a == k and b in t for a, b in about_))
        return [({k: tell(k, t) for k in sorted(t)}, [found[k] for two in maybe if two not in heard and len(two & t) == 1 for k in two - t])
                for t in {id(t): t for t in every.values()}.values() if len(t) > 1]

    @staticmethod
    def _is_still(memory, c, new):
        """Whether the new file is the one that this change put there. In older versions only the memory knows that, and without it nobody does."""
        if 'now' in c:
            return c['now'] == files.stamp(new)
        return any(_key(memory.get(c['old'], how) or '') == _key(new) for how in ('found', 'chosen', os.path.splitext(new)[1].lower()))

    @staticmethod
    def _made(memory, a, b):
        """Whether b was made from a, and both are as they were then."""
        new = memory.get(a, os.path.splitext(b)[1].lower()) if b.lower().endswith(tuple(plan.ENDINGS.values())) else None
        return bool(new) and _key(new) == _key(b)

    def same(self, a, b):
        """Whether these two are the same recording for sure, as they are now. Compares them when nobody has done that yet"""
        memory, two = self._api._memory(), sorted((a, b), key=_key)
        if self._made(memory, a, b) or self._made(memory, b, a):
            return True
        if known := self._heard().get(frozenset(map(_key, two))):
            return known[0] == 'same' and known[1] != 'other'      # the owner counts more
        stamps, same = [files.stamp(p) for p in two], self._api._same(*two)
        if None in stamps or stamps != [files.stamp(p) for p in two]:
            return False
        with contextlib.suppress(OSError):
            self.keep({'|'.join(map(_key, two)): [*stamps, 'same' if same else 'other', 'sound']})
        return same

    def handed(self, old, stay, sure):
        """Before old is deleted. sure: whether it's the same recording as the one that stays. -> for keep(): what was said about old and another file, for the one that stays"""
        a, b, heard, found = _key(old), _key(stay), self._heard(), {}
        for two, (sound, who) in heard.items():
            if a not in two or b in two:
                continue
            c, = two - {a}
            there = heard.get(frozenset((b, c)))
            if who == 'sound' and (there or not sure) or there and there[1] != 'sound':     # an answer about the two themselves counts more
                continue
            keys = sorted((b, c))
            found['|'.join(keys)] = [*map(files.stamp, keys), there[0] if there else sound if sure else 'other', who]
        return found

    @staticmethod
    def keep(found):
        """OSError when it can't be written down."""
        files.save(settings.beside('versions.json'), **found)

    def yours(self, known=None):
        """For an upgrade and a gig. -> a function: path -> the other files of its track that are no part of a copy, each with r, cues and sure, and the paths of
        all that are the same recording for sure: one was made from the other, or they sound the same. The others are only together because the owner said so,
        or an upgrade did it. known: what _files() and _heard() said, when somebody has it already"""
        now = self._api._list
        if now.folder != LIBRARY or not now.library:
            return lambda path: ([], [])
        found, made, maybe, fresh, heard = known or (*self._files(now)[:4], self._heard())
        tracks, _ = self._tracks(found, made, maybe, fresh, heard)
        sure, cues = self._sure(found, made, tracks, heard), self._cues[1]

        def of(path):
            key = _key(path)
            same = sure.get(key, {key}) - {key}
            return [dict(r={'size': files.size(files.stamp(found[k]['path'])), **found[k]['r']}, cues=cues.get(k, 0), sure=k in same)
                    for k in sorted(tracks.get(key, ())) if k != key and found[k]['r'] and not found[k]['copy']], [found[k]['path'] for k in sorted(same)]
        return of

    def shown(self):
        """For the page. Starts to compare what wasn't compared yet, but not while a gig or an upgrade needs the files. Then it's asked again after that.
        -> tracks: the paths of each track that has several files. asks: the pairs that only the owner can decide about, the paths to show for them, and whether they sound the same. files: what there is to know about those that aren't in the list.
        better: the tracks that have a better file already, so an upgrade searches nothing for them. cues: how many there are, by the path without capitals. working: whether there is more in a moment"""
        now = self._api._list
        if now.folder != LIBRARY or not now.library or now.state != 'done':
            return dict(tracks=[], asks=[], said=[], files=[], better=[], cues={}, working=False)
        with self._lock:
            working = self._busy is now         # asked first, or it could end in between and nobody would look again
            found, made, maybe, fresh, named_, others = self._files(now)
            heard = self._heard()
            if not working and not now.stop.is_set() and self._left(found, [*maybe, *others], heard):
                working = True
                if not self._api._getting():
                    self._busy = now
                    threading.Thread(target=self._work, args=(now,), daemon=True).start()
        now.paths.update(f['path'] for f in found.values())
        tracks, no = self._tracks(found, made, maybe, fresh, heard)
        doubts = [two for pairs, sound in ((named_, 'other'), (others, 'same')) for two in pairs if heard.get(two) == (sound, 'sound')]
        listed = {r['path'] for r in now.results}
        cues, goal = self._count(now.library, working), plan.upgrade(settings.load(), True)
        best = self._api._yours(self.yours((found, made, maybe, fresh, heard)))
        return dict(tracks=[[found[k]['path'] for k in keys] for keys in {id(t): t for t in tracks.values()}.values() if len(keys) > 1],
                    asks=[dict(pair='|'.join(two), paths=[found[k]['path'] for k in shows], same=heard[frozenset(two)][0] == 'same')
                          for two, shows in unsure(tracks, doubts, no, set(map(_key, listed)))],
                    said=[dict(pair='|'.join(sorted(two)), paths=[found[k]['path'] for k in sorted(two)], what=who)
                          for two, (_, who) in heard.items() if who in ('same', 'other') and two <= found.keys()],
                    files=[{**{k: f['r'][k] for k in ('path', 'claims', 'kbps')}, **about(f['path'], f['r']), 'copy': f['copy']}
                           for f in found.values() if f['r'] and f['path'] not in listed],
                    better=[r['path'] for r in list(now.results) if len(tracks.get(_key(r['path']), ())) > 1 and plan.what(r, goal) == 'find' and best(r, goal)],
                    cues=cues, working=working)

    @staticmethod
    def _stamps(library):
        return [library, files.stamp(library), files.stamp(library + '-wal')]

    def changed(self):
        """Whether rekordbox wrote something since the cues were counted. Only looks at the dates of its files."""
        library = self._api._list.library
        return bool(library) and self._stamps(library) != self._cues[0]

    def _count(self, library, old):
        """The cues. Copies the library, so only when that has changed. old: the last ones are fine for now"""
        stamps = self._stamps(library)
        if stamps != self._cues[0] and not (old and self._cues[0] and self._cues[0][0] == library):
            with contextlib.suppress(RuntimeError):
                found = {}
                for path, n in rekordbox.cues(library).items():
                    found[_key(path)] = found.get(_key(path), 0) + n
                self._cues = stamps, found
        return self._cues[1] if self._cues[0] and self._cues[0][0] == library else {}

    def _left(self, found, maybe, heard):
        """-> the files that nobody has read, and then every two that have to be compared"""
        return [k for k, f in found.items() if not f['r'] and k not in self.skip] \
            + [two for two in maybe if two not in heard and two not in self.skip and all(found[k]['r'] for k in two)]

    def _work(self, now):
        try:
            while True:                         # once more at the end, because the list may be different by now
                found, _, maybe, _, _, others = self._files(now)
                left = self._left(found, [*maybe, *others], self._heard())
                if not left:
                    return
                for what in left:               # with a short break, for whoever waits to move a file
                    if self._api._list is not now or now.stop.wait(.01) or not self._listen(what, found, now):
                        return
        finally:
            self._busy = None
            self._api._checked.save()

    @contextlib.contextmanager
    def _alone(self):
        """While a file of the owner is open, nobody moves or deletes it, and no gig or upgrade begins. -> whether none of them needs the files"""
        with self._api._replacing:
            self.reading = True
            try:
                yield not self._api._getting()
            finally:
                self.reading = False

    def _listen(self, what, found, now):
        """what: one of _left(). It listens to copies of two files, so that nobody has to wait longer than it takes to copy them.
        -> whether it can go on"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with self._alone() as free:
                if not free:
                    return False
                keys = [what] if isinstance(what, str) else sorted(what)
                paths = [found[k]['path'] for k in keys]
                stamps = [files.stamp(p) for p in paths]
                if None in stamps:              # it was moved or deleted since the last look
                    return True
                if isinstance(what, str):
                    if q.state(self._api._checked.result(paths[0])) == 'broken':
                        self.skip.add(what)
                    return True
                try:
                    copies = [shutil.copyfile(p, os.path.join(tmp, f'{i}{os.path.splitext(p)[1]}')) for i, p in enumerate(paths)]
                except OSError:                 # like when the disk is full
                    self.skip.add(what)
                    return True
            same = self._api._same(*copies)
        if not now.stop.is_set():               # when the app closes, it may have been cut off
            try:
                files.save(settings.beside('versions.json'), **{'|'.join(keys): [*stamps, 'same' if same else 'other', 'sound']})
            except OSError:
                self.skip.add(what)
        return True
