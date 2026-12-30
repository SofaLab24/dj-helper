"""Draws the pictures of the guide again: .venv\\Scripts\\python docs\\pictures.py

The page is the real one, with made-up tracks in it. Edge takes the pictures without opening a window.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile

import av
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), 'src')
sys.path.insert(0, SRC)
import app
import players
import realquality as q

EDGE = os.path.join(os.environ['ProgramFiles(x86)'], r'Microsoft\Edge\Application\msedge.exe')
PLAYLISTS = [('Friday', 0, True), ('Warm-up', 1, False), ('Peak time', 1, False), ('Closing', 1, False),
             ('Classics', 0, False), ('New', 0, False)]
# name, playlists, day it was added, verdict, claims, looks, sound stops at, a real one reaches, format for the players
MP3, WAV, FLAC = ('MP3', 'mp3', 44100), ('WAV', 'wav', 44100, 16), ('FLAC', 'flac', 44100, 16)
TRACKS = [
    ('Nightbus - Harbour Lights.mp3', (1, 5), 3, 'FAKE', 'MP3 320', '~128k', 16.0, 20, MP3),
    ('Kolm - Ninth Floor (Extended Mix).wav', (2,), 9, 'FAKE', 'WAV lossless', '~128k', 16.0, 22, WAV),
    ('Low Tide Union - Copper.mp3', (2, 3), 12, 'FAKE', 'MP3 320', '~192k', 18.9, 20, MP3),
    ('Paper Moths - Slow Elevator.flac', (4,), 17, 'FAKE', 'FLAC lossless', '~320k / Opus', 20.1, 22, FLAC),
    ('Marta Velo - Glasshouse.mp3', (1,), 5, 'CHECK', 'MP3 320', '~192k', 18.6, 20, MP3),
    ('Oru - Static Garden.wav', (3,), 21, 'CHECK', 'WAV lossless', '~320k / Opus', 20.0, 22, ('WAV', 'wav', 44100, 24, True)),
    ('Tin Parade - Overpass.wav', (2, 4), 14, 'OK', 'WAV lossless', 'full range', 22.05, 22, ('WAV', 'wav', 44100, 32)),
    ('Selma Drift - Undertow.flac', (1, 2), 25, 'OK', 'FLAC lossless', 'full range', 22.05, 22, ('FLAC', 'flac', 96000, 24)),
    ('Nightbus - Last Stop.aiff', (3,), 2, 'OK', 'AIFF lossless', 'full range', 22.05, 22, ('AIFF', 'aiff', 44100, 16)),
    ('Hale & Rook - Second Wind.mp3', (2,), 8, 'OK', 'MP3 320', 'as claimed', 20.0, 20, MP3),
    ('Kolm - Signal Hill.mp3', (1, 3), 27, 'OK', 'MP3 320', 'as claimed', 20.0, 20, MP3)]


SEARCHED = [('replaced', 'MP3 320', 'undo'), ('found', 'WAV lossless', 'replace'),
            ('found', 'MP3 320. Starts 0.35 s later than yours, so cues and the beat grid would be off', 'anyway'),
            ('only fakes', '3 not good enough', ''), ('downloading', 'Downloading 45%', ''),
            ('not found', 'Nobody has a file that fits', ''), ('looking', 'Waiting for the next search', ''), ('waiting', '', '')]


def fake_track(folder):
    """A minute of beats, saved as a 128k MP3 and then as a 320k one."""
    sr, rnd = 44100, np.random.default_rng(3)
    t = np.arange(sr * 60) / sr
    beat, half = t % .5, (t + .25) % .5
    drums = np.sin(2 * np.pi * (45 * beat + 9 * (1 - np.exp(-beat * 28)))) * np.exp(-beat * 9)
    hats = rnd.standard_normal((2, len(t))) * np.exp(-half * 22) * .5
    pad = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (110, 165, 220.5)) * .05 * (1 + np.sin(t / 4))
    quiet = (t > 26) & (t < 34)
    sound = ((drums * ~quiet + hats * np.where(quiet, .1, 1) + pad) * .4).astype('f4')
    for kbps in (128, 320):
        path = os.path.join(folder, f'{kbps}.mp3')
        with av.open(path, 'w') as c:
            s = c.add_stream('mp3', rate=sr, layout='stereo', bit_rate=kbps * 1000)
            for i in range(0, sound.shape[1] - 1151, 1152):
                frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(sound[:, i:i + 1152]), 'fltp', 'stereo')
                frame.sample_rate = sr
                c.mux(s.encode(frame))
            c.mux(s.encode(None))
        with av.open(path) as c:
            sound = np.concatenate([f.to_ndarray() for f in c.decode(audio=0)], 1)
    return path


def page(drawing, found):
    """found: what the app says about the first track. The rest is made up."""
    lists = [dict(id=str(i), name=n, full=n if not d else f'Friday / {n}', depth=d, folder=f,
                  holds=['0', '1', '2', '3'] if f else [str(i)]) for i, (n, d, f) in enumerate(PLAYLISTS)]
    rows = []
    for name, ids, day, verdict, claims, looks, stops, real, facts in TRACKS:
        r = q.result(rf'D:\Music\{name}', verdict, {'CHECK': 'It only rarely reaches 19.6 kHz'}.get(verdict, ''))
        r.update(name=name, claims=claims, looks=looks, cutoff=stops, expected=real, level=320, date=1772000000 + day * 86400,
                 lists=[str(i) for i in ids], playlists=', '.join(lists[i]['full'] for i in ids), problems=players.problems(*facts))
        rows.append(r)
    rows[0].update({k: found[k] for k in ('claims', 'looks', 'cutoff', 'expected', 'reason')})
    looking = [dict(path=r['path'], search=r['name'].rsplit('.', 1)[0], state=state, text=text, offer=offer, new=offer and r['path'])
               for r, (state, text, offer) in zip(rows, SEARCHED)]
    finding = dict(state='working', text='', until=0, total=len(looking), searched=6, done=5, found=3, downloading=1,
                   folder=r'C:\Users\You\Downloads\DJ Helper', tracks=looking)
    answers = dict(account=dict(name='', share=''), find='', finding=finding, replace=None, undo=None, settings=dict(below=0, player=''), players=list(players.PLAYERS), which_library=dict(path='x', chosen=False),
                   remember=None, spectrogram=drawing,
                   status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False,
                               results=rows, playlists=lists))
    with open(os.path.join(SRC, 'ui.html'), encoding='utf-8') as f:
        html = f.read()
    return html.replace('</html>', f'''<script>
      const answers = {json.dumps(answers).replace('<', chr(92) + 'u003c')};
      window.pywebview = {{ api: Object.fromEntries(Object.keys(answers).map(k => [k, async () => answers[k]])) }};
      const open = name => all.find(r => r.name.startsWith(name)).box.firstChild.click();
      const go = name => [...document.querySelectorAll('.tab')].find(b => b.textContent.startsWith(name)).click();
      dispatchEvent(new Event('pywebviewready'));
      setTimeout(() => {{ STEPS }}, 500);
    </script></html>''')


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        fake = fake_track(tmp)
        found = q.analyze(fake)
        assert found['verdict'] == q.FAKE, found
        drawing = 'data:image/png;base64,' + base64.b64encode(app.png(q.spectrogram(fake, 1200, 220))).decode()
        html = page(drawing, found)
        for name, height, steps in (('playlists', 500, ''), ('track', 760, "open('Nightbus - Harbour')"),
                                    ('wont-play', 500, '''go("Won't"); $('player').value = 'CDJ-2000NXS'; $('player').onchange()'''),
                                    ('better-versions', 680, "$('account').textContent = 'second_me'; $('account').hidden = false; look(); $('see').onclick()")):
            source, target = os.path.join(tmp, name + '.html'), os.path.join(HERE, 'pictures', name + '.png')
            with open(source, 'w', encoding='utf-8') as f:
                f.write(html.replace('STEPS', steps))
            subprocess.run([EDGE, '--headless', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={tmp}\\edge',
                            f'--window-size=1240,{height}', '--virtual-time-budget=4000', f'--screenshot={target}', source],
                           check=True, capture_output=True, timeout=60)
            print(target)


if __name__ == '__main__':
    main()
