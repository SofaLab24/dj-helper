"""python -m unittest - the tracks in the middle and the one on the right, the keyboard, the check and the start."""
import unittest

from tests.window.world import CHECK, FAKE, MISSING, OK, Page, checked, few, playlists, some, track

rows = [track('A gone.mp3', MISSING, '', 0, lists='12', seconds=0, kbps=0), track('B fake.mp3', FAKE, level=160, lists='12', size=3 * 2 ** 20),
        track('C <b>flac</b>.flac', claims='FLAC lossless', kbps=900), track('D maybe.mp3', CHECK, level=192, lists='2', size=2 ** 20),
        track('E good.mp3', lists='1', size=2 ** 20), track('L low.mp3', claims='MP3 192', level=192, kbps=192, lists='2'),
        track('S stops.mp3', stops=201.3, seconds=287.7), track('W fake.wav', FAKE, 'WAV lossless', kbps=1411), track('X real.wav', claims='WAV lossless', kbps=1411)]
rows[0], rows[4] = rows[4], rows[0]       # so that the order of the playlist isn't the alphabet
lists = playlists(rows, ('0', 'Gigs', 0, '12'), ('1', 'Friday', 1, ''), ('2', 'New', 1, ''), ('3', 'Empty', 0, ''), ('4', '<i>Odd</i>', 0, ''))
many = [track(f'{i:04} track.mp3', FAKE if i % 9 == 0 else OK, lists='1') for i in range(1300)]
LIST = r'''
  said.first = [text('title'), text('about'), names(), kinds(), $('window').hidden];
  said.marks = Object.fromEntries(all.map(r => { const c = r.box.children; return [r.name[0], [c[1].firstChild.className, c[4].firstChild?.className.trim() ?? '', c[5].textContent, c[6].textContent, c[6].classList.contains('fake'), c[1].firstChild.title]]; }));
  const paints = Object.fromEntries(['good', 'bad', 'ear', 'text', 'off'].map(c => { const e = document.body.appendChild(el('p')); e.style.color = `var(--${c})`; const rgb = getComputedStyle(e).color; e.remove(); return [rgb, c]; }));
  said.colours = ['B', 'W', 'E', 'X'].map(n => [...row(n).box.children[4].querySelectorAll('i')].map(i => paints[getComputedStyle(i).backgroundColor]).join(' '));
  said.left = [whole, ...playlists].map(p => [p.name, p.button.lastChild.textContent]);
  const head = i => $('head').children[i].querySelector('button').click();
  const sign = () => { const b = $('head').children[1].firstChild; return [b.title, b.querySelectorAll('.st').length, b.querySelector('use')?.getAttribute('href') || getComputedStyle(b, '::after').content.trim(), b.parentNode.getAttribute('aria-sort')]; };
  said.signs = [sign()];
  said.sorted = [2, 2, 3, 4, 4, 5, 6, 1].map(i => { head(i); return names(); }); said.signs.push(sign()); head(1); said.signs.push(sign()); sort = ''; dir = 1; render();
  list('Friday').click(); said.playlist = [text('title'), text('about'), names(), kinds()];
  said.thrice = [2, 2, 2].map(i => { head(i); return [names(), $('head').querySelectorAll('.on').length]; });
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
  const mouse = name => { const { box } = row(name); box.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); box.focus(); box.click(); return $('draw').hidden ? 'closed' : $('draw').querySelector('h2').textContent; };
  said.mouse = ['B', 'E', 'B', 'B', 'B', 'E'].map(mouse); shut();
  row('S').box.click(); said.cut = $('draw').querySelector('.say').textContent; row('W').box.click(); said.lossless = $('draw').querySelector('.say').textContent;
  row('D').box.click(); said.why = $('draw').textContent.includes('Nobody knows'); row('A').box.click(); said.gone = [...$('draw').querySelectorAll('.say, button')].map(e => e.textContent); shut();
  $('settings').click(); said.settings = [...$('panel').querySelectorAll('p, button')].map(e => e.textContent.replace(/\d+:\d+/, 'now'));
  key('Escape'); said.closed = [$('panel').hidden, document.activeElement.id];
'''
MANY = '''
  list('Friday').click(); const t = performance.now(); type('search', '7'); type('search', ''); press('Fake 145'); press('All 1300'); $('head').children[3].firstChild.click(); $('rows').offsetHeight;
  said.time = performance.now() - t; said.rows = $('rows').children.length
'''


class List(Page):
    pages = dict(list=(LIST, dict(status=checked(rows, lists))),
                 many=(MANY, dict(status=checked(many, playlists(many, ('1', 'Friday', 0, ''))))))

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

    def test_the_heading_above_the_marks_looks_like_sorting_and_not_like_a_mark(self):
        self.says('list', signs=[['Good or fake', 0, '#i-sort', None], ['Good or fake', 0, '" ↑"', 'ascending'], ['Good or fake', 0, '" ↓"', 'descending']])

    def test_the_third_press_on_a_heading_brings_back_the_order_of_the_playlist(self):
        self.says('list', thrice=[['ABE', 1], ['EBA', 1], ['EBA', 0]])

    def test_the_chips(self):
        self.says('list', fake=['BSW', True, 'Save list', '1'], unsure=['D', '', 'GoodFake'], broken=['A', True], quiet=['0', '', False],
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
        self.says('list', again=True, mouse=['B fake', 'E good', 'B fake', 'closed', 'B fake', 'E good'], cut='Stops at 3:21, should be 4:48', lossless='Says lossless, sounds like 320', why=True, gone=['', '!The file is gone', 'Upgrade'])

    def test_settings(self):
        self.says('list', settings=['rekordbox library. Checked at now', 'Look again', 'Another library', 'Check a folder', 'Soulseek: me'], closed=[True, 'settings'])

    def test_1300_tracks(self):
        self.assertEqual(self.said['many']['rows'], 1300)
        self.assertLess(self.said['many']['time'], 1500)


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


class Keyboard(Page):
    pages = dict(keys=(KEYS, dict(status=checked(rows, lists))))

    def test_through_the_list(self):
        self.says('keys', down=['B', True], enter=['A', True], along='B fake', space=[['play', r'D:\Music\B fake.mp3']], search='search', out=True)

    def test_escape_closes_what_is_on_top(self):
        self.says('keys', top=[True, False], next=[True, True], new='new', back=[True, 'toNew'])

    def test_one_stop_for_the_whole_list(self):
        self.says('keys', tabs=1, inside=True, nameless=0)

    def test_playlists_with_the_keyboard(self):
        self.says('keys', playlist='Friday', up='Gigs1')


folder = [{k: v for k, v in dict(track('B fake.mp3', FAKE, level=160), folder='House').items() if k != 'lists'}]
FOLDER = r'''
  said.first = [text('title'), text('toNew'), $('lists').textContent, shown($('find'))];
  press('Fake 1'); said.words = [last('B'), text('head').includes('Download it')];
  answers.getting_ready = { state: 'done', text: '', playlist: null, login: false, tracks: [{ path: all[0].path, do: 'find', state: 'ready', text: '', ask: '', new: 'D:\\DJ\\b.wav' }] };
  press('Download', row('B').box); await wait(); said.there = last('B'); press('Show the file', row('B').box); said.calls = take();
  type('search', 'x'); said.more = text('more'); type('search', '');
  $('settings').click(); said.settings = [...$('panel').querySelectorAll('button')].map(b => b.textContent);
'''
CHECKING = '''
  await wait(400); said.now = [text('title'), text('about'), text('halt'), text('toNew'), names(), $('line').firstChild.style.width]; press('Stop'); said.calls = take(); const first = row('B').box;
  answers.status.results.push(answers.more); await wait(400); said.more = [names(), first === row('B').box]; answers.status.state = 'done'; answers.status.stopped = true; await wait(400); said.done = [text('about'), text('halt'), text('toNew')]
'''
ANOTHER = '''
  await wait(400); const real = pywebview.api; let late, asked = 0;
  pywebview.api = new Proxy(real, { get: (_, name) => name === 'status' ? () => new Promise(done => late = done) : real[name] }); await wait(400);
  const old = { ...answers.status, results: [answers.more] }; said.before = [names(), Boolean(late)];
  pywebview.api = new Proxy(real, { get: (_, name) => { if (name === 'status') asked++; return real[name]; } });
  answers.status = answers.house; $('settings').click(); press('Check a folder'); await wait(); late(old); await wait(1000);
  said.after = [text('title'), names(), all.length]; asked = 0; await wait(1000); said.asked = asked
'''


class CheckAndStart(Page):
    pages = dict(
        folder=(FOLDER, dict(status=checked(folder, folder=r'D:\Music\House'))),
        checking=(CHECKING, dict(status=checked(some[:2], few, state='scanning', total=8), more=some[3])),
        another=(ANOTHER, dict(status=checked(some[:2], few, state='scanning', total=8), more=some[3], choose=True,
                               house=checked([track('E.mp3'), track('F.mp3')], folder=r'D:\Music\House', state='scanning', total=8))),
        start=("said.start = [$('start').hidden, $('start').innerText.toUpperCase()]", dict(which_library=dict(path='', chosen=False), status=checked([], state='idle', folder=''))),
        broken=("said.start = [$('start').hidden, $('note').textContent]", dict(status=checked([], error='The library cannot be read'))))

    def test_a_folder(self):
        self.says('folder', first=['House', '', 'House1', False], words=['Download', True], there='Show the file', more='',
                  calls=[['upgrade', [r'D:\Music\B fake.mp3'], None], ['reveal', r'D:\DJ\b.wav']],
                  settings=['Look again', 'My rekordbox library', 'Another library', 'Check another folder', 'Soulseek: me'])

    def test_a_check(self):
        self.says('checking', now=['All tracks', '2 of 8 tracks checked', 'Stop', '', 'BC', '25%'], calls=[['cancel']], more=['BCE', True],
                  done=['3 tracks, 0 MB. 3 of 8 checked', '', 'Find new tracks'])

    def test_another_folder_during_a_check(self):
        self.says('another', before=['BC', True], after=['House', 'EF', 2])
        self.assertIn(self.said['another']['asked'], (3, 4))     # one every 300 ms, and not two next to each other

    def test_the_start(self):
        hidden, text = self.said['start']['start']
        self.assertFalse(hidden)
        self.assertIn('CHECK A FOLDER', text)
        self.assertIn('FIND MY REKORDBOX LIBRARY', text)
        self.assertNotIn('MY REKORDBOX LIBRARY\n', text.replace('FIND MY', ''))
        self.says('broken', start=[False, 'The library cannot be read'])


if __name__ == '__main__':
    unittest.main()
