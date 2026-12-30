"""python -m unittest - the page itself, in Edge without a window: how it sorts the tracks, the ticks and the buttons."""
import itertools
import json
import os
import re
import subprocess
import tempfile
import unittest
from html import unescape

import app
from players import PLAYERS, problems

EDGE = os.path.join(os.environ['ProgramFiles(x86)'], r'Microsoft\Edge\Application\msedge.exe')
PAGE = os.path.join(os.path.dirname(app.__file__), 'ui.html')
FLAC, ODD = problems('FLAC', 'flac', 44100, 16), problems('WAV', 'wav', 44100, 16, True)


def track(name, verdict=app.q.OK, claims='MP3 320', level=320, problems=(), lists=()):
    r = app.q.result(rf'D:\Music\{name}', verdict, 'Nobody knows')
    r.update(name=name, claims=claims, level=level, looks='~160k', cutoff=16.8, expected=20, problems=list(problems), lists=list(lists), date=5)
    return r


def data(x):
    return json.dumps(x).replace('<', r'\u003c')


def run(answers, steps):
    """Opens the page with these answers from the app. -> what the steps put into "said"."""
    script = f'''<script>
      const answers = {data(answers)}, calls = [], remembered = [], played = [], drawn = [], asked_for = [];
      window.pywebview = {{ api: new Proxy({{}}, {{ get: (_, name) => async (...args) => {{
        asked_for.push(name);
        if (name === 'remember') remembered.push(args); else if (name === 'replace') calls.push(args); else if (name === 'play') played.push(...args); else if (name === 'spectrogram') drawn.push(...args);
        return structuredClone(answers[name]); }} }}) }};
      const first = ['start', 'scanning', 'window'].filter(id => !$(id).hidden);
      dispatchEvent(new Event('pywebviewready'));
      {steps}
    </script></html>'''
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, open(PAGE, encoding='utf-8') as f:
        path = os.path.join(tmp, 'page.html')
        with open(path, 'w', encoding='utf-8') as page:
            page.write(f.read().replace('</html>', script))
        dom = subprocess.run([EDGE, '--headless', '--disable-gpu', f'--user-data-dir={tmp}\\edge', '--virtual-time-budget=5000', '--dump-dom', path],
                             check=True, capture_output=True, timeout=60).stdout.decode('utf-8')
    answer = re.search(r'<pre id="said">(.*?)</pre>', dom, re.S)
    assert answer, 'the page stopped with an error'
    return json.loads(unescape(answer[1]))


# Done one after the other on the page. The tests look at what each step said
STEPS = '''
  const click = (r, shiftKey) => r.box.querySelector('.tick').dispatchEvent(new MouseEvent('click', { bubbles: true, shiftKey }));
  const key = (key, more) => document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, ...more }));
  const names = list => [...list].map(r => r.name[0]).join('');
  const seen = id => $(id).hidden ? '' : $(id).textContent;
  const buttons = () => ['swap', 'better', 'save', 'halt'].map(seen).filter(Boolean).join(', ');
  const choose = (id, value) => { $(id).value = value; $(id).onchange(); };
  const said = {};
  said.sorted = COMBOS.map(([r, b, p]) => { below = b; player = p; const { state, text, more } = judge(r); return [state, text, more ?? '']; });
  below = 320; player = '';
  said.first = [tab, names(rows), seen('toFix'), [...document.querySelectorAll('.tab i')].map(i => +i.textContent), buttons(), seen('size')];
  click(rows[0]); said.one = [names(picked), seen('size')];
  click(rows[2], true); said.range = names(picked);
  $('everything').click(); said.all = names(picked);
  $('everything').click(); said.none = names(picked);
  $('rows').focus(); key('ArrowDown'); key('ArrowDown'); key(' '); said.keys = [cur.name[0], names(picked), seen('name')];
  key('a', { ctrlKey: true, code: 'KeyA' }); said.ctrlA = names(picked);
  go(at, 'all'); said.gone = [names(picked), names(rows), cur];
  click(rows[0]); choose('below', '160'); said.easier = [names(picked), tab, whole.counts];
  choose('player', 'CDJ-3000'); said.player = whole.counts.fix;
  choose('below', '320'); choose('player', '');
  go(playlists[1]); said.playlist = [names(rows), $('headline').textContent];
  $('search').value = 'zzz'; render(); said.empty = seen('empty'); $('search').value = '';
  go(whole, 'fix'); await search(); await new Promise(done => setTimeout(done, 50));
  said.searching = [buttons(), seen('news'), names(all.filter(r => r.hunt)), batch.button.hidden, rows.map(r => [...r.box.lastChild.children].map(e => e.textContent).join(' ').trim())];
  go(batch); said.batch = [names(rows), tab];
  go(whole); look(all[1]); finding.state = 'done'; answers.finding.state = 'done'; answers.finding.tracks[0] = { ...answers.finding.tracks[0], state: 'replaced', offer: 'undo', new: 'D:/Music/new.wav' };
  const before = names(rows); await actions.replace(); render();     // as when typing in the search
  $('own').children[0].click(); await new Promise(done => setTimeout(done, 400));
  said.file = [played, drawn.at(-1), rows.find(r => r === all[1]).box.children[1].title];
  said.replaced = [before === names(rows), all[1].now.state, whole.counts.fix, $('offers').textContent, calls.at(-1), seen('said')];
  answers.replace = 'Close rekordbox first'; answers.finding.tracks = [1, 3].map(i => ({ ...answers.finding.tracks[0], path: all[i].path, state: 'found', offer: 'replace' }));
  await follow(); calls.length = 0; go(whole, 'all'); await actions.replace(); said.open = [calls.length, seen('said'), $('swap').disabled];
  go(whole, 'fix'); said.left = names(rows); said.remembered = remembered.slice(0, 2);
  document.body.append(Object.assign(el('pre'), { id: 'said', textContent: JSON.stringify(said) }));
'''


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = [track('A gone.mp3', app.q.MISSING, '', 0, lists='1'), track('B fake.mp3', app.q.FAKE, level=160, lists='12'),
                track('C <b>flac</b>.flac', claims='FLAC lossless', problems=FLAC), track('D maybe.mp3', app.q.CHECK, level=192, lists='2'),
                track('E good.mp3'), track('F small.mp3', claims='MP3 192', level=192, lists='2')]
        lists = [dict(id=i, name=n, full=n, depth=0, folder=False, holds=[i]) for i, n in (('1', 'Friday'), ('2', 'New'))]
        kinds = [track('x.mp3', v, c, level, p) for (v, c), level, p in itertools.product(
            ((app.q.MISSING, ''), (app.q.ERROR, ''), (app.q.FAKE, 'WAV lossless'), (app.q.CHECK, 'MP3 320'), (app.q.OK, 'MP3 192')),
            (0, 160, 320), ([], FLAC, ODD))]
        cls.combos = [(r, below, player) for r in kinds for below in (0, 192, 320) for player in ('', 'CDJ-2000NXS', 'CDJ-3000')]
        found = dict(state='found', text='MP3 320', note='', offer='replace', new='D:/new.mp3')
        answers = dict(
            settings=dict(below=320, player=''), players=list(PLAYERS), which_library=dict(path='x', chosen=False), account=dict(name='', share=''),
            status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False, results=rows, playlists=lists),
            find='', replace=dict(path=rows[1]['path'], file='D:/Music/new.wav', verdict=app.q.OK, level=320),
            finding=dict(state='working', text='', total=2, done=1, found=1, folder='D:/', tracks=[
                dict(found, path=rows[1]['path']), dict(path=rows[2]['path'], state='downloading', text='Downloading 45%', note='', offer='', new='')]))
        cls.said = run(answers, f"setTimeout(async () => {{ {STEPS.replace('COMBOS', data(cls.combos))} }}, 300);")

    def judged(self, verdict, level, problems=(), below=320, player='', claims=None):
        for (r, b, p), said in zip(self.combos, self.said['sorted']):
            if (r['verdict'], r['level'], r['problems'], b, p) == (verdict, level, list(problems), below, player):
                return said

    def test_quality(self):
        self.assertEqual(self.judged(app.q.FAKE, 160), ['fix', 'Sounds like 160k', 'says WAV'])
        self.assertEqual(self.judged(app.q.OK, 160), ['fix', 'Only 160k', 'MP3 192'])
        self.assertEqual(self.judged(app.q.CHECK, 160), ['unsure', 'Maybe 160k', 'says MP3 320'])
        self.assertEqual(self.judged(app.q.CHECK, 0)[0], 'unsure')
        self.assertEqual(self.judged(app.q.FAKE, 320)[0], 'good', 'a WAV that is worth 320k')

    def test_as_good_as_it_says(self):
        self.assertEqual([self.judged(v, 160, below=0)[0] for v in (app.q.FAKE, app.q.CHECK, app.q.OK)], ['fix', 'unsure', 'good'])

    def test_players(self):
        self.assertEqual(self.judged(app.q.FAKE, 160, FLAC), ['fix', "Won't play", 'FLAC on 12 players'])
        self.assertEqual(self.judged(app.q.OK, 320, FLAC, player='CDJ-2000NXS'), ['fix', "Won't play", 'FLAC on the CDJ-2000NXS'])
        self.assertEqual(self.judged(app.q.OK, 320, FLAC, player='CDJ-3000')[0], 'good')
        self.assertEqual(self.judged(app.q.OK, 320, ODD), ['unsure', 'Might not play', 'Oddly saved WAV on some players'])
        self.assertEqual(self.judged(app.q.OK, 160, ODD)[1], 'Only 160k', 'the worse problem counts')

    def test_missing_and_unreadable(self):
        self.assertEqual(self.judged(app.q.MISSING, 0), ['fix', 'File is gone', 'was in Music'])
        self.assertEqual(self.judged(app.q.ERROR, 0), ['fix', "Can't be read", ''])

    def test_the_search_goes_by_the_same_rules(self):
        for (r, below, player), (state, *_) in zip(self.combos, self.said['sorted']):
            self.assertEqual(app.not_good(r, below, player), state != 'good', (r, below, player))

    def test_worst_first(self):
        self.assertEqual(self.said['first'], ['fix', 'ACBF', '4 to fix', [4, 1, 1, 6], 'Find better versions, Save list', '4 tracks'])

    def test_ticks(self):
        self.assertEqual([self.said[k] for k in ('one', 'range', 'all', 'none', 'ctrlA')], [['A', '1 picked'], 'ACB', 'ACBF', '', 'CABF'])

    def test_keys(self):
        self.assertEqual(self.said['keys'], ['C', 'C', 'C <b>flac</b>'])

    def test_ticks_go_away_with_the_list(self):
        self.assertEqual(self.said['gone'], ['', 'ACBFDE', None])

    def test_another_quality_and_player(self):
        self.assertEqual(self.said['easier'], ['', 'all', dict(fix=2, unsure=0, good=4, all=6)])
        self.assertEqual(self.said['player'], 1)
        self.assertEqual(self.said['remembered'], [['below', 160], ['player', 'CDJ-3000']])

    def test_playlist_and_empty_list(self):
        self.assertEqual(self.said['playlist'], ['BFD', 'New'])
        self.assertEqual(self.said['empty'], 'No track matches "zzz".')

    def test_search_in_the_rows(self):
        self.assertEqual(self.said['searching'], ['Replace 1, Save list, Stop', '1 of 2 done, 1 found', 'BC', False,
                                                  ['', 'Downloading 45%', 'MP3 320 found ready to replace', '']])
        self.assertEqual(self.said['batch'], ['CB', 'all'])

    def test_a_replaced_track_stays_until_another_list(self):
        self.assertEqual(self.said['replaced'][:3], [True, 'good', 3])
        self.assertEqual(self.said['replaced'][3:], ['Undo', [r'D:\Music\B fake.mp3', False],
                                                     '1 track replaced. In rekordbox, choose Analyze Track for it'])
        self.assertEqual(self.said['left'], 'ACF')

    def test_a_replaced_track_plays_and_shows_the_new_file(self):
        self.assertEqual(self.said['file'], [['D:/Music/new.wav']] + ['D:/Music/new.wav'] * 2)

    def test_open_rekordbox_ends_the_whole_press(self):
        self.assertEqual(self.said['open'], [1, 'Close rekordbox first', False])


class Opening(unittest.TestCase):
    """Which part of the page is there, from the first moment on."""

    def shown(self, path='x', later=None, **status):
        """later: what the app says after a second"""
        status = dict(dict(state='done', total=0, error='', folder='your rekordbox library', stopped=False, results=[], playlists=[]), **status)
        answers = dict(settings={}, players=list(PLAYERS), which_library=dict(path=path, chosen=False), account=dict(name='', share=''), status=status)
        return run(answers, f'''
          const screens = [...first];
          const watch = () => {{ const now = ['start', 'scanning', 'window'].find(id => !$(id).hidden); if (now && now !== screens.at(-1)) screens.push(now); }};
          new MutationObserver(watch).observe(document.body, {{ attributes: true, subtree: true, attributeFilter: ['hidden'] }});
          setTimeout(() => Object.assign(answers.status, {data(later or {})}), 1000);
          setTimeout(() => {{
            const said = {{ screens, note: $('startNote').textContent, started: asked_for.filter(n => ['library', 'scan'].includes(n)).length }};
            document.body.append(Object.assign(el('pre'), {{ id: 'said', textContent: JSON.stringify(said) }}));
          }}, 2000);''')

    def test_the_library_is_there_without_the_start_screen(self):
        said = self.shown(state='scanning', later=dict(state='done', total=1, results=[track('A.mp3')]))
        self.assertEqual((said['screens'], said['started']), (['scanning', 'window'], 0))

    def test_the_start_screen_without_a_library(self):
        self.assertEqual(self.shown(path=None, state='idle', folder='')['screens'], ['start'])

    def test_a_library_that_cannot_be_read(self):
        said = self.shown(error="can't read this")
        self.assertEqual((said['screens'], said['note'], said['started']), (['scanning', 'start'], "can't read this", 0))
