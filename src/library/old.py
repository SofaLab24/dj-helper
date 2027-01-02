"""The old versions: the files of a track that has a better or an equal one. This decides what can go to the Recycle Bin and checks it, and bin.py
does it. Nothing else takes away music of the owner, so a file stays when anything about it isn't sure.

One file of each track always stays. It's chosen before anything goes, and it has to be in a playlist, while an old version can't be in one.
So two files can never be the reason to delete each other.
"""
import contextlib
import os

import av

import files
from check import realquality as q
from gig import convert

from . import bin, rekordbox
from .versions import APART

AIFF, WHOLE, MP3 = 'aiff', 'lossless', 'mp3'        # what stays, the best first. WHOLE is a WAV or FLAC that isn't an AIFF yet
OTHER, SAID = 'The better one may be another version', "Only you said that it's the same track"
GONE, CHANGED, SWAPPED = 'The better one is gone', 'It changed since DJ Helper compared it', 'The better one changed since DJ Helper compared it'


class _Unsure(Exception):
    """Why none of them can go, for the screen."""


def whole(path):
    """-> how many seconds of sound there are, after reading all of it"""
    with av.open(path) as c:
        return sum(f.samples / f.sample_rate for f in q._frames(c, c.streams.audio[0]))


def kind(r):
    """-> as what this file can be the one that stays, or ''"""
    if q.state(r) != 'good':
        return ''
    if convert.lossless(r):
        return WHOLE if convert.into(r, False) else AIFF
    return MP3 if r['claims'].startswith('MP3') else ''


def leftover(r, stays):
    """Whether this file isn't needed next to a good one of that kind."""
    if q.state(r) in ('fake', 'low'):
        return True
    return q.state(r) != 'broken' and (stays == AIFF or stays == MP3 and not convert.lossless(r))


def perhaps(path, r):
    """Whether this file can be a good lossless one, as far as anybody knows. r: None when nobody has read it"""
    if not r or q.state(r) == 'broken':
        return not path.lower().endswith('.mp3')
    return convert.lossless(r) and q.state(r) not in ('fake', 'low')


def more(old, new):
    """What a FLAC, WAV or AIFF has that the good AIFF doesn't, or ''. Also for a fake, because the check can be wrong"""
    if not convert.lossless(old) or kind(new) != AIFF:
        return ''
    if not all(r[k] for r in (old, new) for k in ('rate', 'bits', 'channels')):
        return "Nobody can tell if the AIFF has all of it"
    if old['rate'] > new['rate']:
        return f"It has {old['rate'] / 1000:g} kHz, and the AIFF only {new['rate'] / 1000:g}"
    if old['bits'] > new['bits']:
        return f"It has {old['bits']} bits, and the AIFF only {new['bits']}"
    return 'It has more channels than the AIFF' if old['channels'] > new['channels'] else ''


class _Needs:
    """What is needed right now, by the paths without capitals. Copies the library"""

    def __init__(self, api):
        from . import replace
        try:
            library = api._library()
            tracks, playlists = rekordbox.read(library)
            self.cues = {}
            for p, n in rekordbox.cues(library).items():
                self.cues[os.path.normcase(p)] = self.cues.get(os.path.normcase(p), 0) + n
        except (RuntimeError, replace.Stop) as e:
            raise _Unsure(str(e)) from e
        self.own = {os.path.normcase(p) for p, lists in api._copies().without(tracks, playlists)[0].items() if lists}       # without imported copies
        try:
            copied = api._copies().originals()
        except OSError as e:
            raise _Unsure(f"DJ Helper can't read which copies it made: {e.strerror}") from e
        try:
            waits = api._adding.needs()
        except OSError as e:
            raise _Unsure(f"DJ Helper can't read which tracks are waiting: {e.strerror}") from e
        asked = api._gig.needs() if api._gig else []
        self._who = [(why, {os.path.normcase(p) for p in paths}) for why, paths in (
            ("It's in a playlist", [p for p, lists in tracks.items() if lists]), ('A copy of a playlist was made from it', copied),
            ('It waits to go into a playlist', waits), ('You still have to answer a question about it', asked))]
        self._same = None

    def why(self, path):
        """-> who needs this file, also by another path that leads to it, or ''"""
        if found := next((why for why, paths in self._who if os.path.normcase(path) in paths), ''):
            return found
        if self._same is None:
            self._same = [(why, {files.identity(p) for p in paths} - {None}) for why, paths in self._who]
        return next((why for why, them in self._same if files.identity(path) in them), '')


class Old:
    """api: the Api of api.py. Its _replacing is held while something goes."""

    def __init__(self, api):
        self._api = api

    def _result(self, f, read):
        """-> the result of this file as it is now. read: not what it should be after converting it, but what it is"""
        known = self._api._checked.tracks().get(f['path'])
        if f['r'] and not read and not known and f['path'] not in self._api._list.rows:
            return f['r']
        return self._api._checked.result(f['path'])

    def _plan(self, tracks, needs, wanted=None):
        """Chooses what stays, once for each track. tracks: from Versions.families(). wanted: only the tracks with one of these, and then every file is read that nobody has read yet.
        Otherwise a track with such a file isn't in it, because that one may be the best. What is left out here still counts when it may be lossless: then only fakes and those below 320 can go.
        -> {path of an old version without capitals: what there is to know about it}"""
        plan, memory, places = {}, self._api._memory(), self._api._copies().places()
        for track, others in tracks:
            if wanted is not None and not wanted & track.keys():
                continue
            if wanted is None and any(not f['r'] and key not in self._api._files.skip for key, f in track.items()):
                continue
            them, careful = {}, any(perhaps(f['path'], f['r']) for f in others)
            for key, f in track.items():
                stamp = files.stamp(f['path'])
                r = self._result(f, wanted is not None) if stamp and (f['r'] or wanted is not None) else None
                careful = careful or perhaps(f['path'], r)
                if f['copy'] or not r or os.path.dirname(key) in places:       # one of a copy goes with the copy
                    continue
                them[key] = {**f, 'stamp': stamp, 'r': r, 'kind': kind(r)}
            best = next((k for k in (AIFF, WHOLE, MP3) if any(f['kind'] == k for f in them.values())), '')
            if not best:
                continue
            stays = max((key for key, f in them.items() if f['kind'] == best),
                        key=lambda key: (key in needs.own, *(them[key]['r'][k] for k in ('bits', 'rate', 'channels')), needs.cues.get(key, 0), key))
            least = WHOLE if careful and best == MP3 else best
            for key, f in them.items():
                if key != stays and leftover(f['r'], least) and not (key in needs.own and memory.kept(f['path'])):
                    doubt = '' if stays in f['sure'] else SAID if f['said'] else OTHER
                    plan[key] = dict(f, stay=them[stays], doubt=doubt, track=sorted(x['path'] for x in track.values()))
        return plan

    def _stays(self, f, needs):
        """Why this old version can't go, or ''. Quick, so it's asked again right before it goes"""
        old, new = f['path'], f['stay']['path']
        try:
            if os.path.samefile(new, old):
                return "It's the same file as the better one"
        except OSError:                         # one of them isn't there, or nobody can tell
            return GONE
        if why := needs.why(old):
            return why
        if files.stamp(new) != f['stay']['stamp']:
            return 'The better one changed just now'
        if os.path.normcase(new) not in needs.own:
            return 'The better one is in no playlist'
        if not f['known'] or files.stamp(old) != f['stamp']:
            return CHANGED
        if f['doubt'] and os.path.normcase(new) not in f['linked']:        # nobody compares these two again
            return SWAPPED
        if why := more(f['r'], f['stay']['r']):
            return why
        if files.used(old):
            return 'Another program uses it'
        return '' if bin.holds(old) else 'Its drive has no Recycle Bin'

    @staticmethod
    def _cues(f, needs):
        """-> how many it has, and whether that's more than the one that stays has"""
        own, others = (needs.cues.get(os.path.normcase(p), 0) for p in (f['path'], f['stay']['path']))
        return own, own > others

    def found(self):
        """-> like in Api.old_versions()"""
        tracks = self._api._files.families()
        if not tracks:
            return []
        try:
            needs = _Needs(self._api)
        except _Unsure as e:
            return str(e)
        found = []
        for f in self._plan(tracks, needs).values():
            cues, too_many = self._cues(f, needs)
            found.append(dict(stay=f['stay']['path'], track=f['track'], old=f['path'], size=files.size(f['stamp']), cues=cues, more=too_many, doubt=f['doubt'], why=self._stays(f, needs)))
        return found

    def delete(self, olds, cues, doubt):
        """-> like Api.delete_old()"""
        now, olds = self._api._list, dict.fromkeys(map(os.path.normcase, olds))
        try:
            needs = _Needs(self._api)
        except _Unsure as e:
            return dict(rows=[], text=str(e))
        plan, gone, stay = self._plan(self._api._files.families(), needs, olds.keys()), [], []
        alone = len({tuple(plan[key]['track']) for key in olds if key in plan}) == 1     # only the button of one track says what it takes
        for key in olds:
            f = plan.get(key)
            if why := self._throw(f, needs, cues and alone, doubt and alone) if f else "It isn't an old version anymore":
                stay.append(why)
            else:
                gone.append(f['path'])
        text = [('The old version is' if len(gone) == 1 else f'{len(gone)} old versions are') + ' in the Recycle Bin. To take '
                + ('it' if len(gone) == 1 else 'them') + ' out of rekordbox too, plug in your drives and choose File > Display All Missing Files there.'] if gone else []
        if stay:
            text.append(f"{len(stay)} {'stays' if len(stay) == 1 else 'stay'}: {stay[0]}.")
        self._api._checked.save()
        return dict(rows=now.went(gone), text=' '.join(text))

    def _throw(self, f, needs, cues, doubt):
        """f: from _plan(). needs: from when the button was pressed. cues, doubt: whether the button said so. -> why it stays, or '' when it's in the Recycle Bin"""
        def why(needs):
            return self._stays(f, needs) or ('It has more cues' if self._cues(f, needs)[1] and not cues else '')
        if said := why(needs) or (f['doubt'] if not doubt else '') or self._read(f):
            return said
        answers = self._api._files.handed(f['path'], f['stay']['path'], not f['doubt'])
        try:
            if said := why(_Needs(self._api)):      # once more, because reading took a moment, and another file may have gone since
                return said
        except _Unsure as e:
            return str(e)
        try:
            bin.throw(f['path'])
        except OSError:
            return "Windows couldn't put it into the Recycle Bin"
        with contextlib.suppress(OSError):          # then it asks again
            self._api._files.keep(answers)
        self._api._deleted(f['path'], f['stay']['path'])
        return ''

    def _read(self, f):
        """Reads the file that stays from start to end, and compares it with the old one. -> why the old one can't go, or ''"""
        old, new = f['path'], f['stay']['path']
        r = {**next(iter(q.scan([new]))), 'said': self._api._checked.said(new)}
        if kind(r) != f['stay']['kind']:
            return "The better one isn't good enough"
        if not r['seconds'] or abs(self._api._hears(new) - r['seconds']) > 1:
            return "The better one can't be read to the end"
        if why := more(f['r'], r):
            return why
        if f['doubt']:                              # only the owner can say that
            return ''
        return '' if abs(f['r']['seconds'] - r['seconds']) <= APART and self._api._files.same(old, new) else OTHER
