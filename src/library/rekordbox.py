"""Reads the tracks and playlists from the rekordbox 6 or 7 library on this PC.

It reads a temporary copy, so nothing here can change the library.
"""
import contextlib
import json
import os
import re
import shutil
import tempfile
import time
import winreg

from sqlcipher3 import dbapi2 as sqlite

from files import stamp

# The same for every rekordbox, not a secret of this PC. Found by pyrekordbox (MIT, Dylan Jones).
KEY = '402fd482c38817c35ffa8ffb8c7d93143b749e7d315df7a81732a1ff43608497'
ROOT = os.path.join(os.environ.get('APPDATA', ''), 'Pioneer')
FOLDER = 1
LOCAL = re.compile(r'[a-z]:[/\\]|//|\\\\', re.I)        # streaming tracks have something else here
SAMPLES = re.compile(r'[/\\](PioneerDJ|rekordbox)[/\\]Sampler[/\\]', re.I)


def find(root=ROOT):
    """Where the library is, or None if there is none."""
    path = os.path.join(root, 'rekordbox', 'master.db')
    try:
        with open(os.path.join(root, 'rekordboxAgent', 'storage', 'options.json'), encoding='utf-8') as f:
            path = dict(json.load(f)['options']).get('db-path') or path     # it can be moved in the settings
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return path if os.path.isfile(path) else None


def _installed():
    """-> {rekordbox.exe: its version}, for every rekordbox that Windows knows"""
    found, place = {}, r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, place) as programs:
            names = [winreg.EnumKey(programs, i) for i in range(winreg.QueryInfoKey(programs)[0])]
    except OSError:
        return found
    for name in names:
        if 'rekordbox' in name.lower():
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf'{place}\{name}') as p:
                    found[winreg.QueryValueEx(p, 'DisplayIcon')[0]] = winreg.QueryValueEx(p, 'DisplayVersion')[0]
            except OSError:
                pass
    return found


def program():
    """The newest rekordbox on this PC, or '' when there is none."""
    found = {exe: [int(n) for n in re.findall(r'\d+', version)] for exe, version in _installed().items()
             if os.path.basename(exe).lower() == 'rekordbox.exe' and os.path.isfile(exe)}
    return max(found, key=found.get, default='')


def _copy(path, target):
    """rekordbox may be writing into its library: it moves the latest changes from master.db-wal into master.db.
    When one of them has changed in the meantime, the two copies don't belong together, and it copies them again."""
    both = path, path + '-wal'
    for wait in (.2, .2, .2, .2, 0):
        before = [stamp(p) for p in both]
        shutil.copyfile(path, target)
        with contextlib.suppress(FileNotFoundError):    # it's only there while rekordbox is open
            os.remove(target + '-wal')                  # from the try before
        with contextlib.suppress(FileNotFoundError):
            shutil.copyfile(path + '-wal', target + '-wal')
        if not wait or [stamp(p) for p in both] == before:
            break
        time.sleep(wait)


def _query(path, *questions):
    try:
        with tempfile.TemporaryDirectory() as tmp:
            copy = os.path.join(tmp, 'master.db')
            _copy(path, copy)
            db = sqlite.connect(copy)
            try:
                db.execute(f"PRAGMA key='{KEY}'")
                return [db.execute(sql).fetchall() for sql in questions]
            finally:
                db.close()
    except (sqlite.Error, OSError) as e:
        raise RuntimeError("DJ Helper can't read this rekordbox library. It has to be the master.db of rekordbox 6 or 7. "
                           "If it is, rekordbox may have changed in an update. Choosing a folder still works.") from e


def cues(path):
    """-> {track path like in read(): how many cues and loops it has}, without those that have none"""
    found = {}
    for track, n in _query(path, 'SELECT FolderPath, count(*) FROM djmdCue JOIN djmdContent ON djmdContent.ID = ContentID'
                                 ' WHERE djmdCue.rb_local_deleted = 0 AND djmdContent.rb_local_deleted = 0 GROUP BY FolderPath')[0]:
        if track:
            found[os.path.normpath(track)] = found.get(os.path.normpath(track), 0) + n
    return found


def read(path):
    """-> {track path: [playlist ids]}, and the playlists and folders in the order rekordbox shows them.
    tracks: the paths in a playlist, in its order. One that is in it twice is there twice"""
    lists, content, entries = _query(
        path, f'SELECT ID, Name, ParentID, Attribute FROM djmdPlaylist WHERE rb_local_deleted = 0 AND Attribute IN (0, {FOLDER}) ORDER BY Seq',
        'SELECT ID, FolderPath FROM djmdContent WHERE rb_local_deleted = 0',
        'SELECT ContentID, PlaylistID FROM djmdSongPlaylist WHERE rb_local_deleted = 0 ORDER BY TrackNo')

    def walk(parent, depth, above):
        found = []
        for i, name, p, kind in lists:
            if p == parent:
                inside = walk(i, depth + 1, f'{above}{name} / ') if kind == FOLDER else []
                found.append(dict(id=i, name=name, full=above + name, depth=depth, folder=kind == FOLDER, tracks=[],
                                  holds=[i] + [x['id'] for x in inside]))
                found += inside
        return found
    playlists = walk('root', 0, '')

    order = {p['id']: n for n, p in enumerate(playlists)}
    member = {}
    for track, playlist in entries:
        if playlist in order:
            member.setdefault(track, set()).add(playlist)
    tracks, files = {}, {}
    for i, p in content:
        if p and LOCAL.match(p) and (i in member or not SAMPLES.search(p)):
            files[i] = os.path.normpath(p)
            tracks.setdefault(files[i], set()).update(member.get(i, ()))
    for track, playlist in entries:
        if playlist in order and track in files:
            playlists[order[playlist]]['tracks'].append(files[track])
    return {p: sorted(ids, key=order.get) for p, ids in tracks.items()}, playlists
