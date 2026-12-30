"""python -m unittest - the page itself, in Edge without a window: what it shows, what it asks app.py for, and the keys."""
import json
import os
import re
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from html import unescape

import app

EDGE = os.path.join(os.environ['ProgramFiles(x86)'], r'Microsoft\Edge\Application\msedge.exe')
PAGE = os.path.join(os.path.dirname(app.__file__), 'ui.html')
FAKE, CHECK, OK, MISSING, ERROR = app.q.FAKE, app.q.CHECK, app.q.OK, app.q.MISSING, app.q.ERROR
IDLE = dict(state='idle')
OPEN = 'Close rekordbox, then it goes on by itself'


def track(name, verdict=OK, claims='MP3 320', level=320, lists=(), size=0, kbps=320, **more):
    r = app.q.result(rf'D:\Music\{name}', verdict, 'Nobody knows')
    r.update(name=name, claims=claims, level=level, kbps=kbps, cutoff=16.8, expected=20, seconds=200, lists=list(lists), date=5, size=size, became='', was=None, undo=[])
    r.update(more)
    return dict(r, state=app.q.state(r), bars=app.q.bars(r))


def playlists(rows, *all):
    """all: id, name, depth and which ones are in it, for a folder"""
    return [dict(id=i, name=n, full=n if not d else f'Gigs / {n}', depth=d, folder=bool(h), holds=[i, *h],
                 tracks=[] if h else [r['path'] for r in rows if i in r['lists']]) for i, n, d, h in all]


def checked(rows, lists=(), folder=app.LIBRARY, **more):
    return dict(dict(state='done', total=len(rows), error='', folder=folder, stopped=False, results=rows, playlists=list(lists)), **more)


def data(x):
    return json.dumps(x).replace('<', r'\u003c')


def run(steps, **answers):
    """Opens the page with these answers from the app, does the steps and returns what they put into said."""
    answers = {**dict(which_library=dict(path='x', chosen=False), account=dict(name='me', share=''), getting_ready=IDLE, finding=dict(state='idle', text='', new=[]),
                      changed=[], upgrade='', answer='', undo=[], look='', download='', log_in='', spectrogram=None), **answers}
    script = f'''<script>
      const answers = {data(answers)}, calls = [], said = {{}};
      window.pywebview = {{ api: new Proxy({{}}, {{ get: (_, name) => async (...args) => {{
        if (!['status', 'changed', 'getting_ready', 'finding', 'account', 'which_library', 'spectrogram'].includes(name)) calls.push([name, ...args]);
        if (name === 'status') return structuredClone({{ ...answers.status, results: answers.status.results.slice(args[0]) }});
        return structuredClone(name === 'changed' ? answers.changed.slice(args[0]) : answers[name]); }} }}) }};
      const wait = (ms = 30) => new Promise(done => setTimeout(done, ms));
      const key = (key, more) => document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {{ key, bubbles: true, cancelable: true, ...more }}));
      const shown = e => e && !e.closest('[hidden]') && e.offsetParent !== null;
      const text = id => shown($(id)) ? $(id).textContent : '';
      const names = () => rows.map(r => r.name[0]).join('');
      const row = name => all.find(r => r.name.startsWith(name));
      const last = name => row(name).box.lastChild.textContent;
      const press = (words, where = document) => [...where.querySelectorAll('button')].find(b => shown(b) && b.textContent.replace(/^[?!]/, '') === words).click();
      const kinds = () => [...$('kinds').children].map(c => c.textContent.replace(/^[?!]/, ''));
      const type = (id, words) => {{ $(id).value = words; $(id).dispatchEvent(new Event('input')); }};
      const list = name => [whole, ...playlists].find(p => p.name === name).button;
      const take = () => calls.splice(0);
      const put_ = x => document.body.append(Object.assign(el('pre'), {{ id: 'said', textContent: JSON.stringify(x) }}));
      addEventListener('error', e => put_({{ ...said, error: e.message + e.lineno }})); addEventListener('unhandledrejection', e => put_({{ ...said, error: String(e.reason?.stack || e.reason) }}));
      dispatchEvent(new Event('pywebviewready'));
      setTimeout(async () => {{ {steps}; put_(said); }}, 100);
    </script></html>'''
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, open(PAGE, encoding='utf-8') as f:
        path = os.path.join(tmp, 'page.html')
        with open(path, 'w', encoding='utf-8') as page:
            page.write(f.read().replace('</html>', script))
        dom = subprocess.run([EDGE, '--headless', '--disable-gpu', f'--user-data-dir={tmp}\\edge', '--window-size=1040,700', '--virtual-time-budget=20000', '--dump-dom', path],
                             check=True, capture_output=True, timeout=60).stdout.decode('utf-8')
    answer = re.search(r'<pre id="said">(.*?)</pre>', dom, re.S)
    assert answer, 'the page stopped with an error'
    said = json.loads(unescape(answer[1]))
    assert 'error' not in said, said
    return said


# Done one after the other on the page. The tests look at what each step said
LIST = r'''
  said.first = [text('title'), text('about'), names(), kinds(), $('window').hidden];
  said.marks = Object.fromEntries(all.map(r => { const c = r.box.children; return [r.name[0], [c[1].firstChild.className, c[4].firstChild?.className.trim() ?? '', c[5].textContent, c[6].textContent, c[6].classList.contains('fake'), c[1].firstChild.title]]; }));
  const paints = Object.fromEntries(['good', 'bad', 'ear', 'text', 'off'].map(c => { const e = document.body.appendChild(el('p')); e.style.color = `var(--${c})`; const rgb = getComputedStyle(e).color; e.remove(); return [rgb, c]; }));
  said.colours = ['B', 'W', 'E', 'X'].map(n => [...row(n).box.children[4].querySelectorAll('i')].map(i => paints[getComputedStyle(i).backgroundColor]).join(' '));
  said.left = [whole, ...playlists].map(p => [p.name, p.button.lastChild.textContent]);
  const head = i => $('head').children[i].querySelector('button').click();
  said.sorted = [2, 2, 3, 4, 4, 5, 6, 1].map(i => { head(i); return names(); }); sort = ''; render();
  list('Friday').click(); said.playlist = [text('title'), text('about'), names(), kinds()];
  list('Gigs').click(); said.folder = [names(), text('about')];
  list('Empty').click(); said.empty = [text('empty'), kinds(), names()];
  list('All tracks').click(); press('Fake 3'); said.fake = [names(), text('head').includes('Upgrade all 3'), text('save'), getComputedStyle(row('B').box.querySelector('.shy')).opacity];
  press('Save list'); said.save = take();
  press('Not sure 1'); said.unsure = [names(), text('save'), last('D')];
  press('Broken 1'); said.broken = [names(), text('head').includes('Upgrade it')];
  press('All 9'); said.quiet = [getComputedStyle(row('B').box.querySelector('.shy')).opacity, last('E'), text('head').includes('Upgrade')];
  type('search', 'GOOD e'); said.search = [names(), text('more')];
  type('search', 'zzz'); said.none = [text('empty'), text('more')]; type('search', '');
  type('find', 'gigs'); said.find = playlists.filter(p => !p.button.hidden).map(p => p.name);
  type('find', 'friday'); said.around = playlists.filter(p => !p.button.hidden).map(p => p.name);
  type('find', 'nope'); said.nowhere = $('lists').textContent.includes('No playlist called “nope”'); type('find', '');
  said.tags = [document.querySelectorAll('#rows b, #rows img').length, row('C').box.children[2].textContent, list('<i>Odd</i>').textContent];
  row('B').box.click(); await wait(); said.right = [...$('draw').querySelectorAll('h2, .say, .facts span, p, button')].map(e => e.textContent);
  row('B').box.click(); said.again = $('draw').hidden;
  row('S').box.click(); said.cut = $('draw').querySelector('.say').textContent; row('W').box.click(); said.lossless = $('draw').querySelector('.say').textContent;
  row('D').box.click(); said.why = $('draw').textContent.includes('Nobody knows'); row('A').box.click(); said.gone = [...$('draw').querySelectorAll('.say, button')].map(e => e.textContent); shut();
  $('settings').click(); said.settings = [...$('panel').querySelectorAll('p, button')].map(e => e.textContent.replace(/\d+:\d+/, 'now'));
  key('Escape'); said.closed = [$('panel').hidden, document.activeElement.id];
'''
KEYS = r'''
  key('ArrowDown'); key('ArrowDown'); said.down = [cur.name[0], document.activeElement === cur.box];
  key('ArrowUp'); key('Enter'); said.enter = [cur.name[0], shown($('draw'))];
  key('ArrowDown'); said.along = $('draw').querySelector('h2').textContent;
  key(' '); said.space = take();
  $('settings').click(); key('Escape'); said.top = [$('panel').hidden, $('draw').hidden]; key('Escape'); said.next = [$('draw').hidden, document.activeElement === cur.box];
  key('f', { ctrlKey: true, code: 'KeyF' }); said.search = document.activeElement.id;
  key('ArrowDown'); said.out = document.activeElement === cur.box;
  said.tabs = [...$('rows').querySelectorAll('.item')].filter(b => b.tabIndex === 0).length;
  said.inside = [...cur.box.querySelectorAll('button')].every(b => b.tabIndex === 0);
  said.nameless = [...document.querySelectorAll('button')].filter(b => shown(b) && !b.textContent.trim() && !(b.title && b.getAttribute('aria-label'))).length;
  type('find', 'fri'); $('find').focus(); key('Enter'); said.playlist = text('title'); key('ArrowUp'); said.up = document.activeElement.textContent;
  $('toNew').click(); said.new = document.activeElement.id; key('Escape'); said.back = [shown($('list')), document.activeElement.id];
'''
UPGRADE = r'''
  const job = (name, state, text = '', ask = '', new_ = '') => ({ path: `D:\\Music\\${name}`, do: 'find', state, text, ask, new: new_ });
  const works = (tracks, more) => { answers.getting_ready = { state: 'working', text: '', playlist: '1', login: false, tracks, ...more }; };
  const swapped = (name, to, more) => { const r = row(name); return { old: r.path, rows: [{ ...plainOf(r), away: true, lists: [] }, { ...plainOf(r), path: `D:\\DJ\\${to}`, name: to, state: 'good', bars: '3', verdict: 'OK', claims: 'WAV lossless', kbps: 1411, became: 'Replaced', undo: [r.lists], was: { name: r.name, state: r.state }, ...more }] }; };
  const plainOf = r => { const { box, job, homes, kept, words, ...x } = r; return x; };
  list('Friday').click(); press('Fake 3');
  works([job('B fake.mp3', 'looking', 'Searching')]);
  press('Upgrade', row('B').box); await wait(); said.one = [take(), last('B'), last('C'), text('head').includes('Stop'), names()];
  works([job('B fake.mp3', 'downloading', 'Downloading 45%'), job('C fake.wav', 'looking', 'Waiting 20 seconds')]);
  press('Upgrade', row('C').box); await wait(); said.joined = [take(), last('B'), last('C'), list('Friday').lastChild.textContent, list('Empty').lastChild.textContent];
  const top = names(), height = row('B').box.offsetHeight;
  answers.changed = [swapped('B', 'B new.wav')]; works([job('C fake.wav', 'checking')]);
  await wait(1200); said.swapped = [names() === top, row('B').name, last('B'), kinds(), list('Friday').lastChild.textContent, row('B').box.offsetHeight === height, last('C')];
  works([job('C fake.wav', 'checking')], { state: 'rekordbox', text: OPEN });
  await wait(1200); said.open = [text('banner'), $('banner').classList.contains('warn')];
  list('All tracks').click(); said.everywhere = text('banner').startsWith('Close rekordbox'); list('Friday').click(); press('Fake 2'); said.away = names();
  works([job('C fake.wav', 'ready', 'Nobody has a better one'), job('F small.mp3', 'ask', 'May be another version. Listen before you use it', 'new', 'D:\\DJ\\f.wav')], { state: 'almost' });
  await wait(1200); said.over = [last('C').startsWith('No better one found'), text('banner'), text('said'), text('head').includes('Stop'), kinds()];
  press('Not sure 2'); said.doubt = [names(), last('F'), row('F').box.children[1].firstChild.className, row('F').box.lastChild.title];
  row('F').box.click(); await wait(); said.both = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); press('Play new', $('draw')); press('Play old', $('draw')); said.played = take(); shut();
  works([job('F small.mp3', 'checking')]); press('Use it', row('F').box); await wait(); said.use = take();
  answers.changed.push(swapped('F', 'F new.wav')); answers.getting_ready = { state: 'done', tracks: [] }; await wait(1200); said.used = [last('F').includes('Undo'), text('said')];
  answers.undo = 'Close rekordbox first'; list('Friday').click(); press('Upgraded 2'); said.upgraded = [names(), last('B')];
  press('Undo', row('B').box); await wait(); said.refused = [take(), text('said'), last('B').includes('Undo')];
  const old = { ...answers.status.results.find(r => r.name[0] === 'B'), back: true };
  answers.undo = [{ ...plainOf(row('B')), away: true, lists: [], undo: [], became: '' }, old];
  press('Undo', row('B').box); await wait(); said.undone = [row('B').name, kinds(), text('said')]; take();
  press('Fake 3'); said.all = text('head').includes('Upgrade all'); works([]); press('Upgrade all 2'); await wait(); said.these = take();
  press('Stop', $('head')); await wait(); said.stop = take();
'''
CONVERTED = r'''
  press('Converted 2'); said.shown = [names(), last('H')];
  const back = name => { const r = answers.status.results.find(r => r.name[0] === name); return [{ ...r, undo: [], became: '', away: true }, { ...r, path: r.path + 'x', undo: [], became: '', back: true }]; };
  answers.undo = back('H'); press('Undo all 2'); answers.undo = back('H'); await wait(0); await wait(); said.first = take().map(c => c[1]); said.toast = text('said');
'''
LOGIN = r'''
  answers.upgrade = 'login'; press('Fake 1'); press('Upgrade it'); await wait(); said.asked = [$('login').open, take(), last('B')];
  $('user').value = 'me'; $('password').value = 'secret'; answers.upgrade = ''; answers.getting_ready = { state: 'working', text: '', playlist: null, login: false, tracks: [{ path: all[0].path, do: 'find', state: 'looking', text: '', ask: '', new: '' }] };
  $('enter').click(); await wait(); said.goes_on = [$('login').open, take(), last('B')];
  answers.getting_ready = { state: 'failed', text: 'Wrong name or password', login: true, tracks: [] }; await wait(1200); said.wrong = [$('login').open, $('wrong').textContent, $('password').value]; take();
  $('cancel').click(); press('Upgrade', row('B').box); await wait(); said.again = [$('login').open, take()];
  $('user').value = 'me'; $('password').value = 'better'; $('enter').click(); await wait(); said.then = take();
'''
NEW = r'''
  list('Friday').click(); type('search', 'oru copper'); press('Find “oru copper” as a new track'); await wait(); said.sent = [take(), text('title'), $('new').value, shown($('list')), text('done')];
  answers.finding = { state: 'working', text: '', new: [search('oru copper', [v('Oru (Dub)', 'WAV', 1411), v('Oru', 'MP3 320', 320)], { worse: 1, kinds: ['MP3 192'] })] }; await follow();
  const lines = () => [...$('versions').children].map(b => b.className === 'lead' ? b.textContent : [...b.children].map(c => c.textContent).join('|'));
  const box = name => [...versions.values()].find(x => x.name === name).box;
  said.versions = lines(); said.grey = [box('Oru (Dub)').children[1].firstChild.className, box('Oru (Dub)').children[4].firstChild.className, $('versions').querySelectorAll('i i, em').length];
  press('Download', box('Oru')); await wait(); said.download = take();
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, 'downloading', 'Downloading 45%'); await follow(); said.progress = [box('Oru').lastChild.textContent, list('Friday').lastChild.textContent, text('shelfHead').includes('Stop')];
  $('done').click(); said.back = [shown($('list')), names(), $('search').value]; list('All tracks').click(); $('toNew').click(); said.stay = lines().length;
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\oru.mp3'); await follow();
  said.found = [box('Oru').lastChild.textContent, box('Oru').children[1].firstChild.className, box('Oru').children[4].firstChild.className.trim()];
  press('Show the file', box('Oru')); box('Oru').querySelector('.play').click(); said.file = take();
  answers.finding.new.unshift(search('ab cd', [], { state: 'waiting', wait: 20 })); type('new', 'ab cd'); $('ask').requestSubmit(); await wait(); said.next = [take(), lines()[0], shelved.map(x => x.name)];
  answers.look = 'short'; type('new', 'a'); $('ask').requestSubmit(); await wait(); said.short = text('said');
  said.messages = [{ state: 'looking' }, { state: 'done' }, { state: 'done', worse: 2, kinds: ['MP3 192', 'OGG'] }, { state: 'again', note: '18:00' }].map(s => message(search('x', [], s)));
  said.owned = [owned('good e'), owned('nothing')];
  answers.finding = { state: 'pausing', text: 'Soulseek sent us away. It goes on in 10 minutes', new: [] }; await follow(); said.pause = text('banner');
'''
NEW = r'''const v = (name, kind, kbps, state = '', text = '', new_ = '') => ({ path: 'new: ' + name, name, seconds: 200, kind, kbps, people: 9, state, text, new: new_ });
  const search = (text, versions, more) => ({ text, state: 'done', wait: 0, note: '', worse: 0, kinds: [], versions, ...more });
''' + NEW
FOLDER = r'''
  said.first = [text('title'), text('toNew'), $('lists').textContent, shown($('find'))];
  press('Fake 1'); said.words = [last('B'), text('head').includes('Download it')];
  answers.getting_ready = { state: 'done', text: '', playlist: null, login: false, tracks: [{ path: all[0].path, do: 'find', state: 'ready', text: '', ask: '', new: 'D:\\DJ\\b.wav' }] };
  press('Download', row('B').box); await wait(); said.there = last('B'); press('Show the file', row('B').box); said.calls = take();
  type('search', 'x'); said.more = text('more'); type('search', '');
  $('settings').click(); said.settings = [...$('panel').querySelectorAll('button')].map(b => b.textContent);
'''


def pages():
    rows = [track('A gone.mp3', MISSING, '', 0, lists='12', seconds=0, kbps=0), track('B fake.mp3', FAKE, level=160, lists='12', size=3 * 2 ** 20),
            track('C <b>flac</b>.flac', claims='FLAC lossless', kbps=900), track('D maybe.mp3', CHECK, level=192, lists='2', size=2 ** 20),
            track('E good.mp3', lists='1', size=2 ** 20), track('L low.mp3', claims='MP3 192', level=192, kbps=192, lists='2'),
            track('S stops.mp3', stops=201.3, seconds=287.7), track('W fake.wav', FAKE, 'WAV lossless', kbps=1411), track('X real.wav', claims='WAV lossless', kbps=1411)]
    rows[0], rows[4] = rows[4], rows[0]       # so that the order of the playlist isn't the alphabet
    lists = playlists(rows, ('0', 'Gigs', 0, '12'), ('1', 'Friday', 1, ''), ('2', 'New', 1, ''), ('3', 'Empty', 0, ''), ('4', '<i>Odd</i>', 0, ''))
    some = [track('B fake.mp3', FAKE, level=160, lists='1'), track('C fake.wav', FAKE, 'WAV lossless', kbps=1411, lists='1'), track('D maybe.mp3', CHECK, level=192, lists='1'),
            track('E good.mp3', lists='1'), track('F small.mp3', claims='MP3 192', level=192, kbps=192, lists='1'), track('G fake.mp3', FAKE, level=128, lists='1')]
    few = playlists(some, ('1', 'Friday', 0, ''), ('2', 'Empty', 0, ''))
    converted = [track(n, became='Converted', undo=[['1']], lists='1', was=dict(name=n[0] + '.wav', state='good')) for n in ('H.mp3', 'I.mp3')]
    folder = [{k: v for k, v in dict(track('B fake.mp3', FAKE, level=160), folder='House').items() if k != 'lists'}]
    many = [track(f'{i:04} track.mp3', FAKE if i % 9 == 0 else OK, lists='1') for i in range(1300)]
    return dict(
        list=(LIST, dict(status=checked(rows, lists))), keys=(KEYS, dict(status=checked(rows, lists))),
        upgrade=(f'const OPEN = {data(OPEN)};' + UPGRADE, dict(status=checked(some, few))),
        converted=(CONVERTED, dict(status=checked(converted, playlists(converted, ('1', 'Friday', 0, ''))))),
        login=(LOGIN, dict(status=checked(some[:1], few), account=dict(name='', share=''))),
        new=(NEW, dict(status=checked(some, few))), folder=(FOLDER, dict(status=checked(folder, folder=r'D:\Music\House'))),
        checking=('''await wait(400); said.now = [text('title'), text('about'), text('halt'), text('toNew'), names(), $('line').firstChild.style.width]; press('Stop'); said.calls = take(); const first = row('B').box;
          answers.status.results.push(answers.more); await wait(400); said.more = [names(), first === row('B').box]; answers.status.state = 'done'; answers.status.stopped = true; await wait(400); said.done = [text('about'), text('halt'), text('toNew')]''',
                  dict(status=checked(some[:2], few, state='scanning', total=8), more=some[3])),
        start=("said.start = [$('start').hidden, $('start').innerText.toUpperCase()]", dict(which_library=dict(path='', chosen=False), status=checked([], state='idle', folder=''))),
        broken=("said.start = [$('start').hidden, $('note').textContent]", dict(status=checked([], error='The library cannot be read'))),
        many=('''list('Friday').click(); const t = performance.now(); type('search', '7'); type('search', ''); press('Fake 145'); press('All 1300'); $('head').children[3].firstChild.click(); $('rows').offsetHeight;
          said.time = performance.now() - t; said.rows = $('rows').children.length''', dict(status=checked(many, playlists(many, ('1', 'Friday', 0, ''))))))


class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ThreadPoolExecutor(3) as pool:         # each of them is an Edge
            cls.said = dict(zip(pages(), pool.map(lambda page: run(page[0], **page[1]), pages().values())))

    def says(self, page, **steps):
        for step, expected in steps.items():
            with self.subTest(step):
                self.assertEqual(self.said[page][step], expected)

    # the list

    def test_the_marks(self):
        self.says('list', marks=dict(
            A=['st broken', '', 'MP3', '', False, 'Broken'], B=['st fake', 'bars b1', 'MP3', '320', True, 'Fake'], C=['st good', 'bars b3', 'FLAC', '900', False, 'Good'],
            D=['st unsure', 'bars bq1', 'MP3', '320', False, 'Nobody knows'], E=['st good', 'bars b2', 'MP3', '320', False, 'Good'],
            L=['st low', 'bars b1', 'MP3', '192', False, 'Real, but below 320'], S=['st fake', 'bars b1', 'MP3', '320', True, 'Fake'],
            W=['st fake', 'bars b2', 'WAV', '1411', True, 'Fake'], X=['st good', 'bars b3', 'WAV', '1411', False, 'Good']))

    def test_the_colours_of_the_bars(self):
        self.says('list', colours=['bad off off', 'text text off', 'text text off', 'good good good'])

    def test_all_tracks_and_the_numbers(self):
        self.says('list', first=['All tracks', '9 tracks, 5 MB', 'ABCDELSWX', ['All 9', 'Fake 3', 'Not sure 1', 'Below 320 1', 'Broken 1'], False],
                  left=[['All tracks', '3'], ['Gigs', '1'], ['Friday', '1'], ['New', '1'], ['Empty', ''], ['<i>Odd</i>', '']])

    def test_a_playlist_has_the_order_of_rekordbox(self):
        self.says('list', playlist=['Friday', '3 tracks, 4 MB', 'EBA', ['All 3', 'Fake 1', 'Broken 1']], folder=['ABDEL', '5 tracks, 5 MB'],
                  empty=['No tracks here', ['All 0'], ''])

    def test_sorting(self):
        up, down, time, bars, worse, kind, rate, mark = self.said['list']['sorted']
        self.assertEqual((up, down), ('ABCDELSWX', 'XWSLEDCBA'))
        self.assertEqual((time[0], time[-1]), ('A', 'S'))
        self.assertEqual((bars, worse[:2]), ('ABLSDEWCX', 'CX'))
        self.assertEqual((kind[0], kind[-2:], rate, mark), ('C', 'WX', 'ALBDESCWX', 'ABSWDLCEX'))

    def test_the_chips(self):
        self.says('list', fake=['BSW', True, 'Save list', '1'], unsure=['D', '', ''], broken=['A', True], quiet=['0', '', False],
                  save=[['export', 'All tracks fake', [rf'D:\Music\{n}' for n in ('B fake.mp3', 'S stops.mp3', 'W fake.wav')]]])

    def test_both_searches(self):
        self.says('list', search=['E', 'Find “GOOD e” as a new track'], none=['No track called “zzz”', 'Find “zzz” as a new track'],
                  find=['Gigs', 'Friday', 'New'], around=['Gigs', 'Friday'], nowhere=True)

    def test_names_are_never_html(self):
        self.says('list', tags=[0, 'C <b>flac</b>', '<i>Odd</i>'])

    def test_the_right_side(self):
        right = self.said['list']['right']
        for part in ('B fake', 'Says 320, sounds like 160', 'MP3', '320 kbps', '3 MB', 'Play', 'Upgrade', 'In Gigs / Friday and Gigs / New', 'Show the file'):
            self.assertIn(part, right)
        self.says('list', again=True, cut='Stops at 3:21, should be 4:48', lossless='Says lossless, sounds like 320', why=True, gone=['', '!The file is gone', 'Upgrade'])

    def test_settings(self):
        self.says('list', settings=['rekordbox library. Checked at now', 'Look again', 'Another library', 'Check a folder', 'Soulseek: me'], closed=[True, 'settings'])

    def test_1300_tracks(self):
        self.assertEqual(self.said['many']['rows'], 1300)
        self.assertLess(self.said['many']['time'], 1500)

    # the keyboard

    def test_through_the_list(self):
        self.says('keys', down=['B', True], enter=['A', True], along='B fake', space=[['play', r'D:\Music\B fake.mp3']], search='search', out=True)

    def test_escape_closes_what_is_on_top(self):
        self.says('keys', top=[True, False], next=[True, True], new='new', back=[True, 'toNew'])

    def test_one_stop_for_the_whole_list(self):
        self.says('keys', tabs=1, inside=True, nameless=0)

    def test_playlists_with_the_keyboard(self):
        self.says('keys', playlist='Friday', up='Gigs1')

    # an upgrade

    def test_upgrade_one(self):
        self.says('upgrade', one=[[['upgrade', [r'D:\Music\B fake.mp3'], '1']], 'Searching', 'Upgrade', True, 'BCG'])

    def test_another_one_joins(self):
        self.says('upgrade', joined=[[['upgrade', [r'D:\Music\C fake.wav'], '1']], '45%', 'Waiting', '27%', ''])

    def test_a_replaced_track_stays_until_another_list(self):
        self.says('upgrade', swapped=[True, 'B new.wav', 'Undo', ['All 6', 'Fake 2', 'Not sure 1', 'Below 320 1', 'Upgraded 1'], '95%', True, 'Checking'], away='CG')

    def test_rekordbox_is_open(self):
        self.says('upgrade', open=[OPEN + 'Stop', True], everywhere=True)

    def test_a_doubt(self):
        self.says('upgrade', over=[True, '', '1 track upgraded. In rekordbox, select it and choose Analyze Track. 1 needs your ears: look under Not sure.', False,
                                   ['All 6', 'Fake 2', 'Not sure 2', 'Below 320 1', 'Upgraded 1']],
                  doubt=['DF', 'Use itKeep old', 'st unsure', 'May be another version. Listen before you use it'], both=['Play old', 'Play new', 'Use it', 'Keep old'],
                  played=[['play', r'D:\DJ\f.wav'], ['play', r'D:\Music\F small.mp3']], use=[['answer', r'D:\Music\F small.mp3', 'use']],
                  used=[True, '1 track upgraded. In rekordbox, select it and choose Analyze Track.'])

    def test_undo(self):
        self.says('upgrade', upgraded=['BF', 'was MP3Undo'], refused=[[['undo', r'D:\DJ\B new.wav', ['1']]], 'Close rekordbox first', True],
                  undone=['B fake.mp3', ['All 6', 'Fake 3', 'Not sure 1', 'Upgraded 1'], 'The old one is back'])

    def test_upgrade_all_leaves_out_what_was_taken_back(self):
        self.says('upgrade', these=[['upgrade', [r'D:\Music\C fake.wav', r'D:\Music\G fake.mp3'], '1']], stop=[['stop_getting_ready']])

    def test_undo_all(self):
        self.says('converted', shown=['HI', 'was WAVUndo'], first=[r'D:\Music\H.mp3', r'D:\Music\I.mp3'], toast='2 tracks are back as they were')

    def test_login_first_and_then_it_goes_on(self):
        self.says('login', asked=[True, [['upgrade', [r'D:\Music\B fake.mp3'], None]], 'Upgrade'],
                  goes_on=[False, [['log_in', 'me', 'secret'], ['upgrade', [r'D:\Music\B fake.mp3'], None]], 'Searching'])

    def test_a_refused_login_is_not_tried_again(self):
        self.says('login', wrong=[True, 'Wrong name or password', ''], again=[True, []], then=[['log_in', 'me', 'better'], ['upgrade', [r'D:\Music\B fake.mp3'], None]])

    # new tracks

    def test_from_the_track_search(self):
        self.says('new', sent=[[['look', 'oru copper']], 'Friday', 'oru copper', False, 'Done'])

    def test_versions(self):
        self.says('new', versions=['oru copper1 more version is only there as MP3 192.', '||Oru (Dub)|3:20||WAV|1411|9|Download', '||Oru|3:20||MP3|320|9|Download'],
                  grey=['st raw', 'bars b3 raw', 0])

    def test_download(self):
        self.says('new', download=[['download', ['new: Oru']]], progress=['45%', '46%', True], found=['Show the file', 'st good', 'bars b2'],
                  file=[['reveal', r'D:\DJ\oru.mp3'], ['play', r'D:\DJ\oru.mp3']])

    def test_going_away_and_back(self):
        self.says('new', back=[True, 'BCDEFG', ''], stay=3)

    def test_the_next_search_goes_on_top(self):
        self.says('new', next=[[['look', 'ab cd']], 'ab cdStarts in 20 seconds. Soulseek blocks people who search too quickly.', ['Oru']], short='Type at least 3 letters or digits.')

    def test_what_a_search_says(self):
        self.says('new', messages=['Searching. This takes 12 seconds.', 'Nobody has it right now. Check the spelling, or try fewer words.', 'People only have it as MP3 192 and OGG.',
                                   'Already searched for today. It can search again after 18:00.'],
                  owned=['You already have E good (Friday)', ''], pause='Soulseek sent us away. It goes on in 10 minutesStop')

    # a folder, the check and the start

    def test_a_folder(self):
        self.says('folder', first=['House', '', 'House1', False], words=['Download', True], there='Show the file', more='',
                  calls=[['upgrade', [r'D:\Music\B fake.mp3'], None], ['reveal', r'D:\DJ\b.wav']],
                  settings=['Look again', 'My rekordbox library', 'Another library', 'Check another folder', 'Soulseek: me'])

    def test_a_check(self):
        self.says('checking', now=['All tracks', '2 of 8 tracks checked', 'Stop', '', 'BC', '25%'], calls=[['cancel']], more=['BCE', True],
                  done=['3 tracks, 0 MB. 3 of 8 checked', '', 'Find new tracks'])

    def test_the_start(self):
        hidden, text = self.said['start']['start']
        self.assertFalse(hidden)
        self.assertIn('CHECK A FOLDER', text)
        self.assertIn('FIND MY REKORDBOX LIBRARY', text)
        self.assertNotIn('MY REKORDBOX LIBRARY\n', text.replace('FIND MY', ''))
        self.says('broken', start=[False, 'The library cannot be read'])


if __name__ == '__main__':
    unittest.main()
