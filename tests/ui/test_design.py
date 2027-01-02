"""python -m unittest - what docs/design.md allows: how many buttons, which words, which sizes of letters."""
import os
import re
import unittest

from tests.ui.world import GIG, MISSING, SIZES, Page, checked, playlists, some, track

DESIGN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'docs', 'design.md')
full = [track('A gone.mp3', MISSING, '', 0, lists='1', seconds=0, kbps=0), track('G good.flac', claims='FLAC lossless', lists='1', kbps=900), *(dict(r, size=2 ** 28) for r in some), track('L low.mp3', claims='MP3 128', level=128, kbps=128, lists='1'),
        *(track(f'{n} new.wav', became=how, undo=[['1']], lists='1', claims='WAV lossless', kbps=1411, was=dict(name=f'{n} old.mp3', state='fake', path=f'{n} old.mp3')) for n, how in (('U', 'Replaced'), ('K', 'Converted'), ('M', 'Converted'), ('V', 'Replaced'), ('W', 'Replaced'))),
        track('Oru - Copper Wire (Edit).mp3', became='Added', undo=[['1']], lists='1', seconds=100), track('Oru - Wire.mp3', lists='', seconds=100)]
old_versions = [dict(stay=rf'D:\Music\{n} new.wav', track=[rf'D:\Music\{n} new.wav'], old=f'{n} old.mp3', size=999 * 2 ** 20, cues=cues, more=cues > 0, doubt='', why='') for n, cues in (('U', 0), ('V', 3), ('W', 0))]
typed = [dict(text='oru copper wire', state='done', asked=1, wait=0, note='', worse=1, kinds=['MP3 192'], files=61, people=43, more=12, versions=[dict(path=n, name=n, seconds=400, kind=k, kbps=b, people=23, whole=0 if k == 'MP3 320' else 14, small=9, into='', state=st, text=t, new=new, adds=adds and dict(playlist='1', state=adds, text='')) for n, k, b, st, t, new, adds in (
    ('Oru - Copper Wire (Extended Mix)', 'WAV', 1411, 'downloading', 'Downloading 45%', '', 'coming'), ('Oru - Copper Wire', 'WAV', 1411, '', '', '', ''), ('Oru (Remix)', 'MP3 320', 320, 'found', 'MP3 320', 'x', ''), ('Oru (Live)', 'MP3 320', 320, 'only fakes', '', '', ''),
    ('Oru (Dub)', 'MP3 320', 320, 'found', 'MP3 320', 'y', 'rekordbox'), ('Oru (VIP)', 'MP3 320', 320, 'found', 'MP3 320', 'z', 'failed'))]),
    dict(text='oru', state='done', asked=1, wait=0, note='', worse=0, kinds=[], files=4, people=3, more=0, versions=[dict(path=n + '2', name=n, seconds=100, kind='MP3 320', kbps=320, people=2, whole=2, small=0, into='', state='', text='', new='', adds=None) for n in ('Oru - Copper Wire (Edit)', 'Oru - Wire')])]
entry = lambda id, what, state='done', **more: {**dict(id=id, when=1, what=what, state=state, name=f'{id} track', place='1', was='', now='', path='', paths=[], text='', into=''), **more}
activity = [entry('u', 'upgrade', was='1', now='3', path=r'D:\Music\U new.wav'), entry('n', 'new', now='2'), entry('h', 'gig', into='here', text='CDJ-2000NXS2', paths=[r'D:\Music\K new.wav']), entry('c', 'gig', into='copy', text='CDJ-2000NXS2'),
            entry('f', 'upgrade', 'failed', was='1', path=r'D:\Music\G fake.mp3', text='Nobody has a better one. The three that came were fakes, and the others never arrived')]
limits = dict(status=checked(full, playlists(full, ('0', 'Gigs', 0, '1'), ('1', 'Friday', 1, ''))), finding=dict(state='working', text='', new=typed), account=dict(name='me', share=r'D:\Music\Shared'), old_versions=old_versions, activity=activity)
# Every state with as much in it as there can be. look() writes down what docs/design.md has limits for
FULL = GIG + r'''
  said.size = [innerWidth, innerHeight]; said.seen = {};
  const every_old = answers.old_versions, typed_ = answers.finding.new, log_ = answers.activity; answers.activity = [];
  const NAMES = '#lists .pl, #title, .lead h2, #more', most = list => Math.max(0, ...list);
  const worded = b => (b.id === 'toActs' ? 'Activity' : b.matches('.start') ? b.firstChild.textContent : b.querySelector(':scope > b') ? b.lastChild.textContent : b.matches('.set, .pl, .big, .pill, .chip, .more, .opt, .head button') && b.textContent.trim() || b.title)
    .replace(/“.*”/, '"..."').replace(/ than .*/, '').replace(/^Soulseek: .*/, 'Soulseek').replace(/, [\d.]+ [KMG]B$/, '').replace(/^\d+%$/, '45%').replace(/^(Upgrade|Download|Convert) \d+$/, '$1').replace(/^Same file everywhere \d+$/, 'Same file everywhere 7').replace(/^Delete \d+ old versions$/, 'Delete 2 old versions').replace(/^\d+ versions?$/, '5 versions').replace(b.matches('.chip') ? /^[?!]?(.*) \d+$/ : /^$/, '$1');
  const words = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const cut = e => { const b = e.getBoundingClientRect(), cell = e.closest('.head > *'), next = cell?.nextElementSibling, box = e.closest('dialog, #draw, #panel, aside, #banner, main, body').getBoundingClientRect();
    return b.left < box.left - 1 || b.right > box.right + 1 || (cell ? [] : [e, ...e.querySelectorAll('*')]).some(x => !x.closest('svg') && x.clientWidth && x.scrollWidth > x.clientWidth + 1) || !!next?.textContent && words(cell).right > (next.querySelector('.pill')?.getBoundingClientRect() || words(next)).left; };      // a heading of a column only has to end before the next one
  const look = name => {
    const top = document.querySelector('dialog[open]') || document, buttons = [...top.querySelectorAll('button')].filter(b => shown(b) && !b.matches('#lists *')), ends = [...document.querySelectorAll('.item .last')];
    const count = e => [...e.querySelectorAll('button')].filter(shown).length, question = e => /Keep old|Keep both|Another track|^GoodFake$|(AIFF|MP3 320|Your MP3)$/.test(e.textContent);
    said.seen[name] = { header: count(document.querySelector('.top')), chips: count($('chips').querySelector('#kinds')), row: most(ends.filter(e => !question(e)).map(count)), asks: most(ends.filter(question).map(e => count(e) - e.querySelectorAll('.pill.play').length)),
      sizes: [...new Set([...document.querySelectorAll('body *')].filter(e => shown(e) && (e.matches('input, select') || [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()))).map(e => parseFloat(getComputedStyle(e).fontSize)))],
      words: [...new Set(buttons.map(worded))],
      cut: [...top.querySelectorAll('button, h1, h2, h3, [role=columnheader], .stamp, .what > *, .tile > .caps')].filter(e => shown(e) && !e.matches(NAMES) && !e.matches('#lists *') && cut(e)).map(e => e.textContent || e.title) }; };
  const show = async (name, act) => { await act(); await wait(); look(name); };
  const ask = [job(path('D'), 'ask', 'Nobody knows', 'sound'), job(path('F'), 'ask', 'May be another version', 'new', 'D:\\DJ\\f.wav')], busy_ = [job(path('B'), 'downloading', 'Downloading 45%'), job(path('C'), 'looking'), ask[1]];
  const upgrades = state => { works(state, busy_, { goal: { sound: 'upgrade' }, folder: '', text: state === 'rekordbox' ? OPEN : '' }); return follow(); };
  await show('all tracks', () => 0);
  await show('playlist', () => list('Friday').click());
  for (const i of [1, 2, 3, 4, 5, 6]) await show('sorted by ' + i, () => $('head').children[i].querySelector('button').click()); sort = '';
  for (const k of ['fake', 'unsure', 'low', 'broken', 'mp3', 'whole']) await show(k, () => go(at, k));
  await show('search', () => { go(at); type('search', 'friday'); }); type('search', '');
  await show('fake on the right', () => row('B').box.click());
  await show('lossless on the right', () => row('G').box.click());
  await show('not sure on the right', () => row('D').box.click());
  await show('answered', async () => { answers.answer = { rows: [{ path: path('D'), said: 'good', state: 'good', bars: '2' }] }; await answer(row('D'), 'good'); });
  answers.answer = { rows: [{ path: path('D'), said: '', state: 'unsure', bars: 'q1' }] }; await answer(row('D'), ''); answers.answer = { rows: [] };
  await show('upgraded on the right', () => row('U').box.click()); shut();
  row('U').many = true; await show('many old ones on the right', () => row('U').box.click()); shut(); row('U').many = false;
  await show('upgraded with cues on the right', () => row('V').box.click()); shut();
  answers.versions = { ...answers.versions, tracks: [[path('G'), path('L')], [path('Oru - Copper'), path('B')]] }; await askVersions();
  await show('same file everywhere in list', () => row('L').box.click()); shut();
  await show('mp3 320 everywhere in list', () => row('B').box.click()); shut();
  answers.activity = log_; await upgrades('working'); answers.finding.new = typed_; await follow(); await show('activity', async () => { go(acts); await wait(); }); answers.versions = { ...answers.versions, asks: [{ pair: 'a|b', paths: [all[0].path, all[1].path], same: true }] }; await askVersions(); await show('two files that may be the same track', async () => { acted.find(a => a.what === 'same').box.click(); await wait(); }); shut(); answers.versions = { ...answers.versions, asks: [] }; await askVersions();
  works('almost', [{ path: path('Oru - Copper'), place: '1', do: '', state: 'ask', text: 'The fake MP3 has 3 cues', ask: 'same', new: '', olds: [path('B')], as_: 'MP3 320', was: '1' }], { goal: { sound: 'same' }, folder: '' }); await follow(); await show('same file asks cues in activity', () => 0);
  await show('same file asks cues in list', () => go(whole)); go(acts);
  await show('activity is stopping', () => { stopping = true; bar(); }); stopping = false;
  works('almost', ask); await follow(); await show('a question of a gig', () => 0);
  works('idle', []); answers.finding.new = []; versions.clear(); await follow(); await show('old versions', async () => { go(whole); go(acts); await wait(); });
  answers.versions = { ...answers.versions, tracks: [] }; await askVersions();
  answers.old_versions = every_old.slice(0, 1); await show('one old version', async () => { go(whole); go(acts); await wait(); }); answers.old_versions = every_old; answers.finding.new = typed_; await follow(); go(whole); list('Friday').click();
  await show('settings', () => $('settings').click()); settings(false);
  await show('upgrade', () => upgrades('working'));
  await show('rekordbox is open', () => upgrades('rekordbox'));
  await show('question on the right', () => row('F').box.click()); shut();
  await show('stopping', () => { stopping = true; bar(); banner(); }); works('idle', []); await follow(); go(at);
  await show('added on the right', () => row('Oru - Copper').box.click()); shut();
  await show('new tracks', () => { $('toNew').click(); return follow(); }); $('done').click();
  answers.finding.state = 'rekordbox'; answers.finding.text = OPEN; await show('new tracks wait for rekordbox', () => { $('toNew').click(); return follow(); }); $('done').click(); answers.finding.state = 'working'; answers.finding.text = ''; await follow();
  await show('account', () => login('')); $('cancel').click();
  await show('login', () => login('Wrong name or password', () => 0)); $('cancel').click();
  plan(['find', 'mp3', 'aiff', 'ask', '', 'find']); await show('choices', open);
  answers.plan = 'This playlist was only checked in part. Press Look again in the settings first.'; await show('no choices', () => choose(at, {})); shutGig();
  works('working', [job(path('B'), 'downloading', 'Downloading 45%')]); await follow(); await show('gig', open); $('gigClose').click();
  await show('gig without its window', () => 0);
  works('almost', ask); await follow(); await show('almost', open); shutGig(); await show('almost without its window', () => 0);
  works('failed', ask, { text: 'The disk is full. Make some space, then start again.' }); gig = null; openGig({ view: 'run' }); await follow(); await show('failed', () => 0); shutGig();
  works('done', [job(path('L'), 'ready', 'Nobody has a better one')], { goal: goal({ into: 'here' }), folder: '' }); await follow(); await show('a changed playlist', open); shutGig();
  answers.copies = [made_(COPY, '1')]; works('done', [job(path('L'), 'ready', 'Nobody has a better one')]); await follow(); await copies(); await show('copy', () => copy(COPY).button.click());
  await show('gig-ready', open); shutGig();
  answers.copies = [{ ...made_(COPY, '1'), state: 'changed', added: 2, removed: 1 }]; await copies(); await show('changed copy', () => 0);
  plan(['find', 'mp3', 'aiff', 'ask', '', 'find']); await show('update copy', open); shutGig();
  openGig({ view: 'run' }); await show('copy changed while making', () => 0); shutGig();
  works('idle', []); answers.copies = []; await follow(); await copies();
  await show('checking', () => { answers.status.state = 'scanning'; answers.status.total = 1300; begin(); return wait(100); });
  await show('folder', () => { answers.status.state = 'done'; answers.status.folder = 'D:\\Music\\House'; answers.status.playlists = []; clearTimeout(timer); answers.status.results = answers.status.results.slice(0, 3); begin(); return wait(100); });
  await show('fakes of a folder', () => go(whole, 'fake'));
  await show('settings of a folder', () => $('settings').click());
  await show('start', () => { screen('start'); return showLibrary(); });
  await show('start without rekordbox', () => { answers.which_library = { path: '', chosen: false }; return showLibrary(); });
'''


class Design(Page):
    pages = {size: (FULL, dict(limits, size=size)) for size in SIZES}

    @staticmethod
    def allowed(what):
        """The numbers behind what in the table of limits"""
        with open(DESIGN, encoding='utf-8') as f:
            return [int(n) for n in re.search(rf'^\| {what} \| ([\d, ]+) \|$', f.read(), re.M)[1].split(',')]

    def states(self, wrong):
        """-> where something is wrong, and what"""
        return {(size, state): bad for size in SIZES for state, seen in self.said[size]['seen'].items() if (bad := wrong(seen))}

    def test_the_size_of_the_page(self):
        self.assertEqual([self.said[size]['size'] for size in SIZES], [list(size) for size in SIZES])

    def test_not_too_many_buttons_and_chips(self):
        for what, words in dict(header='Large buttons in the header', chips='Chips above the list', row='Buttons at the end of a row', asks='Buttons at the end of a row with a question').items():
            with self.subTest(words):
                limit, = self.allowed(words)
                self.assertEqual(self.states(lambda seen: seen[what] > limit and seen[what]), {})
                self.assertTrue(self.states(lambda seen: seen[what] == limit), 'the page was not at its fullest')

    def test_only_the_sizes_of_letters_on_the_list(self):
        self.assertEqual(self.states(lambda seen: set(seen['sizes']) - set(self.allowed('Sizes of letters'))), {})

    def test_no_button_or_heading_is_cut_off(self):
        self.assertEqual(self.states(lambda seen: seen['cut']), {})

    def test_the_words_on_buttons_are_the_ones_on_the_list(self):
        with open(DESIGN, encoding='utf-8') as f:
            table = f.read().split('## Words on buttons')[1].split('\n## ')[0]
        words = {w for line in table.splitlines() if line.startswith('| **') for w in re.findall(r'\*\*(.+?)\*\*', line.split('|')[1])}
        self.assertEqual(self.states(lambda seen: set(seen['words']) - words), {})
        used = {w for size in SIZES for seen in self.said[size]['seen'].values() for w in seen['words']}
        self.assertEqual(words - used, set(), 'on the list, but on no button')


if __name__ == '__main__':
    unittest.main()
