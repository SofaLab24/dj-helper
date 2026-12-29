"""Real Quality Checker - finds tracks whose real audio quality is lower than the file claims.

GUI:  python realquality.py [folder]
CLI:  python realquality.py --cli folder [--csv out.csv] [--all]

Audio files are only ever read, never modified.
"""
import argparse
import csv
import os
import queue
import subprocess
import sys
import threading
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

import av
import numpy as np

AUDIO = ('.mp3', '.wav', '.flac', '.aiff', '.aif', '.m4a', '.aac', '.ogg', '.opus', '.wma')
WORKERS = max(1, min(12, (os.cpu_count() or 4) // 2))   # leave room for DJ software
N = 4096                    # FFT size
BAND = 250                  # Hz per analysis band
SPOTS, SPOT_SEC = 16, 3.0   # parts of the track that get sampled
NO_WALL = 22.05

FAKE, CHECK, OK, ERROR = 'FAKE', 'CHECK', 'OK', 'ERROR'
ORDER = {FAKE: 0, CHECK: 1, ERROR: 2, OK: 3}


# ---------------------------------------------------------------- analysis

def _samples(frame):
    a = frame.to_ndarray()
    if a.dtype == np.uint8:
        a = (a.astype('f4') - 128) / 128
    elif a.dtype.kind == 'i':
        a = a.astype('f4') / np.iinfo(a.dtype).max
    if not frame.format.is_planar:
        a = a.reshape(-1, len(frame.layout.channels)).T
    return a[:2].astype('f4')


def _read(container, stream, seconds):
    got, n, want = [], 0, seconds * stream.codec_context.sample_rate
    for frame in container.decode(stream):
        got.append(_samples(frame))
        n += got[-1].shape[1]
        if n >= want:
            break
    return np.concatenate(got, 1) if got else np.zeros((1, 0), 'f4')


def _bands(x, sr):
    """Level (dB) per moment and per 250 Hz band. Mid+side, so stereo tricks can't cancel out."""
    count = x.shape[1] // N
    if not count:
        return np.zeros((0, 88), 'f4')
    w = np.hanning(N).astype('f4')
    mid, side = x.mean(0), (x[0] - x[-1]) / 2
    power = sum(np.abs(np.fft.rfft(c[:count * N].reshape(count, N) * w)) ** 2 for c in (mid, side))
    db = 10 * np.log10(power / (w.sum() / 2) ** 2 + 1e-16)
    band = (np.fft.rfftfreq(N, 1 / sr) // BAND).astype(int)
    out = np.full((count, 88), -160, 'f4')
    for b in range(min(88, band.max() + 1)):
        out[:, b] = db[:, band == b].mean(1)
    return out


def measure(bands):
    """Find the 'wall' lossy encoders leave: a sudden drop to nothing above some frequency.

    Only the 30% of moments with the most treble are judged. Even a genuine 320 drops
    quiet highs above 16 kHz, but its loud hits still reach 20 kHz; a transcode's never do.
    """
    bands = bands[bands[:, 40:56].mean(1) > -95]        # skip silence
    if len(bands) < 30:
        return None
    treble = bands[:, 52:60].mean(1)
    bands = bands[treble >= np.percentile(treble, 70)]
    below = (bands[:, :-4] + bands[:, 1:-3]) / 2
    above = (bands[:, 3:-1] + bands[:, 4:]) / 2
    drop = (below - above)[:, 40:]                      # walls from 10 kHz up
    # Take the lowest big drop, not the biggest: clipping in loud tracks sprays faint noise
    # above the real wall, which leaves a second (often bigger) drop at 20 kHz.
    row = np.arange(len(drop))
    big = drop > 26
    at = np.where(big.any(1), big.argmax(1), drop.argmax(1))
    for _ in range(3):                                  # step to the steepest point of that drop
        up = np.minimum(at + 1, drop.shape[1] - 1)
        at = np.where(drop[row, up] > drop[row, at], up, at)
    wall = np.where(drop[row, at] > 18, (at + 42) * BAND / 1000, NO_WALL)
    return dict(wall=wall, p50=float(np.percentile(wall, 50)), p75=float(np.percentile(wall, 75)),
                shelf=float(np.median(below[row, at + 40])),
                residue=float(np.median(bands[:, 82:86].mean(1))))


def looks_like(khz):
    for limit, name in ((16.4, '~128k'), (17.6, '~160k'), (19.3, '~192k'), (19.6, '~256k'), (20.6, '~320k / Opus')):
        if khz <= limit:
            return name
    return 'full range'


def judge(lossless, kbps, m, codec=''):
    """-> verdict, cutoff kHz, looks like, reason"""
    if lossless:
        cut = m['p50']
        if cut > 20.6:
            return OK, cut, looks_like(cut), ''
        if m['residue'] > -115 or m['p75'] > 20.6:
            return CHECK, cut, looks_like(cut), 'Lossy-style wall with faint sound above it: loud transcode, or an edit made from a lossy source'
        return FAKE, cut, looks_like(cut), 'Lossless file made from a lossy source'
    cut = m['p75']
    need = next((k for b, k in ((300, 19.6), (240, 19.0), (180, 17.9), (150, 16.9)) if kbps >= b), 0)
    if not need or codec == 'opus':
        return OK, cut, looks_like(cut), 'Low bitrate, but honest about it' if not need else ''
    reach = float((m['wall'] >= need).mean())
    if reach >= .13:
        return OK, max(cut, need), 'as claimed', ''
    if reach >= .08:
        return CHECK, cut, looks_like(cut), f'Only rarely reaches {need:g} kHz'
    if m['shelf'] < -90:
        return CHECK, cut, looks_like(cut), 'Very little treble in this track, hard to tell'
    return FAKE, cut, looks_like(cut), f'Never really gets above {cut:.1f} kHz'


def analyze(path):
    r = dict(path=path, verdict=ERROR, claims='', cutoff=0.0, looks='', reason='')
    try:
        av.logging.set_level(av.logging.PANIC)
        with av.open(path) as c:
            s = c.streams.audio[0]
            cc = s.codec_context
            sr, codec = cc.sample_rate, cc.name.replace('float', '')
            lossless = codec.startswith('pcm') or codec in ('flac', 'alac')
            kbps = round((cc.bit_rate or c.bit_rate or 0) / 1000)
            ext = os.path.splitext(path)[1][1:].upper()
            r['claims'] = f'{ext} lossless' if lossless else f'{ext} {kbps}'
            duration = (c.duration or 0) / 1e6
            if duration > SPOTS * SPOT_SEC * 1.5:
                parts = []
                for i in range(SPOTS):
                    c.seek(int(duration * (i + .5) / SPOTS * 1e6))
                    # the first samples after a seek are decoder warm-up
                    parts.append(_bands(_read(c, s, SPOT_SEC)[:, 2500:], sr))
                bands = np.concatenate(parts)
            else:
                bands = _bands(_read(c, s, 120), sr)
        if sr < 44100:
            r.update(verdict=CHECK, reason=f'Low sample rate ({sr} Hz)')
            return r
        m = measure(bands)
        if m is None:
            r.update(verdict=CHECK, reason='Too short or too quiet to judge')
            return r
        r['verdict'], r['cutoff'], r['looks'], r['reason'] = judge(lossless, kbps, m, codec)
    except Exception as e:
        r['reason'] = f'Could not read: {e}'
    return r


def find_audio(root):
    if os.path.isfile(root):
        return [root]
    return [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs
            if f.lower().endswith(AUDIO) and not f.startswith('._')]


def scan(paths, stop=None):
    """Yield a result per path as they finish."""
    left = set(paths)
    try:
        with ProcessPoolExecutor(min(WORKERS, len(left) or 1)) as pool:
            for f in as_completed([pool.submit(analyze, p) for p in paths]):
                r = f.result()
                left.discard(r['path'])
                yield r
                if stop and stop.is_set():
                    pool.shutdown(cancel_futures=True)
                    return
    except BrokenProcessPool:       # a corrupt file crashed the decoder: isolate the rest
        for p in list(left):
            if stop and stop.is_set():
                return
            try:
                with ProcessPoolExecutor(1) as pool:
                    yield pool.submit(analyze, p).result()
            except BrokenProcessPool:
                yield dict(path=p, verdict=ERROR, claims='', cutoff=0.0, looks='', reason='Corrupt file: crashed the decoder')


def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, ['verdict', 'path', 'claims', 'looks', 'cutoff', 'reason'])
        w.writeheader()
        w.writerows(sorted(rows, key=sort_key))


def sort_key(r):
    return ORDER[r['verdict']], r['cutoff'], r['path'].lower()


def spectrogram(path, width, height):
    """Whole track as a height x width x 3 image, 0-22 kHz."""
    size, columns, buf, have = 2048, [], [], 0
    w = np.hanning(size).astype('f4')
    with av.open(path) as c:
        s = c.streams.audio[0]
        sr = s.codec_context.sample_rate
        hop = max(size, int((c.duration or 0) / 1e6 * sr / width))
        for frame in c.decode(s):
            buf.append(_samples(frame).mean(0))
            have += len(buf[-1])
            while have >= hop:
                x = np.concatenate(buf)
                n = min(4, hop // size)
                p = np.abs(np.fft.rfft(x[:n * size].reshape(n, size) * w)) ** 2
                columns.append(10 * np.log10(p.mean(0) / (size / 4) ** 2 + 1e-16))
                buf, have = [x[hop:]], len(x) - hop
    if not columns:
        raise ValueError('no audio')
    img = np.array(columns).T
    rows = (np.linspace(22000, 0, height) / (sr / 2) * (len(img) - 1)).round().astype(int).clip(0, len(img) - 1)
    cols = np.linspace(0, img.shape[1] - 1, width).round().astype(int)
    v = ((img[rows][:, cols] + 115) / 80).clip(0, 1)
    stops = [0, .3, .55, .8, 1]
    return np.stack([np.interp(v, stops, ch) for ch in
                     ([12, 70, 190, 250, 255], [12, 20, 50, 150, 245], [20, 110, 90, 50, 200])], -1).astype('u1')


# --------------------------------------------------------------------- GUI

def gui(folder=None):
    import tkinter as tk
    from tkinter import filedialog, font, ttk
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    BG, PANEL, FG, DIM = '#17181c', '#1f2127', '#e6e6e6', '#8b8f99'
    COLOR = {FAKE: '#ff6b6b', CHECK: '#ffc857', OK: '#7bd88f', ERROR: '#b0b0b0'}
    W, H, AXIS = 1000, 230, 60
    root = tk.Tk()
    root.title('Real Quality Checker')
    root.configure(bg=BG)
    line = font.Font(family='Segoe UI', size=10).metrics('linespace')
    scale = line / 17
    root.geometry(f'{int(1180 * min(scale, 1.4))}x{int(800 * min(scale, 1.2))}')
    st = ttk.Style()
    st.theme_use('clam')
    st.configure('.', background=BG, foreground=FG, fieldbackground=PANEL, bordercolor=BG, font=('Segoe UI', 10))
    st.configure('Treeview', background=PANEL, rowheight=line + 8, borderwidth=0)
    st.configure('Treeview.Heading', background='#2a2d35', relief='flat')
    st.map('Treeview', background=[('selected', '#3a4152')], foreground=[('selected', '#ffffff')])
    st.map('Treeview.Heading', background=[('active', '#343843')])
    st.configure('TButton', background='#2f3440', padding=(12, 6), borderwidth=0)
    st.map('TButton', background=[('active', '#3d4454'), ('disabled', '#22252c')], foreground=[('disabled', DIM)])
    st.map('TCheckbutton', background=[('active', BG)])

    results, events = {}, queue.Queue()
    state = dict(stop=None, total=0, run=0, picked=None, sort=None, reverse=False)

    top = ttk.Frame(root, padding=10)
    top.pack(fill='x')
    show = {v: tk.BooleanVar(value=v != OK) for v in (FAKE, CHECK, ERROR, OK)}
    status = tk.StringVar(value='Choose a folder to scan. Files are never modified.')

    cols = dict(verdict=('Verdict', 80), file=('File', 400), claims=('Claims', 105), looks=('Looks like', 110),
                cutoff=('Cutoff', 80), reason=('Why', 300))
    mid = ttk.Frame(root, padding=(10, 0))
    mid.pack(fill='both', expand=True)
    tree = ttk.Treeview(mid, columns=list(cols), show='headings')
    bar = ttk.Scrollbar(mid, command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    tree.pack(side='left', fill='both', expand=True)
    for v, c in COLOR.items():
        tree.tag_configure(v, foreground=c)

    def key(r):
        k = state['sort']
        if k in (None, 'verdict'):
            return sort_key(r)
        return r['cutoff'] if k == 'cutoff' else os.path.basename(r['path']).lower() if k == 'file' else r[k]

    def refresh():
        chosen = tree.selection()
        tree.delete(*tree.get_children())
        for r in sorted(results.values(), key=key, reverse=state['reverse']):
            if show[r['verdict']].get():
                cut = '' if not r['cutoff'] else 'none' if r['cutoff'] >= 22 else f"{r['cutoff']:.1f} kHz"
                tree.insert('', 'end', r['path'], tags=(r['verdict'],), values=(
                    r['verdict'], os.path.basename(r['path']), r['claims'], r['looks'], cut, r['reason']))
        tree.selection_set([c for c in chosen if tree.exists(c)])

    def sort_by(k):
        state['reverse'] = state['sort'] == k and not state['reverse']
        state['sort'] = k
        refresh()

    for k, (name, width) in cols.items():
        tree.heading(k, text=name, anchor='w', command=lambda k=k: sort_by(k))
        tree.column(k, width=int(width * scale), anchor='w', stretch=k in ('file', 'reason'))

    def start(path):
        state['run'] += 1
        run, stop = state['run'], threading.Event()
        state['stop'] = stop
        results.clear()
        refresh()
        status.set('Looking for audio files...')
        stop_btn.state(['!disabled'])
        open_btn.state(['disabled'])

        def work():
            try:
                paths = find_audio(path)
                events.put(('total', run, len(paths)))
                for r in scan(paths, stop):
                    events.put(('result', run, r))
            except Exception as e:
                events.put(('failed', run, str(e)))
            events.put(('done', run, stop.is_set()))
        threading.Thread(target=work, daemon=True).start()

    def choose():
        path = filedialog.askdirectory(title='Folder to scan')
        if path:
            start(os.path.normpath(path))

    def export():
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV', '*.csv')], initialfile='quality-report.csv')
        if path:
            write_csv(path, [r for r in results.values() if show[r['verdict']].get()])
            status.set(f'Saved {path}')

    def summary():
        n = {v: sum(r['verdict'] == v for r in results.values()) for v in ORDER}
        return f"{n[FAKE]} fake   {n[CHECK]} to check   {n[OK]} ok" + (f"   {n[ERROR]} unreadable" if n[ERROR] else '')

    def poll():
        changed = False
        while not events.empty():
            kind, run, value = events.get()
            if kind == 'image':
                if run == state['picked']:
                    draw(run, value)
            elif run != state['run']:
                continue
            elif kind == 'total':
                state['total'] = value
            elif kind == 'result':
                results[value['path']] = value
                changed = True
            elif kind == 'failed':
                status.set(f'Scan failed: {value}')
            elif kind == 'done':
                stop_btn.state(['disabled'])
                open_btn.state(['!disabled'])
                state['total'] = 0
                refresh()
                status.set(('Stopped.   ' if value else 'Done.   ') + summary() if results else 'No audio files found.')
        if changed and state['total']:
            refresh()
            status.set(f"{len(results)} / {state['total']}   {summary()}")
        root.after(300, poll)

    canvas = tk.Canvas(root, height=H + 30, bg=BG, highlightthickness=0)
    canvas.pack(fill='x', padx=10, pady=10)
    hint = 'Click a track to see its spectrogram.  Double-click plays it.  Right-click shows it in Explorer.'

    def message(text):
        canvas.delete('all')
        canvas.create_text(AXIS, H // 2, text=text, fill=DIM, anchor='w', font=('Segoe UI', 10))

    def draw(path, img):
        if isinstance(img, str):
            return message(img)
        canvas.delete('all')
        h, w, _ = img.shape
        canvas.photo = tk.PhotoImage(data=b'P6 %d %d 255\n' % (w, h) + img.tobytes())
        canvas.create_image(AXIS, 5, image=canvas.photo, anchor='nw')
        for k in (5, 10, 16, 20):
            y = 5 + h * (1 - k / 22)
            canvas.create_text(AXIS - 8, y, text=f'{k} kHz', fill=DIM, anchor='e', font=('Segoe UI', 9))
            canvas.create_line(AXIS - 5, y, AXIS, y, fill=DIM)
        cut = results.get(path, {}).get('cutoff', 0)
        if 0 < cut < 21:
            y = 5 + h * (1 - cut / 22)
            canvas.create_line(AXIS, y, AXIS + w, y, fill='#5ad1ff', dash=(6, 4))
        canvas.create_text(AXIS, h + 18, text=os.path.basename(path), fill=FG, anchor='w', font=('Segoe UI', 10))

    def pick(_):
        if len(tree.selection()) != 1 or tree.selection()[0] == state['picked']:
            return
        path = state['picked'] = tree.selection()[0]
        message('Drawing...')
        width = max(300, canvas.winfo_width() - AXIS - 5)

        def work():
            try:
                img = spectrogram(path, width, H)
            except Exception as e:
                img = f'Could not draw: {e}'
            events.put(('image', path, img))
        threading.Thread(target=work, daemon=True).start()

    def play(e):
        if tree.identify_row(e.y):
            os.startfile(tree.identify_row(e.y))

    def reveal(e):
        if tree.identify_row(e.y):
            subprocess.Popen(f'explorer /select,"{tree.identify_row(e.y)}"')

    tree.bind('<<TreeviewSelect>>', pick)
    tree.bind('<Double-1>', play)
    tree.bind('<Button-3>', reveal)
    open_btn = ttk.Button(top, text='Choose folder...', command=choose)
    stop_btn = ttk.Button(top, text='Stop', command=lambda: state['stop'].set())
    stop_btn.state(['disabled'])
    open_btn.pack(side='left')
    stop_btn.pack(side='left', padx=6)
    ttk.Button(top, text='Export list...', command=export).pack(side='left')
    ttk.Label(top, textvariable=status).pack(side='left', padx=16)
    for v, name in ((OK, 'OK'), (CHECK, 'Check'), (FAKE, 'Fake')):
        ttk.Checkbutton(top, text=name, variable=show[v], command=refresh).pack(side='right', padx=6)
    ttk.Label(top, text='Show:', foreground=DIM).pack(side='right')

    message(hint)
    poll()
    if folder:
        root.after(200, lambda: start(os.path.normpath(folder)))

    def close():
        if state['stop']:
            state['stop'].set()
        root.destroy()
    root.protocol('WM_DELETE_WINDOW', close)
    return root


def main():
    ap = argparse.ArgumentParser(description='Find tracks whose real quality is lower than claimed.')
    ap.add_argument('folder', nargs='?')
    ap.add_argument('--cli', action='store_true', help='print results instead of opening the window')
    ap.add_argument('--csv', help='save every result to this CSV file (with --cli)')
    ap.add_argument('--all', action='store_true', help='also print the OK files (with --cli)')
    a = ap.parse_args()
    if not a.cli:
        return gui(a.folder).mainloop()
    if not a.folder:
        ap.error('--cli needs a folder')
    sys.stdout.reconfigure(encoding='utf-8')
    rows = sorted(scan(find_audio(a.folder)), key=sort_key)
    for r in rows:
        if a.all or r['verdict'] != OK:
            print(f"{r['verdict']:5}  {r['cutoff']:5.1f} kHz  {r['claims']:14} looks {r['looks']:13} {os.path.basename(r['path'])}")
    print('\n' + ', '.join(f"{sum(r['verdict'] == v for r in rows)} {v}" for v in ORDER))
    if a.csv:
        write_csv(a.csv, rows)


if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()
