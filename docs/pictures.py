"""Draws the pictures of the guide again: .venv\\Scripts\\python docs\\pictures.py

The page is the real one, with made-up tracks in it. Edge takes the pictures without opening a window.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import wave
from concurrent.futures import ThreadPoolExecutor

import av
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), 'src')
sys.path.insert(0, SRC)
import api
import app
from check import players
from check import realquality as q

EDGE = os.path.join(os.environ['ProgramFiles(x86)'], r'Microsoft\Edge\Application\msedge.exe')
PLAYLISTS = [('Gigs', 0, True), ('Friday', 1, False), ('Warm-up', 1, False), ('Peak time', 1, False), ('Classics', 0, False), ('New', 0, False)]
# name, playlists, verdict, what the file says, what it's worth, its bit rate, where the sound stops, where a real one stops, seconds
TRACKS = [
    ('Tin Parade - Overpass.wav', '12', 'OK', 'WAV lossless', 320, 1411, 22, 22, 348),
    ('Nightbus - Harbour Lights.mp3', '15', 'FAKE', 'MP3 320', 128, 320, 16, 20, 372),
    ('Hale & Rook - Second Wind.mp3', '1', 'CHECK', 'MP3 320', 192, 320, 18.6, 20, 366),
    ('Kolm - Ninth Floor (Extended Mix).mp3', '12', 'OK', 'MP3 320', 320, 320, 20, 20, 390),
    ('Selma Drift - Undertow.flac', '13', 'OK', 'FLAC lossless', 320, 1012, 22, 22, 421),
    ('Paper Moths - Slow Elevator.wav', '14', 'FAKE', 'WAV lossless', 320, 1411, 20.1, 22, 355),
    ('Ferro - Little Engines.mp3', '1', 'OK', 'MP3 192', 192, 192, 18.6, 18.6, 299),
    ('Arden - Paper Planes.mp3', '13', 'OK', 'MP3 320', 320, 320, 20, 20, 287),
    ('Marta Velo - Glasshouse.mp3', '1', 'FAKE', 'MP3 320', 160, 320, 17, 20, 290),
    ('Heron Club - Saltwater.aiff', '1', 'OK', 'AIFF lossless', 320, 1411, 22, 22, 402),
    ('Vesna K - Lanterns.mp3', '15', 'OK', 'MP3 320', 320, 320, 20, 20, 301),
    ('Low Tide Union - Copper.mp3', '3', 'FAKE', 'MP3 320', 192, 320, 18.9, 20, 311),
    ('Oru - Static Garden.wav', '4', 'OK', 'WAV lossless', 320, 1411, 22, 22, 384)]
# what people have of a new track: name, seconds, best file, its bit rate, how many people, how many of them lossless, state, text, how far it is on its way into the playlist
VERSIONS = [('Oru - Copper Wire (Extended Mix)', 402, 'FLAC', 1012, 23, 14, 'downloading', 'Downloading 45%', 'coming'), ('Oru - Copper Wire', 214, 'WAV', 1411, 14, 9, 'found', 'AIFF lossless', ''),
            ('Oru - Copper Wire (Selma Drift Remix)', 371, 'FLAC', 988, 9, 4, '', '', ''), ('Oru - Copper Wire (Live)', 455, 'MP3 320', 320, 2, 0, '', '', ''),
            ('Oru - Copper Wire (Dub)', 388, 'AIFF', 1411, 1, 1, '', '', ''), ('Oru - Copper Wire (Kolm Remix)', 344, 'MP3 320', 320, 1, 0, '', '', '')]
COPY = 'Friday (CDJ-2000)'


def tracks(folder):
    """A minute of beats, saved as a WAV, then as a 128k MP3 and that one as a 320k one"""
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
    return path


def better(r, name, **more):
    """The row of the track that came in the place of r"""
    r = dict(r, path=rf'D:\Music\{name}', name=name, verdict=q.OK, claims=f'{name.rsplit(".")[-1].upper()} lossless', level=320, kbps=1411, size=int(r['seconds'] * 176400), **more)
    return dict(r, state=q.state(r), bars=q.bars(r))


def scenes(drawing, found):
    """found: what the app says about the fake that was made here. The rest is made up. -> name of the picture: its height, what the app answers, what to click"""
    rows = []
    for name, ids, verdict, claims, level, kbps, stops, real, seconds in TRACKS:
        r = q.result(rf'D:\Music\{name}', verdict, {'CHECK': 'It only rarely reaches 19.6 kHz'}.get(verdict, ''))
        r.update(name=name, claims=claims, level=level, kbps=kbps, cutoff=stops, expected=real, seconds=seconds, rate=44100, bits=16 if 'less' in claims else 0,
                 date=1772000000, size=seconds * kbps * 125, lists=list(ids), became='', was=None, undo=[])
        if name.startswith('Nightbus'):
            r.update({k: found[k] for k in ('claims', 'level', 'cutoff', 'expected')})
        rows.append(dict(r, state=q.state(r), bars=q.bars(r)))
    path = {r['name'].split(' ')[0]: r['path'] for r in rows}
    lists = lambda rows: [dict(id=str(i), name=n, full=f'Gigs / {n}' if d else n, depth=d, folder=f, holds=list('0123') if f else [str(i)],
                               tracks=[] if f else [r['path'] for r in rows if str(i) in r['lists']]) for i, (n, d, f) in enumerate(PLAYLISTS)]
    status = lambda rows: dict(state='done', total=len(rows), error='', folder=api.LIBRARY, stopped=False, results=rows, playlists=lists(rows))
    job = lambda name, state, text='', ask='', new='': dict(path=path[name], place='1', do='find', state=state, text=text, ask=ask, new=new)
    run = lambda state, tracks, **more: dict(dict(state=state, text='', playlist='1', name='Friday', goal={}, folder='', login=False,
                                                  done=sum(t['state'] == 'ready' for t in tracks), total=len(tracks), tracks=tracks), **more)
    goal = dict(sound='320+', player='CDJ-2000', into='copy')
    friday, does = [r for r in rows if '1' in r['lists']], dict(Nightbus='find', Hale='ask', Selma='aiff', Ferro='find', Marta='find', Paper='find')
    base = dict(which_library=dict(path='x', chosen=False), account=dict(name='second_me', share=''), spectrogram=drawing, getting_ready=dict(state='idle'),
                finding=dict(state='idle', text='', new=[]), changed=[], choices=dict(players=list(players.PLAYERS), rekordbox=True), copies=[], versions=dict(tracks=[], asks=[], files=[], cues={}, working=False), old_versions=[], activity=[], status=status(rows),
                plan=dict(goal=goal, copy=COPY, kind='CDJ-2000', tracks=[dict(path=r['path'], do=does.get(r['name'].split(' ')[0], '')) for r in friday], size=390 * 2 ** 20, seconds=100))
    upgraded = [better(r, 'Nightbus - Harbour Lights.wav', became='Replaced', upgraded=True, was=dict(name=r['name'], state='fake'), undo=[['1', '5']]) if r['path'] == path['Nightbus'] else r for r in rows]
    upgrading = run('working', [job('Marta', 'downloading', 'Downloading 45%'), job('Paper', 'looking', 'Searching'), job('Ferro', 'ask', 'May be another version. Listen before you use it', 'new', 'x')])
    typed = dict(text='oru copper wire', state='looking', asked=time.time(), wait=0, note='', worse=1, kinds=['MP3 192'], files=61, people=43, more=0, versions=[
        dict(path=name, name=name, seconds=seconds, kind=kind, kbps=kbps, people=people, whole=whole, small=people - whole, into='aiff' if state else '', state=state, text=text, new=rf'D:\Music\{name}.aiff' if state == 'found' else '',
             adds=dict(playlist='1', state=adds, text='') if adds else None)
        for name, seconds, kind, kbps, people, whole, state, text, adds in VERSIONS])
    # one is in Friday already, and one is somewhere else in the library
    more = [{**better(dict(rows[0], seconds=seconds), name), 'search': '', 'lists': lists, 'became': became, 'undo': [lists] if became else []}
            for name, seconds, lists, became in (('Oru - Copper Wire.aiff', 214, ['1'], 'Added'), ('Oru - Copper Wire (Kolm Remix).wav', 344, ['3'], ''))]
    copied = [better(r, r['name'].rsplit('.', 1)[0] + '.aiff') if r['name'].split(' ')[0] in ('Selma', 'Marta', 'Paper') else dict(r, verdict=q.OK, level=320, state='good', bars='2') if r['verdict'] == q.CHECK else r
              for r in friday]
    ready = dict(getting_ready=run('done', [job('Nightbus', 'ready', 'You kept the old one'), job('Marta', 'ready'), job('Paper', 'ready'), job('Ferro', 'ready', 'Nobody has a better one')], goal=goal, folder=COPY, kind='CDJ-2000'),
                 copies=[dict(folder=COPY, playlist='1', kind='CDJ-2000', when=1, tracks=3, size=1, state='')], copy_tracks=[{k: v for k, v in r.items() if k not in ('lists', 'undo')} for r in copied])
    did = lambda id, what, days=0, state='done', **more: {**dict(id=id, when=time.time() - days * 86400, what=what, state=state, name=id, place='1', was='', now='', path='', paths=[], text='', into=''), **more}
    others = [better(rows[0], name, search='', lists=['1'], became=became, undo=[['1']]) for name, became in (('Oru - Night Ferry.aiff', 'Added'), ('Lune - Coastline.aiff', 'Converted'))]
    twin = better(rows[7], 'Arden - Paper Planes (Extended Mix).flac', search='', seconds=289, lists=['3'])
    activity = dict(status=status(upgraded + others + [twin]), versions=dict(tracks=[], asks=[dict(pair='|', paths=[path['Arden'], twin['path']], same=False)], files=[], cues={}, working=False), getting_ready=upgrading, finding=dict(state='working', text='', new=[dict(typed, text='kolm seventh floor', files=12, people=9, versions=typed['versions'][-2:]), dict(typed, state='done', versions=typed['versions'][:1])]), copies=[dict(folder=COPY, playlist='1', kind='CDJ-2000', when=1, tracks=3, size=1, state='')],
                    activity=[did('Nightbus - Harbour Lights', 'upgrade', was='1', now='3', path=upgraded[1]['path']), did('Oru - Night Ferry', 'new', now='3', path=others[0]['path']),
                              did('Kolm - Seventh Floor', 'upgrade', state='failed', place='2', was='1', text='Nobody has a better one'),
                              did('Friday', 'gig', 1, into='copy', text='CDJ-2000'), did('Peak time', 'gig', 1, into='here', place='1', text='CDJ-2000', paths=[others[1]['path']])])
    return {name: (height, {**base, **answers}, steps) for name, height, answers, steps in (
        ('window', 640, {}, 'go(playlists[1])'),
        ('track', 620, dict(versions=dict(tracks=[[path['Nightbus'], r'D:\Music\Nightbus.aiff']], asks=[], files=[dict(better(rows[1], 'Nightbus.aiff'), lists=[], copy='')], cues={path['Nightbus'].lower(): 3}, working=False),
                            old_versions=[dict(stay=r'D:\Music\Nightbus.aiff', track=[path['Nightbus'], r'D:\Music\Nightbus.aiff'], old=path['Nightbus'], size=1, cues=3, more=True, doubt='', why="It's in a playlist")]),
         "go(playlists[1]); rows[1].box.click()"),
        ('upgrade', 560, dict(status=status(upgraded), getting_ready=upgrading), 'go(playlists[1])'),
        ('activity', 640, activity, 'go(acts)'),
        ('new-tracks', 520, dict(status=status(rows + more), finding=dict(state='working', text='', new=[typed])), "go(playlists[1]); $('toNew').click()"),
        ('gig-ready', 600, {}, "go(playlists[1]); $('toGig').click()"),
        ('copy', 560, ready, "go(lines[0]); setTimeout(() => $('toGig').click(), 200)"))}


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        html, fake = app.page(), tracks(tmp)
        found = q.analyze(fake)
        assert found['verdict'] == q.FAKE, found
        drawing = 'data:image/png;base64,' + base64.b64encode(api.png(q.spectrogram(fake, 640, 336))).decode()

        def draw(scene):
            name, (height, answers, steps) = scene
            source, target = os.path.join(tmp, name + '.html'), os.path.join(HERE, 'pictures', name + '.png')
            with open(source, 'w', encoding='utf-8') as f:
                f.write(html.replace('</html>', f"""<script>
                  const answers = {json.dumps(answers).replace('<', chr(92) + 'u003c')};
                  window.pywebview = {{ api: new Proxy({{}}, {{ get: (_, name) => async (...args) => name === 'changed' ? [] : name === 'status' ?
                    {{ ...answers.status, results: answers.status.results.slice(args[0]) }} : answers[name] }}) }};
                  dispatchEvent(new Event('pywebviewready')); setTimeout(() => {{ {steps} }}, 900);
                </script></html>"""))
            subprocess.run([EDGE, '--headless', '--disable-gpu', '--hide-scrollbars', '--blink-settings=preferredColorScheme=1',
                            f'--user-data-dir={tmp}\\{name}', f'--window-size=1184,{height}', '--virtual-time-budget=5000', f'--screenshot={target}', source],
                           check=True, capture_output=True, timeout=60)
            print(target)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(draw, scenes(drawing, found).items()))


if __name__ == '__main__':
    main()
