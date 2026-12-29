"""The window: pick a folder, scan it, show what is fake. The page itself is ui.html."""
import base64
import multiprocessing
import os
import struct
import subprocess
import sys
import threading
import zlib

import webview

import realquality as q

HERE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))


def png(img):
    h, w, _ = img.shape
    rows = b''.join(b'\0' + row.tobytes() for row in img)

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 3)) + chunk(b'IEND', b''))


def added(path):
    """When the file was saved here. Not the modified date: that changes when DJ software edits tags."""
    try:
        s = os.stat(path)
        return getattr(s, 'st_birthtime', s.st_ctime)
    except OSError:
        return 0


class Api:
    """Everything the page can call. Only touches files that were part of the scan."""

    def __init__(self):
        self._window = None
        self._stop = threading.Event()
        self._reset('')

    def _reset(self, folder):
        self._folder, self._results, self._paths = folder, [], set()
        self._total, self._state, self._error = 0, 'scanning' if folder else 'idle', ''

    def choose(self):
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return self.scan(picked[0]) if picked else None

    def scan(self, folder):
        self._stop.set()
        self._stop = stop = threading.Event()
        self._reset(os.path.normpath(folder))
        results, paths = self._results, self._paths

        def work():
            error = ''
            try:
                found = q.find_audio(folder)
                paths.update(found)
                if not stop.is_set():
                    self._total = len(found)
                for r in q.scan(found, stop):
                    r['folder'] = os.path.dirname(os.path.relpath(r['path'], folder))
                    r['name'] = os.path.basename(r['path'])
                    r['date'] = added(r['path'])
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
                    stopped=self._stop.is_set(), results=self._results[seen:])

    def spectrogram(self, path):
        if path not in self._paths:
            return None
        try:
            return 'data:image/png;base64,' + base64.b64encode(png(q.spectrogram(path, 1200, 220))).decode()
        except Exception:
            return None

    def play(self, path):
        if path in self._paths:
            os.startfile(path)

    def reveal(self, path):
        if path in self._paths:
            subprocess.Popen(f'explorer /select,"{path}"')

    def export(self, verdict, paths):
        picked = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=f'{verdict.lower()} tracks.csv',
                                                 file_types=('CSV file (*.csv)',))
        if not picked:
            return None
        path = picked if isinstance(picked, str) else picked[0]
        try:
            rows = {r['path']: r for r in self._results}
            q.write_csv(path, [rows[p] for p in paths if p in rows])
        except OSError as e:
            return f'Could not save: {e.strerror}'
        return f'Saved to {path}'


def create():
    api = Api()
    with open(os.path.join(HERE, 'ui.html'), encoding='utf-8') as f:
        page = f.read()
    api._window = webview.create_window('Real Quality Checker', html=page, js_api=api, width=1080, height=780,
                                        min_size=(860, 560), background_color='#17151c')
    api._window.events.closing += lambda: api._stop.set()
    return api


if __name__ == '__main__':
    multiprocessing.freeze_support()
    app = create()
    if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):    # a folder dropped on the .exe
        app.scan(sys.argv[1])
    webview.start(gui='edgechromium')
