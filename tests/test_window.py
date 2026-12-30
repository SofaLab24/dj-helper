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


def track(name, verdict=app.q.OK, claims='MP3 320', level=320, problems=(), lists=(), size=0):
    r = app.q.result(rf'D:\Music\{name}', verdict, 'Nobody knows')
    r.update(name=name, claims=claims, level=level, looks='~160k', cutoff=16.8, expected=20, problems=list(problems), lists=list(lists), date=5, size=size)
    return r


def data(x):
    return json.dumps(x).replace('<', r'\u003c')


def run(answers, steps):
    """Opens the page with these answers from the app. -> what the steps put into "said"."""
    script = f'''<script>
      const answers = {data(dict(copies=[], **answers))}, calls = [], remembered = [], played = [], drawn = [], asked_for = [];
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
  const buttons = () => ['swap', 'better', 'halt'].map(seen).filter(Boolean).join(', ');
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
  go(whole); look(all[1]); const new_ = () => all.find(r => r.path === 'D:/Music/new.wav'); finding.state = 'done'; answers.finding.state = 'done'; answers.finding.tracks[0] = { ...answers.finding.tracks[0], state: 'replaced', offer: '', path: 'D:/Music/new.wav', new: 'D:/Music/new.wav' };
  const before = names(rows); await actions.replace(); render();     // as when typing in the search
  $('own').children[0].click(); await new Promise(done => setTimeout(done, 400));
  said.file = [played, drawn.at(-1), rows.find(r => r === new_()).box.children[1].title];
  said.replaced = [before === names(rows), new_().now.state, whole.counts.fix, $('offers').textContent, calls.at(-1), seen('said'), cur === new_()];
  answers.replace = 'Close rekordbox first'; answers.finding.tracks = ['C', 'D'].map(n => ({ ...answers.finding.tracks[0], path: all.find(r => r.name[0] === n).path, state: 'found', offer: 'replace' }));
  await follow(); calls.length = 0; go(whole, 'all'); await actions.replace(); said.open = [calls.length, seen('said'), $('swap').disabled];
  said.cut = ['OK', 'FAKE'].map(verdict => { cur = { ...rows[0], verdict, level: verdict === 'OK' ? 320 : 160, claims: 'MP3 320', reason: '', stops: 201.3, seconds: 287.7 }; cur.now = judge(cur); wrongs(); return [...$('wrongs').children].map(p => p.textContent); });
  go(whole, 'fix'); said.left = names(rows); said.remembered = remembered.slice(0, 2);
  document.body.append(Object.assign(el('pre'), { id: 'said', textContent: JSON.stringify(said) }));
'''


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = [track('A gone.mp3', app.q.MISSING, '', 0, lists='1'), track('B fake.mp3', app.q.FAKE, level=160, lists='12'),
                track('C <b>flac</b>.flac', claims='WMA 320', problems=FLAC), track('D maybe.mp3', app.q.CHECK, level=192, lists='2'),
                track('E good.mp3'), track('F small.mp3', claims='MP3 192', level=192, lists='2')]
        lists = [dict(id=i, name=n, full=n, depth=0, folder=False, holds=[i]) for i, n in (('1', 'Friday'), ('2', 'New'))]
        kinds = [track('x.mp3', v, c, level, p) for (v, c), level, p in itertools.product(
            ((app.q.MISSING, ''), (app.q.ERROR, ''), (app.q.FAKE, 'WAV lossless'), (app.q.CHECK, 'MP3 320'), (app.q.OK, 'MP3 192')),
            (0, 160, 320), ([], FLAC, ODD))]
        cls.combos = [(r, below, player) for r in kinds for below in (0, 192, 320) for player in ('', 'CDJ-2000NXS', 'CDJ-3000')]
        cls.combos += [(dict(r, stops=201.3, seconds=287.7), *more) for r, *more in cls.combos if r['verdict'] not in (app.q.MISSING, app.q.ERROR)]
        found = dict(state='found', text='MP3 320', note='', offer='replace', new='D:/new.mp3')
        answers = dict(
            settings=dict(below=320, player=''), players=list(PLAYERS), which_library=dict(path='x', chosen=False), account=dict(name='', share=''),
            status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False, results=rows, playlists=lists),
            find='', replace=[dict(rows[1], away=True, lists=[]), dict(rows[1], path='D:/Music/new.wav', verdict=app.q.OK, level=320, became='Replaced', undo=[['1', '2']])],
            finding=dict(state='working', better=True, new=[], text='', total=2, done=1, found=1, folder='D:/', tracks=[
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

    def test_stops_in_the_middle(self):
        cut = [said for (r, *_), said in zip(self.combos, self.said['sorted']) if r['stops']]
        self.assertGreater(len(cut), 200, 'with every quality, player and other problem')
        self.assertEqual({tuple(said) for said in cut}, {('fix', 'Stops after 3:21', 'should be 4:48')})

    def test_what_the_right_side_says_about_a_cut_off_track(self):
        good, fake = self.said['cut']
        self.assertEqual(good, ["It stops after 3:21, but should be 4:48 long, so the file isn't complete."])
        self.assertEqual((fake[0], len(fake), 'like a 160k file' in fake[1]), (good[0], 2, True))

    def test_the_search_goes_by_the_same_rules(self):
        for (r, below, player), (state, *_) in zip(self.combos, self.said['sorted']):
            self.assertEqual(app.not_good(r, below, player), state != 'good', (r, below, player))

    def test_worst_first(self):
        self.assertEqual(self.said['first'], ['fix', 'ACBF', '4 to fix', [4, 1, 1, 6], 'Find better versions', '4 tracks, 0 MB'])

    def test_ticks(self):
        self.assertEqual([self.said[k] for k in ('one', 'range', 'all', 'none', 'ctrlA')], [['A', '1 picked, 0 MB'], 'ACB', 'ACBF', '', 'CABF'])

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
        self.assertEqual(self.said['searching'], ['Change all playlists, Stop', '1 of 2 done, 1 found', 'BC', False,
                                                  ['', 'Downloading 45%', 'MP3 320 found ready to replace', '']])
        self.assertEqual(self.said['batch'], ['CB', 'all'])

    def test_a_replaced_track_stays_until_another_list(self):
        self.assertEqual(self.said['replaced'][:3], [True, 'good', 3])
        self.assertEqual(self.said['replaced'][3:], ['Undo', [r'D:\Music\B fake.mp3', False, 320, '', None],
                                                     '1 track replaced. In rekordbox, choose Analyze Track for it', True])
        self.assertEqual(self.said['left'], 'ACF')

    def test_a_replaced_track_plays_and_shows_the_new_file(self):
        self.assertEqual(self.said['file'], [['D:/Music/new.wav']] + ['D:/Music/new.wav'] * 2)

    def test_open_rekordbox_ends_the_whole_press(self):
        self.assertEqual(self.said['open'], [1, 'Close rekordbox first', False])


MB = 2 ** 20
SIZES = [0, 1, 40 * 1024, MB // 2, MB - 1, MB, MB + 1, 12 * MB, 1023 * MB, 1024 * MB - 1, 1024 * MB, 1024 * MB + 1, 13.1 * 1024 * MB]
SIZE_STEPS = '''
  const said = {}, top = () => $('takes').textContent, bottom = () => $('size').textContent, tick = r => { pick(r); return bottom(); };
  const named = name => all.find(r => r.name.startsWith(name));
  said.units = SIZES.map(space);
  said.top = [whole, ...playlists].map(p => { go(p, 'all'); return top(); });
  go(whole, 'fix'); said.tab = [top(), bottom()];
  go(whole, 'all'); said.ticked = [tick(named('Both')), tick(named('Friday')), top()];
  $('search').value = 'both'; render(); said.away = [top(), bottom()]; $('search').value = '';
  go(whole, 'all'); said.right = ['Both', 'Gone'].map(name => { look(named(name)); return $('about').textContent; });
  await follow(); go(playlists[1], 'all'); look(named('Both'));
  const now = () => [top(), bottom(), $('about').textContent.includes('50 MB')];
  await swap([named('Both')]); said.replaced = now();
  await swap([named('Both')], true); said.undone = now();
  go(batch); said.batch = [top(), bottom()];
  go(fresh); said.fresh = [top(), bottom()];
  document.body.append(Object.assign(el('pre'), { id: 'said', textContent: JSON.stringify(said) }));
'''


class Sizes(unittest.TestCase):
    """How much space the tracks take: at the top, at the bottom and on the right."""
    @classmethod
    def setUpClass(cls):
        rows = [track('Both.mp3', app.q.FAKE, level=160, lists='23', size=10 * MB), track('Friday.mp3', lists='2', size=20 * MB),
                track('Gone.mp3', app.q.MISSING, '', 0, lists='3'), track('Twice.mp3', lists='4', size=5 * MB), track('TWICE.mp3', lists='4', size=5 * MB)]
        lists = [dict(id=i, name=n, full=n, depth=0, folder=i == '1', holds=list(h))
                 for i, n, h in (('1', 'Gigs', '123'), ('2', 'Friday', '2'), ('3', 'Saturday', '3'), ('4', 'Twice', '4'), ('5', 'Empty', '5'))]
        new = dict(rows[0], path='D:/Music/Both.wav', verdict=app.q.OK, level=320, size=50 * MB, became='Replaced', undo=[['2', '3']])
        answers = dict(
            settings=dict(below=320, player=''), players=list(PLAYERS), which_library=dict(path='x', chosen=False), account=dict(name='', share=''),
            status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False, results=rows, playlists=lists),
            replace=[dict(rows[0], away=True, lists=[]), new], undo=[dict(new, away=True, lists=[]), rows[0]],
            finding=dict(state='done', better=True, new=[], text='', total=1, done=1, found=1, folder='D:/', tracks=[
                dict(path=rows[0]['path'], state='found', text='WAV lossless', note='', offer='replace', new='D:/new.wav')]))
        cls.said = run(answers, f"setTimeout(async () => {{ {SIZE_STEPS.replace('SIZES', data(SIZES))} }}, 300);")

    def test_units(self):
        self.assertEqual(self.said['units'], ['0 MB', '1 KB', '40 KB', '0.5 MB', '1 MB', '1 MB', '1 MB', '12 MB', '1023 MB',
                                              '1.0 GB', '1.0 GB', '1.0 GB', '13.1 GB'])

    def test_a_track_in_two_playlists_counts_once_in_their_folder(self):
        self.assertEqual(self.said['top'][1:4], ['3 tracks, 30 MB', '2 tracks, 30 MB', '2 tracks, 10 MB'])

    def test_a_file_that_the_library_has_twice_counts_once(self):
        self.assertEqual([self.said['top'][i] for i in (0, 4)], ['4 tracks, 35 MB', '1 track, 5 MB'])

    def test_an_empty_playlist(self):
        self.assertEqual(self.said['top'][5], '0 tracks, 0 MB')

    def test_the_top_is_for_the_whole_playlist_and_the_bottom_for_the_list(self):
        self.assertEqual(self.said['tab'], ['4 tracks, 35 MB', '2 tracks, 10 MB'])

    def test_ticked_tracks(self):
        self.assertEqual(self.said['ticked'], ['1 picked, 10 MB', '2 picked, 30 MB', '4 tracks, 35 MB'])
        self.assertEqual(self.said['away'], ['4 tracks, 35 MB', '2 picked, 30 MB, 1 not in view'])

    def test_one_track(self):
        both, gone = self.said['right']
        self.assertIn('. 10 MB. In Friday and Saturday.', both)
        self.assertNotIn('MB', gone)

    def test_replace_and_undo(self):
        self.assertEqual(self.said['replaced'], ['2 tracks, 70 MB', '2 tracks, 70 MB', True])
        self.assertEqual(self.said['undone'], ['2 tracks, 30 MB', '2 tracks, 30 MB: 1 found for all playlists', False])

    def test_better_versions_and_new_tracks(self):
        self.assertEqual(self.said['batch'], ['1 track, 10 MB', '1 track, 10 MB: 1 found'])
        self.assertEqual(self.said['fresh'], ['', ''])


def version(name, seconds=380, people=1, state='', text='', new=''):
    return dict(path=f'new: {name}', name=name, seconds=seconds, kind='WAV', people=people, state=state, text=text, new=new)


# "app" is what the app answers. Changing it and follow() is what happens every second
NEW_STEPS = '''
  const app = answers.finding, said = {}, wait = ms => new Promise(done => setTimeout(done, ms));
  const seen = id => $(id).hidden ? '' : $(id).textContent;
  const buttons = () => ['get', 'swap', 'better', 'halt'].map(seen).filter(Boolean).join(', ');
  const type = text => { $('search').value = text; render(); };
  const parts = () => [...$('rows').children].map(e => [...(e.classList.contains('lead') ? e.children : [e.children[1], e.children[4]])].map(e => e.textContent).filter(Boolean).join(' | '));
  const press = async text => { type(text); answers.finding.new.unshift({ text, state: 'waiting', wait: 14, note: '', worse: 0, kinds: [], versions: [] }); $('more').lastChild.click(); await wait(50); };
  said.before = [seen('more'), fresh.button.hidden];
  type('kolm ninth'); said.typed = [names(rows), $('more').hidden, seen('typed')];
  type('zzz'); said.nothing = [seen('empty'), $('more').hidden]; said.sent = asked_for.includes('look');
  answers.look = 'short'; $('more').lastChild.click(); await wait(20); said.short = [seen('said'), at.name]; $('said').textContent = '';
  answers.look = 'login'; type('kolm ninth'); $('more').lastChild.click(); await wait(20); said.login = [$('login').open, at.name];
  answers.look = ''; app.new = [{ text: 'kolm ninth', state: 'waiting', wait: 14, note: '', worse: 0, kinds: [], versions: [] }];
  $('user').value = $('password').value = 'x'; $('loginForm').onsubmit(new Event('submit')); await wait(50);
  said.after = [$('login').open, at.name, parts(), $('search').value, [...looked]];
  app.new[0].wait = 0; app.new[0].state = 'looking'; await follow(); said.looking = parts();
  Object.assign(app.new[0], { state: 'done', worse: 2, kinds: ['FLAC', 'MP3 192'], versions: VERSIONS }); await follow();
  said.found = [parts(), names(rows), seen('size'), buttons(), $('tabs').hidden, $('list').querySelector('img')];
  click(rows[0]); click(rows[1]); said.picked = [seen('size'), buttons()];
  $('get').click(); await wait(20); said.download = [looked.at(-1), picked.size];
  Object.assign(app.new[0].versions[0], { state: 'downloading', text: 'Downloading 45%' }); app.new[0].versions[1].state = 'waiting'; await follow();
  look(rows[0]); said.downloading = [parts(), seen('news'), $('wrongs').textContent, $('own').childElementCount];
  Object.assign(app.new[0].versions[0], { state: 'found', text: 'WAV lossless', new: 'D:/new.wav' });
  Object.assign(app.new[0].versions[1], { state: 'only fakes', text: '2 not good enough' }); await follow();
  $('own').firstChild.click(); said.done = [parts(), $('own').textContent, played, fresh.button.lastChild.textContent, buttons()];
  pickAll(true); said.ready = seen('get'); pickAll(false);
  await press('next one'); said.next = parts();
  go(whole, 'all'); said.away = [names(rows), $('tabs').hidden, fresh.button.hidden, seen('news'), buttons()]; go(fresh); said.back = parts().length;
  app.new[0].state = 'done'; await follow(); said.nobody = parts()[0];
  Object.assign(app.new[0], { worse: 1, kinds: ['MP3 192'] }); await follow(); said.worse = parts()[0];
  app.new[0].state = 'again'; app.new[0].note = '14:05'; await follow(); said.again = parts()[0];
  $('below').value = '192'; $('below').onchange(); await wait(20); said.enough = looked.at(-1);
  folder = 'D:/Music'; type('kolm'); said.folder = $('more').hidden;
  document.body.append(Object.assign(el('pre'), { id: 'said', textContent: JSON.stringify(said) }));
'''


class NewTracks(unittest.TestCase):
    """The line under the list, and what is behind "New tracks"."""
    @classmethod
    def setUpClass(cls):
        rows = [track('Kolm - Ninth Floor.mp3', app.q.FAKE, level=160, lists='1'), track('Oru - Copper.mp3')]
        lists = [dict(id='1', name='Friday', full='Friday', depth=0, folder=False, holds=['1'])]
        found = [version('Kolm - Ninth Floor (Extended Mix)', 402, 14), version('<img src=x> - Ninth Floor', 0), version('Kolm - Ninth Floor (Live)')]
        answers = dict(settings=dict(below=320, player=''), players=list(PLAYERS), which_library=dict(path='x', chosen=False),
                       account=dict(name='', share=''), log_in='', look='', download='', good_enough=None,
                       status=dict(state='done', total=2, error='', folder='your rekordbox library', stopped=False, results=rows, playlists=lists),
                       finding=dict(state='working', better=False, new=[], text='', total=0, done=0, found=0, folder='D:/', tracks=[]))
        cls.said = run(answers, f'''
          const looked = [], api = window.pywebview.api;
          window.pywebview.api = new Proxy({{}}, {{ get: (_, name) => (...args) => {{ if (['look', 'download', 'good_enough'].includes(name)) looked.push(args); return api[name](...args); }} }});
          const click = r => r.box.querySelector('.tick').click(), names = list => [...list].map(r => r.name[0]).join('');
          setTimeout(async () => {{ {NEW_STEPS.replace('VERSIONS', data(found))} }}, 300);''')

    def test_the_button_is_there_when_something_is_typed(self):
        self.assertEqual(self.said['before'], ['', True])
        self.assertEqual(self.said['typed'], ['K', False, 'Get "kolm ninth" as a new track'])
        self.assertEqual(self.said['nothing'], ['No track matches "zzz".', False])
        self.assertTrue(self.said['folder'], 'not while a folder is open')

    def test_typing_sends_nothing(self):
        self.assertFalse(self.said['sent'])

    def test_too_short(self):
        self.assertEqual(self.said['short'], ['Type at least 3 letters or digits.', 'Whole library'])

    def test_login_first_and_then_it_goes_on(self):
        self.assertEqual(self.said['login'], [True, 'Whole library'])
        self.assertEqual(self.said['after'], [False, 'New tracks', ['kolm ninth | Starts in 14 seconds. Soulseek blocks people who search too quickly.'], '',
                                              [['zzz', 320, '']] + [['kolm ninth', 320, '']] * 2])
        self.assertEqual(self.said['looking'], ['kolm ninth | Searching. This takes 12 seconds.'])

    def test_versions(self):
        self.assertEqual(self.said['found'], [
            ['kolm ninth | You already have Kolm - Ninth Floor (Friday) | 2 more versions are only there as FLAC and MP3 192.',
             'Kolm - Ninth Floor (Extended Mix)', '<img src=x> - Ninth Floor', 'Kolm - Ninth Floor (Live)'],
            'K<K', 'Tick the versions you want', 'Stop', True, None])

    def test_download_only_what_is_ticked(self):
        self.assertEqual(self.said['picked'], ['2 picked', 'Download 2, Stop'])
        self.assertEqual(self.said['download'], [[['new: Kolm - Ninth Floor (Extended Mix)', 'new: <img src=x> - Ninth Floor'], 320, ''], 0])
        self.assertEqual(self.said['ready'], 'Download 2', 'not the one that is here')

    def test_progress(self):
        rows, news, text, buttons = self.said['downloading']
        self.assertEqual(rows[1:], ['Kolm - Ninth Floor (Extended Mix) | Downloading 45%', '<img src=x> - Ninth Floor | Waiting', 'Kolm - Ninth Floor (Live)'])
        self.assertEqual((news, buttons), ('2 to go, 0 downloaded', 0))
        self.assertIn('Downloading 45%', text)

    def test_play_what_is_here(self):
        rows, buttons, played, count, bottom = self.said['done']
        self.assertEqual(rows[1:3], ['Kolm - Ninth Floor (Extended Mix) | WAV is herepassed the check', '<img src=x> - Ninth Floor | Only fakes2 tried'])
        self.assertEqual((buttons, played, count, bottom), ('PlayShow in folder', ['D:/new.wav'], '1 new', 'Stop'), 'and no Replace')

    def test_the_next_search_goes_on_top(self):
        self.assertEqual([row.split(' | ')[0] for row in self.said['next']],
                         ['next one', 'kolm ninth', 'Kolm - Ninth Floor (Extended Mix)', '<img src=x> - Ninth Floor'], 'what was not taken is gone')

    def test_going_away_and_back(self):
        self.assertEqual(self.said['away'], ['KO', False, False, 'Searching', 'Find better versions, Stop'])
        self.assertEqual(self.said['back'], 4)

    def test_nothing_good(self):
        self.assertIn('Nobody has it right now', self.said['nobody'])
        self.assertEqual(self.said['worse'], "next one | People only have it as MP3 192. If that's good enough, change the sentence at the top.")
        self.assertEqual(self.said['again'], 'next one | Already searched for today. It can search again after 14:05.')

    def test_another_quality_is_passed_on(self):
        self.assertEqual(self.said['enough'], [192, ''])


# "make" is what the app says about the copy that is being made
COPY_STEPS = '''
  const said = {}, wait = ms => new Promise(done => setTimeout(done, ms)), make = answers.copying;
  const seen = id => $(id).hidden ? '' : $(id).textContent;
  const buttons = () => ['swap', 'better', 'copy', 'halt'].map(seen).filter(Boolean).join(', ');
  const kinds = () => [...$('kinds').children].map(b => b.textContent);
  const list = () => [...$('piles').children].map(e => [...e.querySelectorAll('h2, p, .name, small, button')].map(e => e.textContent));
  const key = key => document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
  said.where = [whole, ...playlists].map(p => { go(p, 'all'); return !$('copy').hidden; });
  go(playlists[1], 'fix'); said.start = [buttons(), stash.button.hidden];
  pick(rows[0]); $('copy').click(); await wait(20);
  said.kinds = [seen('size'), seen('news'), kinds(), buttons(), $('kinds').hidden, document.activeElement.textContent, asks.at(-1)];
  key('Escape'); said.back = [$('kinds').hidden, buttons(), document.activeElement.id, picked.size];
  answers.copy_choices = 'Not checked'; $('copy').click(); await wait(20); said.not = [seen('said'), $('kinds').hidden];
  answers.copy_choices = CHOICES; $('copy').click(); await wait(20); go(playlists[2], 'all'); said.left = $('kinds').hidden; go(playlists[1], 'all');
  $('player').value = 'CDJ-2000'; $('player').onchange(); $('copy').click(); await wait(20); $('player').value = ''; $('player').onchange(); said.other = $('kinds').hidden;
  answers.copy = { need: 3 * 2 ** 30, free: 2 ** 30 }; $('copy').click(); await wait(20); $('kinds').firstChild.click(); await wait(20); said.full = [seen('said'), buttons()];
  $('said').textContent = ''; answers.copy = ''; $('copy').click(); await wait(20); $('kinds').firstChild.click(); await wait(50);
  said.converting = [asks.at(-1), seen('news'), buttons(), stash.button.hidden];
  finding = { state: 'working', better: true, total: 2, done: 1, found: 1, tracks: [] }; bar(); said.both = [seen('news'), buttons()];
  $('halt').click(); await wait(20); said.stopping = [asked_for.includes('stop_copying'), asked_for.includes('stop_finding')];
  make.state = 'stopped'; finding = { state: 'idle' }; await wait(700); said.stopped = [seen('said'), at.name, buttons()];
  make.state = 'working'; $('copy').click(); await wait(20); $('kinds').firstChild.click(); await wait(50);
  make.state = 'done'; await wait(700); said.jump = at.name;
  go(playlists[1], 'fix'); make.state = 'working'; $('copy').click(); await wait(20); $('kinds').firstChild.click(); await wait(50); pick(rows[0]);
  Object.assign(make, { state: 'done', lost: { broken: ['<b>x</b>.flac'], cut: ['y.wav'] } }); answers.copies = COPIES; await wait(700);
  said.busy = [at.name, picked.size, seen('said')]; go(playlists[2]); $('said').textContent = ''; go(stash);
  said.ready = [at.name, list(), $('takes').textContent, seen('size'), buttons(), stash.button.textContent, $('tabs').hidden, $('search').hidden, $('piles').querySelector('b b')];
  go(whole); said.away = [$('piles').hidden, $('search').hidden, stash.button.hidden]; go(stash); said.again = list()[0];
  const press = n => $('piles').lastChild.querySelectorAll('button')[n].click();
  press(0); said.show = asks.at(-1);
  answers.delete_copy = { original: ['a.mp3'], used: ['b.mp3'] }; press(1); await wait(50); said.partly = list()[0];
  answers.delete_copy = {}; answers.copies = []; press(1); await wait(50); said.deleted = [asks.at(-1), list(), stash.button.hidden, at.name + $('takes').textContent + seen('size')];
  await follow(); said.stays = list()[0].length; go(whole); go(stash); said.gone = list();
  document.body.append(Object.assign(el('pre'), { id: 'said', textContent: JSON.stringify(said) }));
'''


class Copies(unittest.TestCase):
    """The button at the bottom, and what is behind "Copies"."""
    @classmethod
    def setUpClass(cls):
        rows = [track('A.flac', app.q.FAKE, 'FLAC lossless', 160, FLAC, '2', 10 * MB), track('B.mp3', lists='23'), track('C.wav', app.q.MISSING, '', 0, lists='3'),
                track('D.wav', claims='WAV lossless', lists='4', problems=[]), track('E.mp3', problems=ODD, lists='5')]
        lists = [dict(id=i, name=n, full=n, depth=0, folder=i == '1', holds=list(h))
                 for i, n, h in (('1', 'Gigs', '123'), ('2', 'Friday', '2'), ('3', 'Only MP3', '3'), ('4', 'WAV', '4'), ('5', 'Odd', '5'))]
        choices = [dict(kind='MP3 320', size=264 * MB), dict(kind='CDJ-2000', size=1115 * MB)]
        copies = [dict(folder='Friday (MP3 320)', when=1772000000, tracks=12, size=100 * MB, state=''), dict(folder='<i>Old</i>', when=5, tracks=1, size=20 * MB, state='unfinished')]
        answers = dict(
            settings=dict(below=320, player=''), players=list(PLAYERS), which_library=dict(path='x', chosen=False), account=dict(name='', share=''), copy_choices=choices,
            copying=dict(state='working', folder='Friday (MP3 320)', file=r'D:\DJ Helper\Friday (MP3 320).m3u8', done=3, total=12, text='', lost={}),
            status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False, results=rows, playlists=lists),
            finding=dict(state='idle', better=True, new=[], text='', total=0, done=0, found=0, folder='D:/', tracks=[]))
        steps = COPY_STEPS.replace('CHOICES', data(choices)).replace('COPIES', data(copies))
        cls.said = run(answers, f'''
          const asks = [], api = window.pywebview.api;
          window.pywebview.api = new Proxy({{}}, {{ get: (_, name) => (...args) => {{ if (/cop/.test(name) && args.length) asks.push([name, ...args]); return api[name](...args); }} }});
          setTimeout(async () => {{ {steps} }}, 300);''')

    def test_the_button_is_only_there_for_a_playlist_that_has_something_to_convert(self):
        self.assertEqual(self.said['where'], [False, False, True, False, True, True])
        self.assertEqual(self.said['start'], ['Find better versions, Make a copy', True])

    def test_the_kinds_are_in_the_same_bar(self):
        self.assertEqual(self.said['kinds'], ['A copy of all 2 tracks for one export, not only the ticked ones', 'Your own tracks stay as they are',
                                              ['Small, as MP3 320: 264 MB', 'For the CDJ-2000: 1.1 GB', 'Back'], '', False, 'Small, as MP3 320: 264 MB', ['copy_choices', '2', '']])

    def test_the_way_back(self):
        self.assertEqual(self.said['back'], [True, 'Find better versions, Make a copy', 'copy', 1])
        self.assertEqual((self.said['left'], self.said['other']), (True, True), 'another playlist or player')

    def test_why_it_does_not_start(self):
        self.assertEqual(self.said['not'], ['Not checked', True])
        self.assertEqual(self.said['full'], ['Not enough space. The copy needs 3.0 GB, and the drive with your Downloads has 1.0 GB left.', 'Find better versions, Make a copy'])

    def test_progress_and_stop(self):
        self.assertEqual(self.said['converting'], [['copy', '2', 'MP3 320', ''], 'Converting 3 of 12', 'Find better versions, Stop', True])
        self.assertEqual(self.said['both'], ['Converting 3 of 12', 'Stop'])
        self.assertEqual(self.said['stopping'], [True, False], 'the search on Soulseek goes on')
        self.assertEqual(self.said['stopped'], ['Stopped. What was converted is deleted again', 'Friday', 'Find better versions, Make a copy'])

    def test_what_to_do_when_it_is_ready(self):
        name, (lead, first, second), *rest = self.said['ready']
        self.assertEqual((name, rest), ('Copies', ['2 copies, 120 MB', '2 copies, 120 MB', '', 'Copies120 MB', True, True, None]))
        self.assertEqual(lead, ['Friday (MP3 320) is ready', 'In rekordbox, choose File > Import > Import Playlist and open this file:', r'D:\DJ Helper\Friday (MP3 320).m3u8',
                                'Then export the playlist to your USB stick as usual. After that, press Delete here.',
                                "These couldn't be converted, so the copy has the original:", '<b>x</b>.flac', 'Your files of these stop in the middle, so the copy does too:', 'y.wav'])
        self.assertEqual(first, ['Friday (MP3 320)', '25 Feb 2026, 12 tracks converted, 100 MB', 'Show in folder', 'Delete'])
        self.assertEqual(second[:2], ['<i>Old</i>', "Isn't finished. Make it again from the playlist, or delete it"])

    def test_it_only_goes_there_by_itself_when_nothing_is_ticked(self):
        self.assertEqual(self.said['jump'], 'Copies')
        self.assertEqual(self.said['busy'], ['Friday', 1, 'Friday (MP3 320) is ready. Click Copies on the left'])

    def test_going_away_and_back(self):
        self.assertEqual(self.said['away'], [True, False, False])
        self.assertIn('To use a copy', self.said['again'][0])
        self.assertEqual(self.said['show'], ['show_copy', '<i>Old</i>'])

    def test_deleting(self):
        self.assertEqual([self.said['partly'][i] for i in (0, 2, 4)], ['<i>Old</i> is only partly deleted', 'a.mp3', 'b.mp3'])
        call, (lead, *others), hidden, name = self.said['deleted']
        self.assertEqual((call, others, hidden, name), (['delete_copy', '<i>Old</i>'], [], True, 'Copies'))
        self.assertEqual((lead[0], len(lead), self.said['stays']), ('<i>Old</i> is deleted', 5, 5), 'and it stays there')
        self.assertIn('Delete the playlist <i>Old</i>', lead[2])
        self.assertIn('Display All Missing Files', lead[4])
        self.assertEqual(self.said['gone'], [['There are no copies.']])


# "changed" is what the app answers to the button
CONVERT_STEPS = '''
  const said = {}, wait = ms => new Promise(done => setTimeout(done, ms));
  const buttons = () => ['swap', 'better', 'copy', 'halt'].filter(id => !$(id).hidden).map(id => $(id).textContent);
  const list = () => rows.map(r => `${r.name} | ${r.box.children[3].firstChild.textContent} | ${[...r.box.lastChild.children].map(e => e.textContent).filter(Boolean).join(', ')}`);
  const right = () => [$('new').hidden ? '' : $('becomes').textContent, $('news2').textContent, [...$('offers').children].map(b => b.textContent)];
  const track = name => { const r = rows.find(r => r.name === name); look(r); return r; }, change = $('swap');
  said.same = COMBOS.map(([r, b, p]) => { below = b; player = p; return onlyRefused(r); }); below = 320; player = 'CDJ-2000';
  said.places = [whole, ...playlists].map(p => { go(p, 'fix'); return [change.hidden ? '' : change.textContent, $('size').textContent]; });
  go(playlists[1], 'fix'); said.before = [list(), buttons(), $('list').classList.contains('finds')];
  track('Song.wav'); said.right = right();
  answers.replace = [{ ...all.find(r => r.name === 'Song.wav'), box: null, homes: null, hunt: null, now: null, kept: null, note: 'Has 2 cues, and they stay with the old track', offer: 'anyway' }];
  pick(cur); said.ticked = change.textContent; await actions.replace(); said.cues = [list(), right(), $('said').textContent, buttons()];
  answers.replace = CHANGED; const r = cur; await swap([r]);
  said.sent = calls.at(-1); said.changed = [list(), right(), names([...picked]), playlists.map(p => p.counts.fix), whole.counts.all, cur.path];
  go(playlists[2], 'fix'); said.other = [list(), playlists[2].counts]; go(whole, 'all'); said.whole = [list().length, $('takes').textContent];
  go(playlists[1], 'all'); track('Song.aiff'); said.undo = right()[2]; go(playlists[2], 'all'); go(playlists[1], 'all'); track('Song.aiff');
  answers.undo = BACK; await swap([cur], true); said.undone = [list(), undone.at(-1), cur.path, whole.counts.all];
  answers.finding = { state: 'working', better: false, total: 0, done: 0, found: 0, tracks: [], new: [] }; await follow(); said.busy = buttons();
  answers.finding = { state: 'idle' }; finding = { state: 'idle' };
  choose('player', 'CDJ-3000'); said.another = list(); choose('player', 'CDJ-2000');
  go(whole, 'all'); await actions.better(); said.looked = looked.at(-1);
  const bad = all.find(r => r.name === 'Bad.mp3'), song = all.find(r => r.name === 'Song.wav');
  bad.hunt = { state: 'found', offer: 'replace', text: 'MP3 320', note: '' }; said.both = [whole, playlists[1]].map(p => { go(p, 'fix'); return $('size').textContent; }); bad.hunt = null;
  Object.assign(song, { note: "It can't be converted, so nothing was changed", offer: '', broken: true }); go(playlists[1], 'fix'); paint(song); track('Song.wav');
  said.broken = [list(), right()]; await actions.better(); said.broken.push(looked.at(-1)); Object.assign(song, { note: '', offer: 'replace', broken: false }); go(whole, 'all');
  folder = 'D:/Music'; for (const r of all) paint(r); render(); said.folder = [list(), buttons()];
  document.body.append(Object.assign(el('pre'), { id: 'said', textContent: JSON.stringify(said) }));
'''


class Converting(unittest.TestCase):
    """A good track that the player doesn't take, in one playlist or in all of them."""
    @classmethod
    def setUpClass(cls):
        bits = problems('WAV', 'wav', 96000, 24)
        song = track('Song.wav', claims='WAV lossless', problems=bits, lists='23', size=30 * MB)
        rows = [song, track('Bad.mp3', app.q.FAKE, level=160, lists='2'), track('Good.mp3', lists='23')]
        lists = [dict(id=i, name=n, full=n, depth=0, folder=i == '1', holds=list(h)) for i, n, h in (('1', 'Gigs', '123'), ('2', 'Friday', '2'), ('3', 'Saturday', '3'))]
        new = dict(track('Song.aiff', claims='AIFF lossless', lists='2', size=20 * MB), became='Converted', undo=[['2']])
        cls.combos = [(track('x', v, c, level, p), below, player) for v, c, level, p, below, player in itertools.product(
            (app.q.OK, app.q.FAKE, app.q.CHECK, app.q.ERROR, app.q.MISSING), ('WAV lossless', 'OGG 320'), (0, 192, 320), ([], FLAC, ODD, bits), (0, 192, 320), ('', 'CDJ-2000', 'CDJ-3000'))]
        cls.combos += [(dict(r, stops=5), *more) for r, *more in cls.combos]
        answers = dict(
            settings=dict(below=320, player='CDJ-2000'), players=list(PLAYERS), which_library=dict(path='x', chosen=False), account=dict(name='', share=''),
            status=dict(state='done', total=len(rows), error='', folder='your rekordbox library', stopped=False, results=rows, playlists=lists), find='', finding=dict(state='idle'))
        steps = (CONVERT_STEPS.replace('COMBOS', data(cls.combos)).replace('CHANGED', data([dict(song, lists=['3'], note='', offer='replace'), new]))
                 .replace('BACK', data([dict(new, lists=[], away=True), song])))
        cls.said = run(answers, f'''
          const undone = [], looked = [], api = window.pywebview.api, names = list => [...list].map(r => r.name).join(', ');
          const choose = (id, value) => {{ $(id).value = value; $(id).onchange(); }};
          window.pywebview.api = new Proxy({{}}, {{ get: (_, name) => (...args) => {{ if (name === 'undo') undone.push(args); if (name === 'find') looked.push(args); return api[name](...args); }} }});
          setTimeout(async () => {{ {steps} }}, 300);''')

    def test_the_same_rule_as_the_search(self):
        for (r, below, player), said in zip(self.combos, self.said['same']):
            self.assertEqual(app.to_convert(r, below, player), said, (r, below, player))
        self.assertIn(True, self.said['same'])

    def test_what_the_button_changes(self):
        self.assertEqual([name for name, _ in self.said['places']], ['Change all playlists', 'Change these playlists', 'Change this playlist', 'Change this playlist'])
        self.assertEqual(self.said['places'][2][1], '2 tracks, 30 MB: 1 to convert')
        self.assertEqual(self.said['ticked'], 'Change 1 track')

    def test_better_versions_say_that_they_go_everywhere(self):
        self.assertEqual(self.said['both'], [f'{n} tracks, 30 MB: 1 found{more}' for n, more in ((2, ', 1 to convert'), (2, ' for all playlists, 1 to convert here'))])

    def test_a_file_that_cannot_be_converted_is_looked_for(self):
        rows, right, looked = self.said['broken']
        self.assertEqual((rows[0], right), ("Song.wav | Won't play | Not converted, It can't be converted", ['Not converted', "It can't be converted, so nothing was changed.Press Find better versions to look for another file.", []]))
        self.assertIn('Song.wav', looked[0][0])

    def test_before(self):
        self.assertEqual(self.said['before'], [["Song.wav | Won't play | Convert to AIFF", 'Bad.mp3 | Sounds like 160k | '],
                                               ['Change this playlist', 'Find better versions', 'Make a copy'], True])
        self.assertEqual(self.said['right'], ['Convert to AIFF', 'As AIFF it plays there and sounds the same.It only changes in Friday. Close rekordbox first.', ['Replace']])

    def test_cues(self):
        rows, right, text, buttons = self.said['cues']
        self.assertEqual((rows[0], right[0], right[2], text), ("Song.wav | Won't play | Not converted, Has 2 cues", 'Not converted', ['Replace anyway'], '0 tracks replaced. 1 needs a look: click the row to see why'))
        self.assertNotIn('Change this playlist', buttons)

    def test_the_new_one_is_in_its_place_and_the_old_one_in_the_other_playlist(self):
        self.assertEqual(self.said['sent'], [r'D:\Music\Song.wav', True, 320, 'CDJ-2000', ['2']])
        rows, right, picked, counts, all_, cur = self.said['changed']
        self.assertEqual((rows[0], right[0], right[2]), ('Song.aiff | AIFF | Converted, AIFF', 'Converted', ['Undo']))
        self.assertEqual((picked, counts, all_, cur), ('Song.aiff', [2, 1, 1], 4, r'D:\Music\Song.aiff'))
        self.assertEqual(self.said['other'], [["Song.wav | Won't play | Convert to AIFF"], dict(fix=1, unsure=0, good=1, all=2)])
        self.assertEqual(self.said['whole'], [4, '4 tracks, 50 MB'])

    def test_undo(self):
        rows, sent, cur, count = self.said['undone']
        self.assertEqual((self.said['undo'], sent, cur, count), (['Undo'], [r'D:\Music\Song.aiff', ['2']], r'D:\Music\Song.wav', 3))
        self.assertIn("Song.wav | Won't play | Convert to AIFF", rows)

    def test_three_buttons_at_most(self):
        self.assertEqual(self.said['busy'], ['Change this playlist', 'Find better versions', 'Stop'])

    def test_a_player_that_takes_it(self):
        self.assertIn('Song.wav | WAV | ', self.said['another'])

    def test_a_folder_only_says_what_is_wrong(self):
        self.assertEqual(self.said['folder'][1], ['Find better versions'])
        self.assertIn("Song.wav | Won't play | ", self.said['folder'][0])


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
