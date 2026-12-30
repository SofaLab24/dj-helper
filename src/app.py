"""The window: check the rekordbox library or a folder and show what is fake. The page itself is ui.html."""
import base64
import contextlib
import errno
import itertools
import json
import multiprocessing
import os
import re
import struct
import subprocess
import sys
import threading
import winreg
import zlib
from concurrent.futures import ProcessPoolExecutor

import webview

import players
import realquality as q
import rekordbox

HERE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
SETTINGS = os.path.join(os.environ.get('APPDATA', HERE), 'DJ Helper', 'settings.json')
REMEMBERED = ('below', 'player')    # the choices on the page that are still there next time


def png(img):
    """One grey value per point."""
    h, w = img.shape
    rows = b''.join(b'\0' + row.tobytes() for row in img)

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 3)) + chunk(b'IEND', b''))


def load_settings():
    try:
        with open(SETTINGS, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(**changes):
    changed = {**load_settings(), **changes}
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS, 'w', encoding='utf-8') as f:
        json.dump(changed, f)


def file_name(name):
    """A name Windows accepts. The end stays when it is too long: the playlist and the quality are there."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', name)[-100:].strip(' .') + '.txt'


def new_files():
    """Where found tracks go: in the Downloads folder of Windows, which can be anywhere."""
    folder = ''
    with contextlib.suppress(OSError), winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
        folder = os.path.expandvars(winreg.QueryValueEx(key, '{374DE290-123F-4565-9164-39C4925E467B}')[0])
    return os.path.join(folder if os.path.isdir(folder) else os.path.expanduser(r'~\Downloads'), 'DJ Helper')


def refused(r, player, sure=True):
    """Whether it won't play for sure on this player, or on any of them when none is chosen. Not sure: it might not."""
    return any((p['sure'] or not sure) and (not player or list(players.PLAYERS).index(player) in p['players']) for p in r['problems'])


def not_good(r, below, player):
    """Whether it is "To fix" or "Not sure". The page sorts by the same rules, in judge()."""
    worse = r['level'] < below if below else r['verdict'] != q.OK       # level 0: nobody knows
    return worse or r['verdict'] in (q.MISSING, q.ERROR) or bool(refused(r, player, False))


def added(path):
    """When the file was saved here. Not the modified date: that changes when DJ software edits tags."""
    try:
        s = os.stat(path)
        return getattr(s, 'st_birthtime', s.st_ctime)
    except OSError:
        return 0


def free_name(path):
    """The same path, with a number when there is a file already."""
    stem, ext = os.path.splitext(path)
    return next(p for p in itertools.chain([path], (f'{stem} ({n}){ext}' for n in itertools.count(2))) if not os.path.exists(p))


def a_type(path):
    """Like "an MP3"."""
    name = os.path.splitext(path)[1][1:].upper()
    return f"{'a' if name[:1] in 'FW' else 'an'} {name}"


def apart(work, *args):
    """In another process, because a damaged file can crash the one that reads it."""
    with ProcessPoolExecutor(1) as pool:
        return pool.submit(work, *args).result()


def went_wrong(e):
    """Why a file could not be replaced, for the screen."""
    if not isinstance(e, OSError):
        return str(e)
    if e.winerror in (32, 33):
        return 'Another program uses it. Close the track there and try again'
    if e.errno == errno.ENOSPC:
        return 'The disk is full, so nothing was changed'
    if isinstance(e, FileNotFoundError):
        return f'This file is gone: {e.filename}'
    if isinstance(e, PermissionError):
        return "Windows doesn't let DJ Helper change this file. It may be read-only"
    return f'Nothing was changed: {e.strerror}'


class Api:
    """Everything the page can call. Only touches files that were part of the scan or that were found on Soulseek."""

    def __init__(self):
        self._window = self._finder = None
        self._replacing = threading.Lock()      # one file at a time
        self._replaced = {}                     # path -> where the new file was, and where the old one is now
        self._notes = {}                        # path -> why it wasn't replaced, and whether "anyway" is possible
        self._stop = threading.Event()
        self._reset('')

    def _reset(self, folder):
        self._folder, self._results, self._paths, self._playlists = folder, [], set(), []
        self._total, self._state, self._error = 0, 'scanning' if folder else 'idle', ''

    def settings(self):
        return {k: v for k, v in load_settings().items() if k in REMEMBERED}

    def remember(self, name, value):
        if name in REMEMBERED:
            save_settings(**{name: value})

    def players(self):
        return list(players.PLAYERS)

    def choose(self):
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return self.scan(picked[0]) if picked else None

    def scan(self, folder):
        def find():
            return {p: dict(folder=os.path.dirname(os.path.relpath(p, folder))) for p in q.find_audio(folder)}, []
        return self._start(os.path.normpath(folder), find)

    def which_library(self):
        """The rekordbox library to use, and whether it was chosen by hand."""
        chosen = load_settings().get('library')
        if chosen and os.path.isfile(chosen):
            return dict(path=chosen, chosen=True)
        return dict(path=rekordbox.find(), chosen=False)

    def choose_library(self):
        """-> None if cancelled, otherwise what went wrong, or '' if it can be used"""
        usual = rekordbox.find()
        picked = self._window.create_file_dialog(webview.FileDialog.OPEN, directory=os.path.dirname(usual or rekordbox.ROOT),
                                                 file_types=('rekordbox library (*.db)',))
        if not picked:
            return None
        path = os.path.normpath(picked[0])
        try:
            rekordbox.read(path)
            save_settings(library=None if usual and os.path.normcase(path) == os.path.normcase(usual) else path)
        except (RuntimeError, OSError) as e:
            return str(e)
        return ''

    def library(self):
        def find():
            tracks, playlists = rekordbox.read(self.which_library()['path'])
            return {p: dict(lists=ids) for p, ids in tracks.items()}, playlists
        return self._start('your rekordbox library', find)

    def _start(self, folder, find):
        """find() -> {path: extra facts about that track}, playlists"""
        self._stop.set()
        self._stop = stop = threading.Event()
        self._reset(folder)
        results, paths = self._results, self._paths

        def work():
            error = ''
            try:
                found, playlists = find()
                paths.update(found)
                if self._stop is stop:
                    self._total, self._playlists = len(found), playlists
                here = [p for p in found if os.path.isfile(p)]
                gone = [q.result(p, q.MISSING, f'This file is gone. It was at {p}') for p in found.keys() - here]
                for r in itertools.chain(gone, q.scan(here, stop)):
                    r.update(found[r['path']], name=os.path.basename(r['path']), date=added(r['path']))
                    results.append(r)
            except Exception as e:
                error = str(e)
            if self._stop is stop:      # not replaced by a newer scan
                self._error, self._state = error, 'done'
        threading.Thread(target=work, daemon=True).start()
        return self._folder

    def cancel(self):
        self._stop.set()

    def status(self, seen):
        state = self._state             # read before the results, so 'done' never misses any
        return dict(state=state, total=self._total, error=self._error, folder=self._folder,
                    stopped=self._stop.is_set(), results=self._results[seen:],
                    playlists=self._playlists if state == 'done' else [])

    def spectrogram(self, path):
        if path not in self._paths:
            return None
        try:
            return 'data:image/png;base64,' + base64.b64encode(png(q.spectrogram(path, 640, 336))).decode()
        except Exception:
            return None

    def _known(self, path):
        return path in self._paths or bool(path) and any(t['new'] == path for t in self._found())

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

    # soulseek is only imported in these, so that opening the app doesn't wait for it

    def account(self):
        import soulseek
        login = soulseek.load_login()
        return dict(name=login[0] if login else '', share=load_settings().get('share', ''))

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
        save_settings(share='')

    def choose_share(self):
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if picked:
            save_settings(share=os.path.normpath(picked[0]))

    def share_nothing(self):
        save_settings(share='')

    def find(self, paths, below, player):
        """Looks for better versions of these.
        -> 'login' when that is needed first, 'nothing' when there is nothing to look for, or ''"""
        import soulseek
        with self._replacing:                   # a track that is being replaced is fine in a moment
            limit, known = below or 320, {r['path']: r for r in self._results}
        wanted = [known[p] for p in paths if p in known]
        wanted = [r for r in wanted if not_good(r, below, player)]
        if not wanted:
            return 'nothing'
        if not soulseek.load_login():
            return 'login'
        self._finder = self._finder or soulseek.Finder(os.path.join(os.path.dirname(SETTINGS), 'soulseek.json'))
        for r in wanted:
            self._replaced.pop(r['path'], None)
            self._notes.pop(r['path'], None)
        flac = ('.flac',) if player and 'FLAC' in players.PLAYERS[player][1] else ()
        self._finder.start(wanted, limit, new_files(), soulseek.TYPES + flac, load_settings().get('share', ''),
                           lambda r: refused(r, player))
        return ''

    def finding(self):
        """How far it is, and each track."""
        return dict(self._finder.status(), folder=new_files(), tracks=self._found())

    def _found(self):
        """The tracks of the search, and what became of them here. offer: the button, which is replace, anyway, undo or none.
        note: why it can't be replaced, or what the owner should know first. The list only shows it up to the first comma,
        colon or full stop"""
        tracks = self._finder.status()['tracks'] if self._finder else []
        for t in tracks:
            note, anyway = self._notes.get(t['path'], ('', False))
            t['offer'] = ''
            if t['path'] in self._replaced:
                t.update(state='replaced', new=t['path'], offer='undo')
            elif t['state'] == 'found':
                never = self._never(t)
                note, t['offer'] = never or note, '' if never else 'anyway' if anyway else 'replace'
            t['note'] = note
        return tracks

    def _never(self, t):
        """Why the new file can't take the place of the old one at all, or ''"""
        import soulseek
        if not os.path.isfile(t['path']):
            return 'Your own file is gone, so there is nothing to replace'
        if not os.path.isfile(t['new']):
            return 'The new file is gone'
        if not soulseek.same_type(t['new'], t['path']):
            return f"It's {a_type(t['new'])}, but yours is {a_type(t['path'])}, so it can't take its place"
        return ''

    def _doubt(self, path, new):
        """Why the owner should decide about this one, or ''"""
        import replace
        try:
            shift = apart(replace.compare, path, new)
        except Exception:                       # one of them can't be read
            shift = None
        if shift is None:
            return 'May be another version. Listen before you replace it'
        if abs(shift) > 10:                     # milliseconds
            return (f"Starts {abs(shift) / 1000:.2f} s {'later' if shift > 0 else 'earlier'}, "
                    'so your cues and beat grid would be off')
        return ''

    def replace(self, path, anyway):
        """Only what was found on Soulseek. -> what the page has to know about the new file,
        or None when nothing was replaced. Then finding() says why."""
        with self._replacing:
            t = next((t for t in self._found() if t['path'] == path and t['offer'] in ('replace', 'anyway')), None)
            if not t:
                return None
            doubt = '' if anyway else self._doubt(path, t['new'])
            if doubt:
                self._notes[path] = doubt, True
                return None
            old = free_name(os.path.join(new_files(), 'Old files', os.path.basename(path)))
            if not self._put(t['new'], path, old, anyway):
                return None
            self._replaced[path] = t['new'], old
            return self._again(path)

    def undo(self, path):
        """-> the same as replace()"""
        with self._replacing:
            if path not in self._replaced:
                return None
            new, old = self._replaced[path]
            if not self._put(old, path, free_name(new), False):
                return None
            self._notes[path] = 'Your old file is back', True       # so the button at the bottom leaves it alone
            del self._replaced[path]
            return self._again(path)

    def _put(self, source, path, copy_to, anyway):
        import replace
        try:
            replace.put(source, path, copy_to)
        except (OSError, replace.HalfWritten) as e:
            self._notes[path] = went_wrong(e), anyway
            return False
        self._notes.pop(path, None)
        return True

    def _again(self, path):
        """Checks this one file again. What isn't about the sound stays, like its playlists."""
        fresh = list(q.scan([path]))[0]
        for r in self._results:
            if r['path'] == path:
                r.update(fresh)
        return fresh

    def stop_finding(self):
        if self._finder:
            self._finder.stop()


def paper():
    """The background of the page, which is there before the page is. Follows Windows, like the page."""
    with contextlib.suppress(OSError), winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
        if not winreg.QueryValueEx(key, 'AppsUseLightTheme')[0]:
            return '#121212'
    return '#f6f6f6'


def create():
    api = Api()
    with open(os.path.join(HERE, 'ui.html'), encoding='utf-8') as f:
        page = f.read()
    api._window = webview.create_window('DJ Helper', html=page, js_api=api, width=1240, height=820,
                                        min_size=(860, 560), background_color=paper())
    api._window.events.closing += lambda: api._stop.set()
    return api


if __name__ == '__main__':
    multiprocessing.freeze_support()
    app = create()
    if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):    # a folder dropped on the .exe
        app.scan(sys.argv[1])
    webview.start(gui='edgechromium')
    with app._replacing:    # a file that is being replaced gets finished first
        pass
    app.stop_finding()      # the window is gone by now, this only takes back what isn't finished
