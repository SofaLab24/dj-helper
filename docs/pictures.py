"""Draws the pictures of the guide again: .venv\\Scripts\\python docs\\pictures.py

The page is the real one, with made-up tracks in it. Edge takes the pictures without opening a window.
"""
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor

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
CUT = 'Tin Parade - Overpass.wav'             # this one stops in the middle

# what the search says about the first ones: state, text, note, button
SEARCHED = [('found', 'MP3 320', '', 'replace'), ('found', 'WAV lossless', '', 'replace'), ('downloading', 'Downloading 45%', '', ''),
            ('looking', 'Searching', '', ''), ('only fakes', '5 not good enough', '', '')]
# what people have of a new track: name, seconds, best file, how many people, state, text
VERSIONS = [('Oru - Copper Wire (Extended Mix)', 402, 'WAV', 23, 'downloading', 'Downloading 45%'), ('Oru - Copper Wire', 214, 'WAV', 14, '', ''),
            ('Oru - Copper Wire (Selma Drift Remix)', 371, 'MP3 320', 9, 'found', 'MP3 320'), ('Oru - Copper Wire (Live)', 455, 'MP3 320', 2, '', ''),
            ('Oru - Copper Wire (Dub)', 388, 'AIFF', 1, '', '')]


def tracks(folder):
    """A minute of beats, saved as a WAV, then as a 128k MP3 and that one as a 320k one. -> the first and the last"""
    sr, rnd = 44100, np.random.default_rng(3)
    t = np.arange(sr * 60) / sr
    beat, half = t % .5, (t + .25) % .5
    drums = np.sin(2 * np.pi * (45 * beat + 9 * (1 - np.exp(-beat * 28)))) * np.exp(-beat * 9)
    hats = rnd.standard_normal((2, len(t))) * np.exp(-half * 22) * .5
    pad = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (110, 165, 220.5)) * .05 * (1 + np.sin(t / 4))
    quiet = (t > 26) & (t < 34)
    sound = ((drums * ~quiet + hats * np.where(quiet, .1, 1) + pad) * .4).astype('f4')
    real = os.path.join(folder, 'real.wav')
    with wave.open(real, 'wb') as w:
        w.setparams((2, 2, sr, 0, 'NONE', ''))
        w.writeframes((sound.T.clip(-1, 1) * 32767).astype('<i2').tobytes())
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
    return real, path


def page(drawing, found):
    """found: what the app says about the first track. The rest is made up."""
    lists = [dict(id=str(i), name=n, full=n if not d else f'Friday / {n}', depth=d, folder=f,
                  holds=['0', '1', '2', '3'] if f else [str(i)]) for i, (n, d, f) in enumerate(PLAYLISTS)]
    rows = []
    for name, ids, day, verdict, claims, looks, stops, real, facts in TRACKS:
        r = q.result(rf'D:\Music\{name}', verdict, {'CHECK': 'It only rarely reaches 19.6 kHz'}.get(verdict, ''))
        r.update(name=name, claims=claims, looks=looks, cutoff=stops, expected=real, level=int(re.search(r'\d{3}|$', looks)[0] or 320),
                 date=1772000000 + day * 86400, size=(9 + day // 3 if claims.startswith('MP3') else 38 + day) * 2 ** 20, lists=[str(i) for i in ids], problems=players.problems(*facts))
        rows.append(r)
    next(r for r in rows if r['name'] == CUT).update(stops=201, seconds=288)
    rows[0].update({k: found[k] for k in ('claims', 'looks', 'level', 'cutoff', 'expected', 'reason')})
    looking = [dict(path=r['path'], state=state, text=text, note=note, offer=offer, new=offer and r['path'])
               for r, (state, text, note, offer) in zip(rows, SEARCHED)]
    finding = dict(state='working', better=True, new=[], text='', total=len(looking), done=3, found=2,
                   folder=r'C:\Users\You\Downloads\DJ Helper', tracks=looking)
    typed = dict(text='oru copper wire', state='done', wait=0, note='', worse=1, kinds=['MP3 192'], versions=[
        dict(path=name, name=name, seconds=seconds, kind=kind, people=people, state=state, text=text, new='x' if state == 'found' else '')
        for name, seconds, kind, people, state, text in VERSIONS])
    ready = dict(folder='Peak time (MP3 320)', when=1774500000, tracks=4, size=52 * 2 ** 20, state='')
    copying = dict(state='done', folder=ready['folder'], file=r'C:\Users\You\Downloads\DJ Helper\Peak time (MP3 320)\Peak time (MP3 320).m3u8',
                   total=4, done=4, text='', lost=dict(cut=[CUT]))
    answers = dict(typed=typed, copies=[], ready=ready, copying=copying, account=dict(name='second_me', share=''), find='', finding=finding, settings=dict(below=320, player='CDJ-2000NXS'),
                   players=list(players.PLAYERS), which_library=dict(path='x', chosen=False),
                   remember=None, spectrogram=drawing,
                   status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False,
                               results=rows, playlists=lists))
    with open(os.path.join(SRC, 'ui.html'), encoding='utf-8') as f:
        html = f.read()
    return html.replace('</html>', f"""<script>
      const answers = {json.dumps(answers).replace('<', chr(92) + 'u003c')};
      window.pywebview = {{ api: new Proxy({{}}, {{ get: (_, k) => async () => answers[k] }}) }};
      const list = name => [...document.querySelectorAll('.list')].find(b => b.textContent.startsWith(name)).click();
      const track = name => rows.find(r => r.name.startsWith(name)).box.click();
      dispatchEvent(new Event('pywebviewready'));
      setTimeout(() => {{ STEPS }}, 500);
    </script></html>""")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        real, fake = tracks(tmp)
        found = q.analyze(fake)
        assert found['verdict'] == q.FAKE, found
        real, fake = ('data:image/png;base64,' + base64.b64encode(app.png(q.spectrogram(p, 640, 336))).decode() for p in (real, fake))
        html = page(fake, found)
        only_right = ("document.head.append(el('style', '', '#window { display: block } #window > :not(#info), #close { display: none } "
                      "#info { display: block; width: auto; border: 0 }'))")

        def draw(name, width, height, steps):
            source, target = os.path.join(tmp, name + '.html'), os.path.join(HERE, 'pictures', name + '.png')
            with open(source, 'w', encoding='utf-8') as f:
                f.write(html.replace('STEPS', steps))
            subprocess.run([EDGE, '--headless', '--disable-gpu', '--hide-scrollbars', '--blink-settings=preferredColorScheme=1',
                            f'--user-data-dir={tmp}\\{name}', f'--window-size={width},{height}', '--virtual-time-budget=4000', f'--screenshot={target}', source],
                           check=True, capture_output=True, timeout=60)
            print(target)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda job: draw(*job), (
                ('window', 1240, 640, "list('Friday'); track('Nightbus - Harbour')"),
                ('track', 520, 390, f"track('Nightbus - Harbour'); {only_right}"),
                ('wont-play', 1240, 560, f"answers.spectrogram = '{real}'; track('Selma')"),
                ('better-versions', 1240, 640, "search().then(() => { track('Nightbus - Harbour'); pick(rows[3]); pick(rows[5], true) })"),
                ('new-tracks', 1240, 560, "answers.finding.new = [answers.typed]; answers.finding.better = false; answers.finding.tracks = []; "
                                          "follow().then(() => { go(fresh); look(rows[2]); pick(rows[1]) })"),
                ('copies', 1240, 480, "answers.finding = { state: 'idle' }; answers.copies = [answers.ready]; follow().then(() => keepUp(at))"))))


if __name__ == '__main__':
    main()
