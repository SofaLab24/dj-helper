"""Puts a new track into the playlists of an old one, right below it, or at the end of a playlist. This is the only code that changes the rekordbox
library, and only when the owner presses the button for it, or Undo, while rekordbox is closed.

Before that it makes a copy of the library. A change happens in one transaction, so completely or not at all.
Music files are only read, apart from moving the new one, which DJ Helper downloaded or converted itself.
"""
import collections
import contextlib
import ctypes
import datetime
import filecmp
import itertools
import os
import re
import secrets
import shutil
import uuid
from ctypes import wintypes

import av
import numpy as np
from sqlcipher3 import dbapi2 as sqlite

from check import realquality as q
from check.facts import tag
from files import patiently

from .rekordbox import KEY

RATE = 11025                # enough to compare, and quick
WINDOW, AROUND = 10 * RATE, RATE // 5       # what is compared, and how far around the expected place
LONGEST = 20 * 60 * RATE    # of a mix only the first 20 minutes, or it would take gigabytes of memory
COPIES = 5                  # of the library that are kept
WAIT = 2                    # seconds for another program that is just writing into the library
OPEN = 'Close rekordbox, then it goes on by itself'      # what the page says while something waits for that
COPY = re.compile(r'master \d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d( \(\d+\))?\.db')

# The row of a new track, the way rekordbox writes it for a file that it hasn't analyzed yet.
# Found by rekordbox-edit (MIT, J. Viall). Every column is in one of these, in _facts() or in _add().
TYPES = {'.mp3': 1, '.flac': 5, '.wav': 11, '.aif': 12, '.aiff': 12}
TAKEN = """Title ArtistID AlbumID GenreID TrackNo Commnt Rating ReleaseYear RemixerID LabelID OrgArtistID ComposerID ColorID
    DiscNo Subtitle ReleaseDate Lyricist ISRC MasterDBID DeviceID ContentLink HotCueAutoLoad DeliveryControl""".split()     # from the old one, or from _about()
PLAIN = dict(Commnt='', Subtitle='', ReleaseDate='', Lyricist='', ISRC='', Rating=0, DiscNo=0, RemixerID=None, LabelID=None, OrgArtistID=None,
             ComposerID=None, ColorID='0', HotCueAutoLoad='on', DeliveryControl='on')      # when there is no old one
NAMES = dict(djmdArtist=dict(SearchStr=None), djmdAlbum=dict(ImagePath=None, Compilation=0, SearchStr=None), djmdGenre={})      # what they have besides a name
USUAL = dict(FileNameS='', OrgFolderPath='', ImagePath='', ModifiedByRBM='', DeliveryComment='', Reserved1='', AnalysisDataPath='',
             VideoAssociate='0', ExtInfo='null', KeyID='0', BPM=0, Analysed=0, DJPlayCount=0, LyricStatus=0, SamplerTrackInfo=0,
             SamplerPlayOffset=0, ServiceID=0, SamplerGain=0.0)
EMPTY = """SearchStr DisableQuantize Tag CueUpdated AnalysisUpdated TrackInfoUpdated Reserved2 Reserved3 Reserved4
    rb_LocalFolderPath SrcID SrcTitle SrcArtistName SrcAlbumName SrcLength""".split()
FRESH = dict(rb_data_status=0, rb_local_data_status=0, rb_local_deleted=0, rb_local_synced=0, usn=None)      # in every table


class Stop(Exception):
    """Nothing can be replaced right now, not this track and no other one."""


class NotThere(Exception):
    """The track isn't in the library, or what the text says."""


class _Different(Exception):
    """The library isn't what this code was made for."""


# ---------------------------------------------------------------- is it the same recording?

def _sound(path):
    got, n = [], 0
    with av.open(path) as c:
        for f in q.resampled(q._frames(c, c.streams.audio[0]), 'flt', 'mono', RATE):
            got.append(f.to_ndarray()[0])
            n += len(got[-1])
            if n >= LONGEST:
                break
    return np.concatenate(got)


def _shift(a, b):
    """-> how many samples later b is where they fit best, and how well they fit there, up to 1"""
    n = 2 ** int(np.ceil(np.log2(len(a) + len(b))))
    x = np.abs(np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n))
    k = int(np.argmax(x))
    return k if k < n // 2 else k - n, float(x[k] / np.sqrt((a ** 2).sum() * (b ** 2).sum() + 1e-9))


def compare(old, new):
    """-> how many milliseconds later the new one starts, or None when it isn't the same recording for sure.
    Every part that can be compared has to fit, so an edit that only begins the same doesn't pass."""
    a, b = _sound(old), _sound(new)
    whole = _shift(a, b)[0]
    same = 0
    for at in (.1, .3, .5, .7, .9):
        i = int(at * len(a))
        part, start = a[i:i + WINDOW], i + whole - AROUND
        if len(part) < WINDOW or start < 0 or start + WINDOW + 2 * AROUND > len(b) or np.abs(part).max() < .003:
            continue                                # outside one of them, or silence. That proves nothing
        away, fit = _shift(part, b[start:start + WINDOW + 2 * AROUND])
        if fit < .7 or abs(away - AROUND) > .005 * RATE:
            return None
        same += 1
    return whole / RATE * 1000 if same >= 3 else None


# ---------------------------------------------------------------- the files

def free_name(path):
    """The same path, with a number when there is a file already."""
    stem, ext = os.path.splitext(path)
    return next(p for p in itertools.chain([path], (f'{stem} ({n}){ext}' for n in itertools.count(2))) if not os.path.exists(p))


def _copy(source, target):
    """Only gets its name when it is complete and the same."""
    part = free_name(target + '.part')
    try:
        shutil.copyfile(source, part)
        with open(part, 'r+b') as f:
            os.fsync(f.fileno())
        filecmp.clear_cache()
        if not filecmp.cmp(source, part, shallow=False):
            raise OSError(0, 'The copy is not the same')
        patiently(os.rename, part, target)
    except BaseException:
        with contextlib.suppress(OSError):
            patiently(os.remove, part)
        raise


def _rename(source, target):
    """Also to another drive. On Windows os.rename never replaces a file."""
    try:
        patiently(os.rename, source, target)
    except OSError as e:
        if e.winerror != 17:                        # 17: it's on another drive
            raise
        _copy(source, target)
        with contextlib.suppress(OSError):          # the date tells whether somebody changed it, see files.followed()
            was = os.stat(source)
            os.utime(target, ns=(was.st_atime_ns, was.st_mtime_ns))
        try:
            patiently(os.remove, source)
        except OSError:
            os.remove(target)
            raise


def _move(source, folder):
    """-> where it is now"""
    if os.path.normcase(os.path.dirname(source)) == os.path.normcase(folder):
        return source
    stem, ext = os.path.splitext(os.path.basename(source))
    target = free_name(os.path.join(folder, stem[:max(20, 240 - len(folder))] + ext))
    _rename(source, target)
    return target


# ---------------------------------------------------------------- the library

class _Process(ctypes.Structure):
    _fields_ = [('Size', wintypes.DWORD), ('Usage', wintypes.DWORD), ('Id', wintypes.DWORD), ('Heap', ctypes.c_void_p),
                ('Module', wintypes.DWORD), ('Threads', wintypes.DWORD), ('Parent', wintypes.DWORD),
                ('Priority', wintypes.LONG), ('Flags', wintypes.DWORD), ('Name', wintypes.WCHAR * 260)]


_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_kernel.Process32FirstW.argtypes = _kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Process)]
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]


def _programs():
    """The names of everything that runs."""
    snapshot, p, names = _kernel.CreateToolhelp32Snapshot(2, 0), _Process(Size=ctypes.sizeof(_Process)), set()
    more = _kernel.Process32FirstW(snapshot, p)
    while more:
        names.add(p.Name.lower())
        more = _kernel.Process32NextW(snapshot, p)
    _kernel.CloseHandle(snapshot)
    return names


def is_closed():
    programs = _programs()
    return bool(programs) and 'rekordbox.exe' not in programs       # none: Windows didn't say, so be careful


def _closed():
    if not is_closed():
        raise Stop('Close rekordbox first, then try again')


@contextlib.contextmanager
def _open(library):
    """Nobody else can change it in the meantime. After an error it is what it was before."""
    if not library or not os.path.isfile(library):
        raise NotThere
    _closed()
    if os.path.exists(library + '-wal') and os.path.getsize(library + '-wal'):      # it crashed, or something has it open
        raise Stop("rekordbox didn't close properly. Open it, close it, then try again")

    db = sqlite.connect(library, timeout=WAIT, isolation_level=None)
    try:
        db.row_factory = sqlite.Row
        db.execute(f"PRAGMA key='{KEY}'")
        db.execute('BEGIN IMMEDIATE')
        yield db
        _closed()
        db.execute('COMMIT')
    except (sqlite.Error, _Different, LookupError) as e:
        raise Stop('Another program uses your rekordbox library. Open rekordbox, close it, then try again' if 'locked' in str(e)
                   else 'Your rekordbox library looks different than expected, so nothing was changed') from e
    finally:
        db.close()                                  # without the COMMIT this takes everything back


_covered = {}       # library -> what it looked like after the last copy or our last change


def _looks(library):
    s = os.stat(library)
    return s.st_size, s.st_mtime_ns


def _keep_copy(library, folder):
    """Before the first change since the app was opened, and again when something else changed the library."""
    if _covered.get(library) == _looks(library):
        return
    try:
        os.makedirs(folder, exist_ok=True)
        new = free_name(os.path.join(folder, f'master {datetime.datetime.now():%Y-%m-%d %H.%M.%S}.db'))
        _copy(library, new)
        older = [os.path.join(folder, n) for n in os.listdir(folder) if COPY.fullmatch(n) and n != os.path.basename(new)]
    except OSError as e:
        raise Stop("DJ Helper couldn't copy your rekordbox library first, so nothing was changed. Is the disk full?") from e
    for path in sorted(older, key=os.path.getmtime, reverse=True)[COPIES - 1:]:
        with contextlib.suppress(OSError):
            os.remove(path)
    _covered[library] = _looks(library)


def _find(db, path):
    """-> the IDs of this track, compared like rekordbox.read does. SQL only knows capitals from A to Z."""
    def same(p):
        return os.path.normcase(os.path.normpath(p))
    return [i for i, p in db.execute('SELECT ID, FolderPath FROM djmdContent WHERE rb_local_deleted = 0') if p and same(p) == same(path)]


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(' ', 'milliseconds').replace('+00:00', ' +00:00')


def _count(db):
    """The number that rekordbox gives to every change."""
    return db.execute("UPDATE agentRegistry SET int_1 = int_1 + 1, updated_at = ? WHERE registry_id = 'localUpdateCount' RETURNING int_1",
                      (_now(),)).fetchall()[0][0]


def _insert(db, table, row):
    row = {**row, **FRESH, 'UUID': str(uuid.uuid4()), 'rb_local_usn': _count(db), 'created_at': _now(), 'updated_at': _now()}
    if {c['name'] for c in db.execute(f'PRAGMA table_info({table})')} != set(row):
        raise _Different(table)
    db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))


def _facts(path):
    """What rekordbox reads from a file when it imports one."""
    with av.open(path) as c:
        cc = c.streams.audio[0].codec_context
        ext, depth = os.path.splitext(path)[1].lower(), re.search(r'pcm_\D+(\d+)', cc.name)
        return dict(FolderPath=path.replace('\\', '/'), FileNameL=os.path.basename(path), FileType=TYPES[ext],
                    FileSize=os.path.getsize(path), Length=int((c.duration or 0) / 1e6), SampleRate=cc.sample_rate,
                    BitDepth=int(depth[1]) if depth else ext == '.flac' and cc.bits_per_raw_sample or 16,
                    BitRate=0 if ext == '.flac' else (cc.bit_rate or c.bit_rate) // 1000, rb_file_id=str(os.stat(path).st_ino))


def _new_id(db, table, below):
    while True:
        new = str(100 + secrets.randbelow(below - 100))
        if not db.execute(f'SELECT 1 FROM {table} WHERE ID = ?', (new,)).fetchall():
            return new


def _named(db, table, name, **more):
    """-> the ID of this artist, album or genre, which is a new one when the library doesn't have it yet. None without a name"""
    if not name:
        return None
    there = db.execute(f"SELECT ID FROM {table} WHERE rb_local_deleted = 0 AND Name = ? {''.join(f'AND {k} IS ? ' for k in more)}",
                       (name, *more.values())).fetchall()
    if there:
        return there[0][0]
    new = _new_id(db, table, 2 ** 32)
    _insert(db, table, dict(ID=new, Name=name, **more, **NAMES[table]))
    return new


def _from_old(db, old):
    """-> the columns of TAKEN: the title, artist and so on of this track"""
    was = db.execute('SELECT * FROM djmdContent WHERE ID = ?', (old,)).fetchall()[0]
    return {k: was[k] for k in TAKEN}


def _about(db, path):
    """-> the columns of TAKEN for a track without an old one, from its tags"""
    newest = db.execute('SELECT MasterDBID, DeviceID, ContentLink FROM djmdContent WHERE rb_local_deleted = 0 ORDER BY created_at DESC LIMIT 1').fetchall()[0]
    with av.open(path) as c:
        tags = dict(c.metadata), dict(c.streams.audio[0].metadata)

    def number(name, form):
        found = re.search(form, tag(name, *tags))
        return int(found[0]) if found else 0
    artist = _named(db, 'djmdArtist', tag('artist', *tags))
    by = _named(db, 'djmdArtist', tag('album_artist', *tags)) if tag('album', *tags) else None      # nothing else would use it
    return dict(PLAIN, Title=tag('title', *tags) or os.path.splitext(os.path.basename(path))[0], ArtistID=artist,
                AlbumID=_named(db, 'djmdAlbum', tag('album', *tags), AlbumArtistID=by), GenreID=_named(db, 'djmdGenre', tag('genre', *tags)),
                TrackNo=number('track', r'^\s*\d{1,4}(?!\d)'), ReleaseYear=number('date', r'\d{4}'), **dict(newest))


def _add(db, about, path):
    """A new track in the collection. about: the columns of TAKEN. -> its ID"""
    new, today = _new_id(db, 'djmdContent', 2 ** 28), datetime.date.today().isoformat()
    _insert(db, 'djmdContent', {**about, **USUAL, **dict.fromkeys(EMPTY), **_facts(path),
                                'ID': new, 'MasterSongID': new, 'StockDate': today, 'DateCreated': today})
    return new


def _places(db):
    """Every place in every playlist, by its ID."""
    return {i: tuple(more) for i, *more in db.execute('SELECT ID, PlaylistID, ContentID, rb_local_deleted FROM djmdSongPlaylist')}


def _place(db, playlist, track, number):
    """-> what _places() has to say about it"""
    _insert(db, 'djmdSongPlaylist', dict(ID=str(uuid.uuid4()), PlaylistID=playlist, ContentID=track, TrackNo=number))
    return playlist, track, 0


def _renumber(db, playlist, number, by):
    """Everything from this number on moves by one."""
    for later, in db.execute('SELECT ID FROM djmdSongPlaylist WHERE PlaylistID = ? AND TrackNo >= ? ORDER BY TrackNo', (playlist, number)).fetchall():
        db.execute('UPDATE djmdSongPlaylist SET TrackNo = TrackNo + ?, rb_local_usn = ?, updated_at = ? WHERE ID = ?', (by, _count(db), _now(), later))


def _only(db, stay, new):
    """Makes sure that nothing else is different: these places are the same as before, and these are new."""
    now = _places(db)
    if {i: now.pop(i, None) for i in stay} != stay or collections.Counter(now.values()) != collections.Counter(new):
        raise _Different('places')


def _exchange(db, old, new, playlists=None):
    """new, an ID, gets the places that the old IDs have in these playlists, or in all of them when it's None.
    -> the places for _give_back(): playlist, number, which old ID it was, and False when new was in that playlist already"""
    stay, added, places = _places(db), [], []
    already = {p for p, track, deleted in stay.values() if track == new and not deleted}
    # from the end, so that closing a gap doesn't move a place that is still to come
    for place, playlist, was, number in db.execute(
            f"SELECT ID, PlaylistID, ContentID, TrackNo FROM djmdSongPlaylist WHERE ContentID IN ({', '.join('?' * len(old))})"
            ' AND rb_local_deleted = 0 ORDER BY TrackNo DESC', old).fetchall():
        if playlists is not None and playlist not in playlists:
            continue
        db.execute('DELETE FROM djmdSongPlaylist WHERE ID = ?', (place,))
        del stay[place]
        if playlist in already:
            _renumber(db, playlist, number + 1, -1)
        else:
            added.append(_place(db, playlist, new, number))
        places.append((playlist, number, was, playlist not in already))
    _only(db, stay, added)
    return places


def _nearest(db, playlist, tracks, number):
    """-> the ID and the number of the place that these have in this playlist, in a list that is empty when there is none.
    Of several places it's the one nearest to number"""
    return db.execute(f"SELECT ID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID IN ({', '.join('?' * len(tracks))})"
                      ' AND rb_local_deleted = 0 ORDER BY abs(TrackNo - ?) LIMIT 1', (playlist, *tracks, number)).fetchall()


def _give_back(db, new, places):
    """Takes _exchange() back. new: the IDs of the new track. Where the owner took it out in the meantime, nothing comes back."""
    stay, added = _places(db), []
    for playlist, number, was, taken in reversed(places):
        here = _nearest(db, playlist, new, number)
        if not here:
            continue
        if not db.execute('SELECT 1 FROM djmdContent WHERE ID = ? AND rb_local_deleted = 0', (was,)).fetchall():
            raise NotThere('The old track is not in your rekordbox library anymore')
        if taken:
            (place, number), = here
            db.execute('DELETE FROM djmdSongPlaylist WHERE ID = ?', (place,))
            del stay[place]
        else:
            last, = db.execute('SELECT count(*) FROM djmdSongPlaylist WHERE PlaylistID = ? AND rb_local_deleted = 0', (playlist,)).fetchall()[0]
            number = min(number, last + 1)
            _renumber(db, playlist, number, 1)
        added.append(_place(db, playlist, was, number))
    _only(db, stay, added)


def _untouched(db, track):
    """Whether rekordbox did nothing with it yet, so that it can go away again."""
    if db.execute("SELECT 1 FROM djmdContent WHERE ID = ? AND (Analysed != 0 OR AnalysisDataPath != '')", (track,)).fetchall():
        return False
    for table, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        for column in db.execute(f'PRAGMA table_info("{table}")').fetchall():
            if column['name'].startswith('ContentID') and db.execute(f'SELECT 1 FROM "{table}" WHERE "{column["name"]}" = ? LIMIT 1', (track,)).fetchall():
                return False
    return True


def _forget(db, track):
    """Takes it out of the collection, and its artists, album and genre too when nothing else uses them. rekordbox leaves none behind either."""
    artist, album, genre = db.execute('SELECT ArtistID, AlbumID, GenreID FROM djmdContent WHERE ID = ?', (track,)).fetchall()[0]
    by = [a for a, in db.execute('SELECT AlbumArtistID FROM djmdAlbum WHERE ID = ?', (album,)).fetchall()]
    db.execute('DELETE FROM djmdContent WHERE ID = ?', (track,))
    db.execute('DELETE FROM djmdAlbum WHERE ID = ?1 AND NOT EXISTS (SELECT 1 FROM djmdContent WHERE AlbumID = ?1)', (album,))
    db.execute('DELETE FROM djmdGenre WHERE ID = ?1 AND NOT EXISTS (SELECT 1 FROM djmdContent WHERE GenreID = ?1)', (genre,))
    for a in (artist, *by):
        db.execute('DELETE FROM djmdArtist WHERE ID = ?1 AND NOT EXISTS (SELECT 1 FROM djmdAlbum WHERE AlbumArtistID = ?1)'
                   ' AND NOT EXISTS (SELECT 1 FROM djmdContent WHERE ?1 IN (ArtistID, RemixerID, OrgArtistID, ComposerID))', (a,))


def _leave(db, track, path, added, home, move):
    """The end of an Undo. If we added this track, it isn't used anywhere else and rekordbox did nothing with it, it leaves the collection,
    and its file goes to home. -> where the file is now, and whether it left"""
    left = added and _untouched(db, track)
    if left:
        _forget(db, track)
        if os.path.isfile(path):
            os.makedirs(home, exist_ok=True)
            path = move(path, home)
    return path, left


# ---------------------------------------------------------------- what the buttons do

def cues(library, path):
    """-> how many cues and loops the track has in rekordbox"""
    with _open(library) as db:
        tracks = _find(db, path)
        if not tracks:
            raise NotThere
        return sum(db.execute('SELECT count(*) FROM djmdCue WHERE ContentID = ? AND rb_local_deleted = 0', (i,)).fetchall()[0][0] for i in tracks)


@contextlib.contextmanager
def _changed(library, copies, path, new=False):
    """-> the library, the tracks that are at this path, and a move() that is taken back when something goes wrong.
    new: there may be none yet"""
    moved = []

    def move(source, folder):
        now = _move(source, folder)
        if now != source:
            moved.append((now, source))
        return now
    try:
        with _open(library) as db:
            tracks = _find(db, path)
            if not tracks and not new:
                raise NotThere
            _keep_copy(library, copies)
            yield db, tracks, move
    except BaseException:
        for now, before in moved:
            with contextlib.suppress(OSError):
                _rename(now, before)
        raise
    _covered[library] = _looks(library)


def put(library, old, new, copies, playlists=None):
    """The new file goes into the folder of the old one, and takes its places in these playlists, or in all of them.
    copies: a folder for copies of the library. -> where the new file is now, whether it was added to the collection, because it may
    have been there already, and its places for take_back()"""
    with _changed(library, copies, old) as (db, tracks, move):
        there, folder = _find(db, new), os.path.dirname(old)
        if not there:                               # otherwise the file stays, because rekordbox knows where it is
            new = move(new, folder) if os.path.isdir(folder) else new
        places = _exchange(db, tracks, there[0] if there else _add(db, _from_old(db, tracks[0]), new), playlists)
    return new, not there, places


def take_back(library, new, places, added, home, copies):
    """The old track gets these places back, and the new one leaves if it can. -> like _leave()"""
    with _changed(library, copies, new) as (db, tracks, move):
        _give_back(db, tracks, places)
        return _leave(db, tracks[0], new, added, home, move)


def add(library, path, playlist, folder, copies):
    """This track goes to the end of the playlist, and into the collection when it isn't there yet. playlist: None for only the collection.
    folder: where a new file goes, '' when it stays, and None for a track of the owner, which has to be in the collection already.
    copies: like in put(). -> where the file is now, whether it was added to the collection, and its place as playlist and number, or None"""
    with _changed(library, copies, path, new=folder is not None) as (db, tracks, move):
        if playlist is not None:
            if not db.execute('SELECT 1 FROM djmdPlaylist WHERE ID = ? AND rb_local_deleted = 0 AND Attribute = 0', (playlist,)).fetchall():
                raise NotThere('This playlist is not in your rekordbox library anymore')
            if tracks and _nearest(db, playlist, tracks, 0):
                raise NotThere('It is in this playlist already')
        if not tracks and folder and os.path.isdir(folder):
            path = move(path, folder)
        stay, place, added = _places(db), None, []
        track = tracks[0] if tracks else _add(db, _about(db, path), path)
        if playlist is not None:
            last, = db.execute('SELECT coalesce(max(TrackNo), 0) FROM djmdSongPlaylist WHERE PlaylistID = ? AND rb_local_deleted = 0', (playlist,)).fetchall()[0]
            place = playlist, last + 1
            added.append(_place(db, playlist, track, last + 1))
        _only(db, stay, added)
    return path, not tracks, place


def put_below(library, old, new, playlist, copies):
    """The new file goes right below the old one, into its folder and with its title and artist. In this playlist, and nothing leaves it.
    copies: like in put(). -> like add(), and no place when the new one was in the playlist already"""
    with _changed(library, copies, old) as (db, tracks, move):
        above, there, place = _nearest(db, playlist, tracks, 0), _find(db, new), None
        if not above:
            raise NotThere('The old track is not in this playlist anymore')
        if not there or not _nearest(db, playlist, there, 0):
            folder = os.path.dirname(old)
            new = move(new, folder) if not there and os.path.isdir(folder) else new
            stay, place = _places(db), (playlist, above[0][1] + 1)
            track = there[0] if there else _add(db, _from_old(db, tracks[0]), new)
            _renumber(db, *place, 1)
            _only(db, stay, [_place(db, playlist, track, place[1])])
    return new, not there, place


def take_out(library, path, place, added, home, copies):
    """Takes add() or put_below() back. place: None when it only went into the collection. Where the owner took it out in the meantime, nothing happens.
    -> like take_back()"""
    with _changed(library, copies, path) as (db, tracks, move):
        stay = _places(db)
        for here, number in _nearest(db, place[0], tracks, place[1]) if place else ():
            db.execute('DELETE FROM djmdSongPlaylist WHERE ID = ?', (here,))
            del stay[here]
            _renumber(db, place[0], number + 1, -1)
        _only(db, stay, [])
        return _leave(db, tracks[0], path, added, home, move)
