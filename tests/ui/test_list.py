"""python -m unittest - the tracks in the middle and the one on the right, the keyboard, the check and the start."""
import unittest

from tests.ui.world import CHECK, FAKE, MISSING, OK, SIZES, Page, checked, chips, few, playlists, some, track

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
  said.left = [whole, ...playlists].map(p => [p.name, numbers_(p.button)]);
  const head = i => $('head').children[i].querySelector('button').click();
  const sign = () => { const b = $('head').children[1].firstChild; return [b.title, b.querySelectorAll('.st').length, b.querySelector('use')?.getAttribute('href') || getComputedStyle(b, '::after').content.trim(), b.parentNode.getAttribute('aria-sort')]; };
  said.signs = [sign()];
  said.sorted = [2, 2, 3, 4, 4, 5, 6, 1].map(i => { head(i); return names(); }); said.signs.push(sign()); head(1); said.signs.push(sign()); sort = ''; dir = 1; render();
  list('Friday').click(); said.playlist = [text('title'), text('about'), names(), kinds()];
  said.thrice = [2, 2, 2].map(i => { head(i); return [names(), $('head').querySelectorAll('.on').length]; });
  list('Gigs').click(); said.folder = [names(), text('about')];
  list('Empty').click(); said.empty = [text('empty'), kinds(), names()];
  list('All tracks').click(); press('Fake 3'); said.fake = [names(), getComputedStyle(row('B').box.querySelector('.shy')).opacity];
  press('Not sure 1'); said.unsure = [names(), last('D')];
  press('Broken 1'); said.broken = names();
  press('All 9'); said.quiet = [getComputedStyle(row('B').box.querySelector('.shy')).opacity, last('E')];
  type('search', 'GOOD e'); said.search = [names(), text('more')];
  type('search', 'zzz'); said.none = [text('empty'), text('more')]; type('search', '');
  type('find', 'gigs'); said.find = playlists.filter(p => !p.button.hidden).map(p => p.name);
  type('find', 'friday'); said.around = playlists.filter(p => !p.button.hidden).map(p => p.name);
  type('find', 'nope'); said.nowhere = $('lists').textContent.includes('No playlist called “nope”'); type('find', '');
  said.tags = [document.querySelectorAll('#rows b, #rows img').length, row('C').box.children[2].textContent, list('<i>Odd</i>').textContent];
  row('B').box.click(); await wait(); said.right = [...$('draw').querySelectorAll('h2, h3, .say, .facts span, .file b, .file span.sm, p, button')].map(e => e.textContent);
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
        self.says('list', first=['All tracks', '9 tracks, 5 MB', 'ABCDELSWX', chips('All 9', 'Fake 3', 'Not sure 1', 'Below 320 1', 'Broken 1', '320 1', 'Lossless 2'), False],
                  left=[['All tracks', '3 1'], ['Gigs', '1 1'], ['Friday', '1'], ['New', '1 1'], ['Empty', ''], ['<i>Odd</i>', '']])

    def test_a_playlist_has_the_order_of_rekordbox(self):
        self.says('list', playlist=['Friday', '3 tracks, 4 MB', 'EBA', chips('All 3', 'Fake 1', 'Broken 1', '320 1')], folder=['ABDEL', '5 tracks, 5 MB'],
                  empty=['No tracks here', chips(), ''])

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
        self.says('list', fake=['BSW', '1'], unsure=['D', 'GoodFake'], broken='A', quiet=['0', 'Upgrade'])

    def test_both_searches(self):
        self.says('list', search=['E', 'Find “GOOD e” as a new track'], none=['No track called “zzz”', 'Find “zzz” as a new track'],
                  find=['Gigs', 'Friday', 'New'], around=['Gigs', 'Friday'], nowhere=True)

    def test_names_are_never_html(self):
        self.says('list', tags=[0, 'C <b>flac</b>', '<i>Odd</i>'])

    def test_the_right_side(self):
        right = self.said['list']['right']
        for part in ('B fake', 'Says 320, sounds like 160', 'Versions', 'MP3 fake', '3 MB', 'Upgrade', 'Gigs / Friday and Gigs / New', 'Show the file'):
            self.assertIn(part, right)
        self.says('list', again=True, mouse=['B fake', 'E good', 'B fake', 'closed', 'B fake', 'E good'], cut='Stops at 3:21, should be 4:48', lossless='Says lossless, sounds like 320', why=True, gone=['', '!The file is gone', 'Upgrade'])

    def test_settings(self):
        self.says('list', settings=['rekordbox library. Checked at now', 'Look again', 'Another library', 'Check a folder', 'Soulseek: me'], closed=[True, 'settings'])

    def test_1300_tracks(self):
        self.assertEqual(self.said['many']['rows'], 1300)
        self.assertLess(self.said['many']['time'], 1500)


CHIPS = r'''
  const each = act => Object.fromEntries(Object.entries(CHIPS).map(([k, [text]]) => { go(whole, k); return [text, act()]; }));
  said.kinds = each(names); said.counts = kinds().map(t => +t.split(' ').at(-1)); go(whole);
  said.signs = [...$('kinds').children].map(b => b.firstChild.className?.trim()); said.button = each(() => text('up'));
  go(whole); said.tip = [$('up').title, $('up').querySelector('.bars').className.trim(), $('up').querySelector('.bars').getAttribute('aria-hidden')];
  type('search', 'low'); said.typed = [text('up'), $('up').title]; type('search', 'good'); $('up').focus(); said.nothing = [text('up'), document.activeElement === $('up')]; type('search', '');
  const real_ = rows; said.takes = [90, 300, 420].map(n => { rows = Array.from({ length: n }, () => ({ ...row('L') })); offer(); return $('up').title.split('. ')[2]; }); rows = real_; offer();
  $('up').click(); await wait(); said.every = take();
  go(whole, 'mp3'); const E_ = row('E'), gets = e => [...e.querySelectorAll('.bars')].at(-1)?.className.trim(); said.small = [$('up').title, gets($('up')), getComputedStyle(E_.box.querySelector('.shy')).opacity, E_.box.lastChild.querySelector('button').title, gets(E_.box.lastChild)];
  $('up').click(); await wait(); E_.box.click();
  const now_ = [...$('draw').querySelectorAll('.big')].find(b => b.textContent === 'Upgrade'); said.right = [gets(now_), now_.classList.contains('go')]; now_.click(); await wait(); E_.job = null; paint(E_); shut(); press('Upgrade', E_.box); await wait(); said.asks = take(); E_.job = null; paint(E_);
  Object.assign(E_, { undo: [['1']], became: 'Added' }); const last_ = () => { render(); return [last('E'), text('up')]; }; said.undoable = [last_()]; E_.job = { state: 'ready', text: 'Nobody has it lossless', new: '' }; chip = 'all'; said.undoable.push(last_()[0]); E_.job = null; said.undoable.push(last_()[0]);
  chip = 'mp3'; Object.assign(E_, { became: 'Converted', was: { name: 'E.wav', state: 'good', path: 'E.wav' } }); said.undoable.push(last_()); Object.assign(E_, { undo: [], became: '', was: null }); render();
  go(playlists[2], 'low'); $('up').click(); await wait(); said.one = take();
  const job = (name, state, text = '', ask = '') => ({ path: row(name).path, do: 'find', state, text, ask, new: '' }), tips = () => [whole, playlists[2]].map(p => [numbers_(p.button), p.button.title.split('\n').slice(1).join()]);
  go(whole, 'fake'); said.before = tips();
  answers.getting_ready = { state: 'working', text: '', tracks: [job('B', 'looking'), job('S', 'ready', 'You kept yours'), job('W', 'ask', 'May be another version', 'new'), job('L', 'ready', 'Nobody has a better one'), job('A', 'ready', 'Nobody has a better one')] };
  await follow(); said.asked = [names(), kinds(), text('up'), tips(), text('head')]; go(whole); said.busy = text('up'); go(whole, 'unsure'); said.doubts = names();
  answers.getting_ready.tracks[2] = job('W', 'ready', 'You kept yours'); await follow(); said.kept = [names(), kinds(), tips()];
  go(whole, 'unsure'); answers.getting_ready.tracks[1] = job('S', 'ask', 'May be another version', 'new'); await follow(); said.comes = names();
  answers.getting_ready.tracks = [job('B', 'looking')]; for (const r of all) r.job = null; await follow(); go(whole, 'broken'); $('up').focus(); answers.getting_ready.tracks.push(job('A', 'looking')); await follow(); said.focus = [text('up'), document.activeElement.textContent];
  const { box, homes, kept, job: _, ...real } = row('X'); go(acts); answers.undo = [{ ...real, away: true, lists: [] }, { ...real, path: 'D:\\Music\\Y.mp3', name: 'Y.mp3', state: 'fake', bars: '1', lists: ['2'] }]; await takeBack([row('X')]); said.undone = tips();
'''
ONLY = r'''
  list('Friday').click(); const bar_ = () => [kinds().join(), text('up'), $('up').disabled, $('up').title]; said.all = [names(), ...bar_()];
  $('kinds').children[1].click(); said.fake = [names(), text('empty'), $('kinds').children[1].getAttribute('aria-pressed'), ...bar_()]; $('up').click(); await wait(); said.pressed = take();
'''
FIT = r'''
  list('Friday').click();
  const at_ = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }, find_ = $('search').parentNode, places = () => JSON.stringify([at_($('up')), at_(find_)]);
  const parts = [...$('kinds').children, $('up'), find_], spots = parts.map(at_), [left, , right] = at_($('chips')), middle = spots.map(([, top, , bottom]) => (top + bottom) / 2);
  said.button = [text('up'), kinds()]; said.lines = middle.filter((y, i) => !i || Math.abs(y - middle[i - 1]) > 10).length;
  said.overlap = spots.flatMap((a, i) => spots.slice(i + 1).filter(b => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]));
  said.cut = parts.filter((e, i) => e.scrollWidth > e.clientWidth || spots[i][0] < left || spots[i][2] > right).map(e => e.textContent);
  const first = places(), line_ = () => JSON.stringify([at_($('up'))[1], at_($('up'))[3], at_(find_)[2]]), rowEdge = line_();
  said.moved = Object.keys(CHIPS).filter(k => { go(at, k); return k === 'whole' ? line_() !== rowEdge : places() !== first; }); go(at); type('search', 'nothing like it'); said.gone = [text('up'), places() === first]; type('search', '');
  const long = playlists[3].button, numbers = [...long.querySelectorAll('b')]; said.name = [long.querySelector('.cut').textContent, long.querySelector('.cut').scrollWidth > long.querySelector('.cut').clientWidth, long.querySelectorAll('.cut *').length];
  said.numbers = [numbers.map(b => b.textContent), numbers.every(b => b.scrollWidth <= b.clientWidth && at_(b)[2] <= at_(long)[2] - 8), new Set([...$('lists').querySelectorAll('.pl')].map(b => [...b.querySelectorAll('b')].filter(shown).at(-1)).filter(Boolean).map(b => at_(b)[2])).size];
'''


def of_each_kind(numbers):
    """numbers: how many of each, by the first letter of their names"""
    return [track(f'{kind} {i:03}.{end}', verdict, claims, level, lists='1', kbps=kbps) for kind, end, verdict, claims, level, kbps in (
        ('F', 'mp3', FAKE, 'MP3 320', 160, 320), ('N', 'mp3', CHECK, 'MP3 320', 192, 320), ('L', 'mp3', OK, 'MP3 192', 192, 192),
        ('B', 'mp3', MISSING, '', 0, 0), ('M', 'mp3', OK, 'MP3 320', 320, 320), ('W', 'wav', OK, 'WAV lossless', 320, 1411)) for i in range(numbers[kind])]


def full(numbers):
    tracks = [*of_each_kind(numbers), track('Z.mp3', FAKE, lists='2')]
    return dict(status=checked(tracks, playlists(tracks, ('1', 'Friday', 0, ''), ('2', 'Other', 0, ''), ('3', 'Empty', 0, ''), ('4', 'Gigs and a lot more of them <i>every week</i>', 0, '12'))))


real = [track('X real.wav', claims='WAV lossless', kbps=1411, lists='1')]
LARGE, FEW = dict(F=163, N=126, L=135, B=100, M=1006, W=1157), dict(F=3, N=0, L=0, B=0, M=12, W=0)      # a large library, and a playlist where most chips are empty


class Chips(Page):
    small, usual = SIZES
    pages = dict(chips=(CHIPS, dict(status=checked(rows, lists))), only=(ONLY, dict(status=checked(real, playlists(real, ('1', 'Friday', 0, ''))))),
                 **{name: (FIT, dict(full(numbers), size=size)) for name, numbers, size in (('small', LARGE, small), ('usual', LARGE, usual), ('few', FEW, small))})

    def test_each_track_is_under_one_chip(self):
        kinds = {'Fake': 'BSW', 'Not sure': 'D', 'Below 320': 'L', 'Broken': 'A', '320': 'E', 'Lossless': 'CX'}
        self.says('chips', kinds={'All': 'ABCDELSWX', **kinds}, signs=[None, 'st fake', 'st unsure', 'bars b1', 'st broken', 'bars b2', 'bars b3'])
        every, *rest = self.said['chips']['counts']
        self.assertEqual((every, sum(rest)), (9, 9))

    def test_the_button_is_about_the_tracks_that_you_see(self):
        self.says('chips', button={'All': 'Upgrade 5', 'Fake': 'Upgrade 3', 'Not sure': 'Upgrade 0', 'Below 320': 'Upgrade 1', 'Broken': 'Upgrade 1', '320': 'Upgrade 1', 'Lossless': 'Convert 0'},
                  tip=['Find 320 or better for 5 tracks. They take the place of the old ones. At least 1 minute. You can stop it in Activity', 'bars bup', 'true'],
                  typed=['Upgrade 1', 'Find 320 or better for 1 track. It takes the place of the old one'], nothing=['Upgrade 0', False])

    def test_an_mp3_320_gets_a_lossless_one(self):
        """Above the list, on the right and in its row. It isn't bad, so the large button isn't green and it doesn't count under All."""
        ask = ['upgrade', [r'D:\Music\E good.mp3'], None]
        self.says('chips', small=['Find 1 track lossless. It takes the place of the old one. About 34 MB more, because the old one stays on the disk', 'bars b3', '1', 'Find it lossless. Your MP3 stays on the disk', 'bars b3'],
                  right=['bars b3', False], asks=[ask] * 3)

    def test_an_mp3_320_that_can_be_undone(self):
        """Under 320 its button is Upgrade, and it says when nobody has it. One that a gig made from a lossless file is small on purpose."""
        self.says('chips', undoable=[['Upgrade', 'Upgrade 1'], 'Nobody has it losslessUpgrade', 'Undo', ['Undo', 'Upgrade 0']])

    def test_how_long_it_takes_is_under_the_mouse(self):
        self.says('chips', takes=['At least 30 minutes', 'At least 100 minutes', 'At least 2 hours'])

    def test_the_button_upgrades_them(self):
        path = lambda *names: [rf'D:\Music\{n}.mp3' for n in names]
        self.says('chips', every=[['upgrade', [*path('A gone', 'B fake', 'L low', 'S stops'), r'D:\Music\W fake.wav'], None]], one=[['upgrade', path('L low'), '2']])

    def test_what_runs_was_kept_or_has_nothing_better_does_not_count(self):
        self.says('chips', busy='Upgrade 0', focus=['Upgrade 0', '!Broken 1'])

    def test_a_question_makes_it_not_sure(self):
        self.says('chips', before=[['3 1', '3 fakes, 1 not sure'], ['1 1', '1 fake, 1 not sure']],
                  asked=['BSW', chips('All 9', 'Fake 2', 'Not sure 2', 'Below 320 1', 'Broken 1', '320 1', 'Lossless 2'), 'Upgrade 0', [['2 2', '2 fakes, 2 not sure'], ['1 1', '1 fake, 1 not sure']], 'TrackTimeQualityFormatBit rate'],
                  doubts='DW', comes='DS', kept=['DW', chips('All 9', 'Fake 3', 'Not sure 1', 'Below 320 1', 'Broken 1', '320 1', 'Lossless 2'), [['3 1', '3 fakes, 1 not sure'], ['1 1', '1 fake, 1 not sure']]])

    def test_undo_in_activity_counts_too(self):
        self.says('chips', undone=[['4 1', '4 fakes, 1 not sure'], ['2 1', '2 fakes, 1 not sure']])

    def test_all_of_it_fits(self):
        for page, numbers in (('small', LARGE), ('usual', LARGE), ('few', FEW)):
            fake, unsure, low, broken, mp3, whole = numbers.values()
            with self.subTest(page):
                self.says(page, button=[f'Upgrade {fake + low + broken}', chips(f'All {sum(numbers.values())}', f'Fake {fake}', f'Not sure {unsure}', f'Below 320 {low}', f'Broken {broken}', f'320 {mp3}', f'Lossless {whole}')],
                          lines=1, overlap=[], cut=[])

    def test_a_playlist_with_only_lossless_tracks_has_the_same_bar(self):
        bar = ['All 1,Fake 0,Not sure 0,Below 320 0,Broken 0,320 0,Lossless 1', 'Upgrade 0', True, 'Nothing to upgrade here']
        self.says('only', all=['X', *bar], fake=['', 'Nothing here', 'true', *bar], pressed=[])

    def test_the_button_never_moves(self):
        for page in ('small', 'usual', 'few'):
            self.says(page, moved=[], gone=['Upgrade 0', True])

    def test_a_long_name_is_cut_and_not_its_numbers(self):
        for page, numbers in (('small', ['164', '126']), ('usual', ['164', '126']), ('few', ['4', ''])):
            self.says(page, name=['Gigs and a lot more of them <i>every week</i>', True, 0], numbers=[numbers, True, 1])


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
        self.says('keys', playlist='Friday', up='Gigs11')


folder = [{k: v for k, v in dict(track('B fake.mp3', FAKE, level=160), folder='House').items() if k != 'lists'}]
FOLDER = r'''
  said.first = [text('title'), text('toNew'), $('lists').textContent, shown($('find'))];
  press('Fake 1'); said.words = [last('B'), text('up'), $('up').title];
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
        self.says('folder', first=['House', '', 'House1', False], words=['Download', 'Download 1', 'Find 320 or better for 1 track'], there='Show the file', more='',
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
