"""The page itself, in Edge without a window, for the tests of its parts. They look at what it shows, what it asks api.py for, and the keys."""
import json
import os
import re
import subprocess
import tempfile
import unittest
from html import unescape

import api
import app
from check import realquality as q

EDGE = os.path.join(os.environ['ProgramFiles(x86)'], r'Microsoft\Edge\Application\msedge.exe')
FAKE, CHECK, OK, MISSING = q.FAKE, q.CHECK, q.OK, q.MISSING
IDLE = dict(state='idle')
SIZES = (1184, 560), (1240, 820)          # the page in the smallest window, and in the usual one
USUAL = 1224, 605                         # when a test doesn't care
OPEN = 'Close rekordbox, then it goes on by itself'


def track(name, verdict=OK, claims='MP3 320', level=320, lists=(), size=0, kbps=320, **more):
    r = q.result(rf'D:\Music\{name}', verdict, 'Nobody knows')
    r.update(name=name, claims=claims, level=level, kbps=kbps, cutoff=16.8, expected=20, seconds=200, lists=list(lists), date=5, size=size, became='', was=None, undo=[])
    r.update(more)
    r.setdefault('upgraded', r['became'] == 'Replaced')
    return dict(r, state=q.state(r), bars=q.bars(r))


def playlists(rows, *all):
    """all: id, name, depth and which ones are in it, for a folder"""
    return [dict(id=i, name=n, full=n if not d else f'Gigs / {n}', depth=d, folder=bool(h), holds=[i, *h],
                 tracks=[] if h else [r['path'] for r in rows if i in r['lists']]) for i, n, d, h in all]


def checked(rows, lists=(), folder=api.LIBRARY, **more):
    return dict(dict(state='done', total=len(rows), error='', folder=folder, stopped=False, results=rows, playlists=list(lists)), **more)


def chips(*some, of=('Fake', 'Not sure', 'Below 320', 'Broken', '320', 'Lossless')):
    """All chips above the list, with 0 for those that aren't in some, like in chips('All 3', 'Fake 1')"""
    numbers = dict(s.rsplit(' ', 1) for s in some)
    assert set(numbers) <= {'All', *of}, numbers
    return [f'{name} {numbers.get(name, 0)}' for name in ('All', *of)]


def did(*some):
    """The same in Activity"""
    return chips(*some, of=('Needs you', 'Now', 'Done', 'Gigs', "Didn't work"))


def data(x):
    return json.dumps(x).replace('<', r'\u003c')


def page(steps, **answers):
    """-> the page with these answers from the app. It does the steps, and tells the page around it what they put into said"""
    answers = {**dict(which_library=dict(path='x', chosen=False), account=dict(name='me', share=''), getting_ready=IDLE, finding=dict(state='idle', text='', new=[]),
                      changed=[], upgrade='', answer=dict(rows=[], gig=False, login=False), undo=[], look='', add='', log_in='', spectrogram=None, choices=dict(players=['CDJ-3000', 'CDJ-2000'], rekordbox=True), copies=[], versions=dict(tracks=[], asks=[], files=[], cues={}, working=False), copy_tracks=[],
                      tried={}, library_changed=False, get_ready='', delete_copy={}, old_versions=[], activity=[], delete_old=dict(rows=[], text='')), **answers}
    script = f'''<script>
      const OPEN = {data(OPEN)}, answers = {data(answers)}, calls = [], said = {{}}; let looks = 0, asked = 0, returns = 0;
      window.pywebview = {{ api: new Proxy({{}}, {{ get: (_, name) => async (...args) => {{
        if (name === 'old_versions') looks++; if (name === 'activity') asked++; if (name === 'library_changed') returns++;
        if (!['old_versions', 'versions', 'library_changed', 'activity', 'status', 'changed', 'getting_ready', 'finding', 'account', 'which_library', 'spectrogram', 'choices', 'copies', 'copy_tracks', 'tried'].includes(name)) calls.push([name, ...args]);
        if (name === 'status') return structuredClone({{ ...answers.status, results: answers.status.results.slice(args[0]) }});
        return structuredClone(name === 'changed' ? answers.changed.slice(args[0]) : answers[name]); }} }}) }};
      const wait = (ms = 30) => new Promise(done => setTimeout(done, ms));
      const key = (key, more) => document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {{ key, bubbles: true, cancelable: true, ...more }}));
      const shown = e => !!e && !e.closest('[hidden]') && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
      const text = id => shown($(id)) ? $(id).textContent : '';
      const names = () => rows.map(r => r.name[0]).join('');
      const row = name => all.find(r => r.name.startsWith(name));
      const last = name => row(name).box.lastChild.textContent;
      const press = (words, where = document) => [...where.querySelectorAll('button')].find(b => shown(b) && b.textContent.replace(/^[?!]/, '') === words).click();
      const kinds = () => [...$('kinds').children].map(c => c.textContent.replace(/^[?!]/, ''));
      const type = (id, words) => {{ $(id).value = words; $(id).dispatchEvent(new Event('input')); }};
      const played = i => {{ $('draw').querySelectorAll('.file .play')[i].click(); }}, lines_ = () => [...$('draw').querySelectorAll('.file')].map(f => [...f.children].slice(1).map(c => c.className.startsWith('bars') ? /b([a-z0-9]+)/.exec(c.className.slice(5))[1] : [...c.childNodes].map(n => n.textContent).filter(Boolean).join(', ')).filter(Boolean).join(' | '));      // what is under Versions
      const list = name => [whole, ...playlists].find(p => p.name === name).button;
      const numbers_ = b => [...b.querySelectorAll('b')].map(e => e.textContent).filter(Boolean).join(' '), beside = name => numbers_(list(name));       // the red one and the orange one next to it
      const take = () => calls.splice(0);
      const put_ = x => parent.postMessage(x, '*');
      addEventListener('error', e => put_({{ ...said, error: e.message + e.lineno }})); addEventListener('unhandledrejection', e => put_({{ ...said, error: String(e.reason?.stack || e.reason) }}));
      dispatchEvent(new Event('pywebviewready'));
      setTimeout(async () => {{ for (let i = 0; i < 30 && !document.hasFocus(); i++) await wait(); {steps}; put_(said); }}, 100);       // on a busy computer the page has the focus later, and without it no row is told about it
    </script></html>'''
    return app.page().replace('</html>', script)


def run(pages):
    """Opens these pages in one Edge, one after the other, each with exactly its size. pages: name -> steps, and the answers and the size for page().
    -> name -> what its steps put into said"""
    sizes = [more.get('size', USUAL) for _, more in pages.values()]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for i, (steps, more) in enumerate(pages.values()):
            with open(os.path.join(tmp, f'{i}.html'), 'w', encoding='utf-8') as f:
                f.write(page(steps, **{k: v for k, v in more.items() if k != 'size'}))
        path = os.path.join(tmp, 'all.html')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('''<body style="margin: 0"><script>(async () => { const said = [];
              for (const [i, [width, height]] of %s.entries()) {
                const frame = Object.assign(document.createElement('iframe'), { src: `${i}.html`, style: `border: 0; width: ${width}px; height: ${height}px` });
                said.push(await new Promise(done => { onmessage = e => done(e.data); setTimeout(done, 20000, { error: 'it never came to an end' }); frame.onload = () => frame.contentWindow.focus(); document.body.append(frame); }));
                frame.remove();
              }
              document.body.append(Object.assign(document.createElement('pre'), { id: 'said', textContent: JSON.stringify(said) })); })()</script>''' % json.dumps(sizes))
        dom = subprocess.run([EDGE, '--headless', '--disable-gpu', f'--user-data-dir={tmp}\\edge', '--window-size=1300,900', f'--virtual-time-budget={21000 * len(pages)}', '--dump-dom', path],
                             check=True, capture_output=True, timeout=120).stdout.decode('utf-8')
    answer = re.search(r'<pre id="said">(.*?)</pre>', dom, re.S)
    assert answer, 'the page around them stopped with an error'
    said = dict(zip(pages, json.loads(unescape(answer[1]))))
    assert not (wrong := {name: s['error'] for name, s in said.items() if 'error' in s}), wrong
    return said


# Tracks and playlists that more than one part uses
some = [track('B fake.mp3', FAKE, level=160, lists='1'), track('C fake.wav', FAKE, 'WAV lossless', kbps=1411, lists='1'), track('D maybe.mp3', CHECK, level=192, lists='1'),
        track('E good.mp3', lists='1'), track('F small.mp3', claims='MP3 192', level=192, kbps=192, lists='1'), track('G fake.mp3', FAKE, level=128, lists='1')]
few = playlists(some, ('1', 'Friday', 0, ''), ('2', 'Empty', 0, ''))

# Steps are done one after the other on the page, and the tests look at what each one said. These are shared by all that need the export window
GIG = r'''
  const goal = more => ({ sound: '320+', player: 'CDJ-2000', into: 'copy', ...more }), COPY = 'Friday (CDJ-2000)', path = name => row(name).path;
  const plan = (does, more) => { const { size = 512 * 2 ** 20, seconds = 250, ...rest } = more || {}; answers.plan = { goal: goal(rest), copy: COPY, kind: 'CDJ-2000', tracks: does.map((d, i) => ({ path: all[i].path, do: d })), size, seconds }; };
  const job = (path, state, text = '', ask = '', new_ = '') => ({ path, do: 'find', state, text, ask, new: new_ });
  const works = (state, tracks, more) => { answers.getting_ready = { state, text: '', playlist: '1', name: 'Friday', goal: goal(), folder: COPY, kind: 'CDJ-2000', file: '', login: false, done: tracks.filter(t => t.state === 'ready').length, total: tracks.length, tracks, ...more }; };
  const left = () => [...$('lists').children].filter(shown).map(e => [e.querySelector('span').textContent, e.classList.contains('ghost') ? 'dashed' : numbers_(e)].filter(Boolean).join(' '));
  const on = () => [$('gig').querySelector('select').value, ...[...$('gig').querySelectorAll('[aria-pressed=true]')].map(b => b.textContent)];
  const box = () => $('gig').open ? [$('gigTitle').textContent, $('gigBody').textContent] : 'closed';
  const line = i => [...$('gigBody').querySelectorAll('.none')][i], open = async () => { $('toGig').click(); await wait(); }, copy = folder => lines.find(c => c.copy === folder);
  const made_ = (folder, playlist) => ({ folder, playlist, kind: 'CDJ-2000', when: 1, tracks: 1, size: 1, state: '' });
'''


class Page(unittest.TestCase):
    pages = {}          # name: its steps, and what the app answers

    @classmethod
    def setUpClass(cls):
        cls.said = run(cls.pages)

    def says(self, page, **steps):
        for step, expected in steps.items():
            with self.subTest(step):
                self.assertEqual(self.said[page][step], expected)
