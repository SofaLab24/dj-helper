"""python -m unittest - upgrades in the window: how far they are, the doubts, the way back, and the login."""
import unittest

from tests.window.world import OPEN, Page, checked, few, playlists, some, track

converted = [track(n, became='Converted', undo=[['1']], lists='1', was=dict(name=n[0] + '.wav', state='good', path=n[0] + '.wav')) for n in ('H.mp3', 'I.mp3')]
upgraded = [track(f'{n} new.wav', became='Replaced', undo=[['1']], lists='1', was=dict(name=f'{n}.mp3', state='low' if n in 'QR' else 'fake', path=rf'D:\Music\{n}.mp3')) for n in 'PQRST']
olds = [dict(new=[rf'D:\Music\{n} new.wav'], old=rf'D:\Music\{n}.mp3', size=size * 2 ** 20, cues=cues, why=why) for n, size, cues, why in (
    ('P', 40, 0, ''), ('Q', 51, 0, ''), ('R', 12, 3, ''), ('S', 7, 0, "It's in a playlist again"))]
# U was upgraded in two playlists, and a gig converted it for one of them
twice = [track('U new.flac', became='Replaced', undo=[['1', '2']], lists='2', was=dict(name='U.mp3', state='fake', path=r'D:\Music\U.mp3')),
         track('V new.aiff', became='Converted', upgraded=True, undo=[['1']], lists='1', was=dict(name='U new.flac', state='good', path=r'D:\Music\U new.flac'))]
TWICE = r'''
  const right = () => [[...$('draw').querySelectorAll('.two button')].map(b => b.textContent), text('draw').includes('Delete the old version, 5 MB')];
  press('Upgraded 2'); await wait(); said.once = [text('every'), $('every').title, last('U'), last('V')];
  row('V').box.click(); await wait(250); said.converted = right(); take(); press('Play old', $('draw')); said.played = take(); shut();
  list('Friday').click(); press('Upgraded 1'); await wait(); said.friday = [names(), text('every')]; press('Converted 1'); said.under_converted = last('V');
  list('Peak').click(); press('Upgraded 1'); await wait(); said.peak = [names(), text('every')];
'''
OLDS = r'''
  const every = () => !!shown($('every')) && [$('every').textContent, $('every').title, $('every').disabled], old = () => [...$('draw').querySelectorAll('.set')].map(b => b.textContent).filter(t => /old version/.test(t));
  const gone = (...names) => ({ rows: names.map(n => { const { box, homes, kept, ...r } = row(n); return { ...r, became: '', upgraded: false, undo: [], was: null }; }), text: 'In the Recycle Bin.' });
  const start = answers.old_versions;
  said.nowhere = [looks, every()];
  press('Upgraded 5'); await wait(); said.button = [looks, every(), names(), last('P')];
  go(playlists.find(p => p.name === 'Friday'), 'up'); await wait(); said.playlist = [looks, every()]; go(playlists.find(p => p.name === 'Empty'), 'up'); await wait(); said.none = every(); go(whole, 'up'); await wait(); take(); looks = 0;
  const right = async name => { row(name).box.click(); await wait(250); const x = [old(), [...$('draw').querySelectorAll('p')].map(p => p.textContent).filter(t => /old version/.test(t))]; return x; };
  said.right = [await right('P'), await right('R'), await right('S'), await right('T'), looks];
  await right('R'); answers.delete_old = gone('R'); answers.old_versions = answers.old_versions.filter(o => !o.new[0].includes('R new')); [...$('draw').querySelectorAll('.set')].find(b => /old version/.test(b.textContent)).click();
  said.busy = [every(), $('draw').querySelector('.set:last-child').disabled]; await wait(); said.one = [take(), text('said'), names(), last('R'), old(), kinds(), every()]; shut();
  looks = 0; answers.delete_old = gone('P', 'Q'); answers.old_versions = answers.old_versions.slice(2); $('every').click(); $('every').click(); await wait(); said.all = [take(), names(), last('P'), every(), looks, kinds()];
  go(whole, 'up'); said.later = names(); go(whole); looks = 0; await right('S'); said.elsewhere = looks; shut();
  answers.getting_ready = { state: 'working', text: '', playlist: '1', goal: { sound: '320+', into: 'copy' }, folder: 'x', tracks: [], total: 1, done: 0 }; answers.old_versions = start; await follow(); go(whole, 'up'); looks = 0; await right('S'); said.working = [every(), looks, old(), text('draw').includes('old version')];
  answers.getting_ready = { state: 'done', tracks: [] }; await follow(); await wait(); said.over = [looks, $('draw').textContent.includes("The old version stays: it's in a playlist again.")]; shut();
  looks = 0; answers.undo = []; await takeBack([row('T')]); await wait(); said.undone = looks;
  answers.old_versions = "DJ Helper can't read this"; go(whole, 'up'); await wait(); said.unreadable = [every(), text('said')];
'''
SLOW = r'''
  let let_go; const ask = window.pywebview.api; let first = true;
  window.pywebview.api = new Proxy({}, { get: (_, name) => name === 'old_versions' && first ? () => { first = false; return new Promise(done => let_go = () => done(answers.old_versions)); } : ask[name] });
  go(whole, 'up'); await wait(); begin(); await wait(200); let_go(); await wait(); said.another = olds.length;
  first = true; go(whole, 'up'); await wait(); answers.delete_old = { rows: [], text: 'x' }; const stale = let_go; olds = [answers.old_versions[0]]; discard(olds, false); answers.old_versions = []; await wait(); stale(); await wait(); said.before = olds.length;
'''
UPGRADE = r'''
  const job = (name, state, text = '', ask = '', new_ = '') => ({ path: `D:\\Music\\${name}`, do: 'find', state, text, ask, new: new_ });
  const works = (tracks, more) => { answers.getting_ready = { state: 'working', text: '', playlist: '1', login: false, tracks, ...more }; };
  const swapped = (name, to, more) => { const r = row(name); return { old: r.path, rows: [{ ...plainOf(r), away: true, lists: [] }, { ...plainOf(r), path: `D:\\DJ\\${to}`, name: to, state: 'good', bars: '3', verdict: 'OK', claims: 'WAV lossless', kbps: 1411, became: 'Replaced', upgraded: true, undo: [r.lists], was: { name: r.name, state: r.state, path: r.path }, ...more }] }; };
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
  press('Upgraded 1'); row('B').box.click(); await wait(); said.just = text('draw').includes('In rekordbox, select it and choose Analyze Track.'); shut();
  press('Not sure 2'); said.doubt = [names(), last('F'), row('F').box.children[1].firstChild.className, row('F').box.lastChild.title];
  row('F').box.click(); await wait(); said.both = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); press('Play new', $('draw')); press('Play old', $('draw')); said.played = take(); shut();
  works([job('F small.mp3', 'checking')]); press('Use it', row('F').box); await wait(); said.use = take();
  answers.changed.push(swapped('F', 'F new.wav')); answers.getting_ready = { state: 'done', tracks: [] }; await wait(1200); said.used = [last('F').includes('Undo'), text('said')];
  answers.undo = 'Close rekordbox first'; list('Friday').click(); press('Upgraded 2'); said.upgraded = [names(), last('B')];
  row('B').box.click(); await wait(); said.listen = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); press('Play old', $('draw')); press('Play new', $('draw')); said.listened = take();
  const was = row('B').was; was.path = ''; info.shows = ''; info(); said.no_old = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); was.path = 'D:\\Music\\B fake.mp3'; shut();
  press('Undo', row('B').box); await wait(); said.refused = [take(), text('said'), last('B').includes('Undo')];
  const old = { ...answers.status.results.find(r => r.name[0] === 'B'), back: true };
  answers.undo = [{ ...plainOf(row('B')), away: true, lists: [], undo: [], upgraded: false, became: '' }, old];
  press('Undo', row('B').box); await wait(); said.undone = [row('B').name, kinds(), text('said')]; take();
  press('Fake 3'); said.all = text('head').includes('Upgrade all'); works([]); press('Upgrade all 2'); await wait(); said.these = take();
  press('Stop', $('head')); await wait(); said.stop = take();
'''
CONVERTED = r'''
  const sees = () => getComputedStyle(row('H').box.querySelector('.last .pill').parentNode).opacity; said.calm = [last('H'), sees()];
  press('Converted 2'); said.calm.push(sees()); said.shown = [names(), last('H')]; said.everywhere = text('head').includes('Undo all'); list('Friday').click();
  if (chip !== 'conv') press('Converted 2');
  row('H').box.click(); await wait(); said.old_news = text('draw').includes('Analyze Track'); said.listen = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); shut();
  const back = name => { const r = answers.status.results.find(r => r.name[0] === name); return [{ ...r, undo: [], upgraded: false, became: '', away: true }, { ...r, path: r.path + 'x', undo: [], upgraded: false, became: '', back: true }]; };
  answers.undo = back('H'); press('Undo all 2'); answers.undo = back('H'); await wait(0); await wait(); said.first = take().map(c => c[1]); said.toast = text('said');
'''
LOGIN = r'''
  answers.upgrade = 'login'; press('Fake 1'); press('Upgrade it'); await wait(); said.asked = [$('login').open, take(), last('B')]; said.skip = text('skip');
  $('user').value = 'me'; $('password').value = 'secret'; answers.upgrade = ''; answers.getting_ready = { state: 'working', text: '', playlist: null, login: false, tracks: [{ path: all[0].path, do: 'find', state: 'looking', text: '', ask: '', new: '' }] };
  $('enter').click(); await wait(); said.goes_on = [$('login').open, take(), last('B')];
  answers.getting_ready = { state: 'failed', text: 'Wrong name or password', login: true, tracks: [] }; await wait(1200); said.wrong = [$('login').open, $('wrong').textContent, $('password').value]; take();
  $('cancel').click(); press('Upgrade', row('B').box); await wait(); said.again = [$('login').open, take()];
  $('user').value = 'me'; $('password').value = 'better'; $('enter').click(); await wait(); said.then = take();
'''


class Upgrade(Page):
    pages = dict(
        upgrade=(UPGRADE, dict(status=checked(some, few))),
        converted=(CONVERTED, dict(status=checked(converted, playlists(converted, ('1', 'Friday', 0, ''))))),
        olds=(OLDS, dict(status=checked(upgraded, playlists(upgraded, ('1', 'Friday', 0, ''), ('2', 'Empty', 0, ''))), old_versions=olds)),
        twice=(TWICE, dict(status=checked(twice, playlists(twice, ('1', 'Friday', 0, ''), ('2', 'Peak', 0, ''))),
                           old_versions=[dict(new=[r['path'] for r in twice], old=r'D:\Music\U.mp3', size=5 * 2 ** 20, cues=0, why='')])),
        slow=(SLOW, dict(status=checked(upgraded), old_versions=olds)),
        login=(LOGIN, dict(status=checked(some[:1], few), account=dict(name='', share=''))))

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
                  played=[['play', r'D:\DJ\f.wav'], ['play', r'D:\Music\F small.mp3']], use=[['answer', r'D:\Music\F small.mp3', 'use', False]],
                  used=[True, '1 track upgraded. In rekordbox, select it and choose Analyze Track.'])

    def test_undo(self):
        self.says('upgrade', upgraded=['BF', 'was MP3Undo'], refused=[[['undo', r'D:\DJ\B new.wav', ['1']]], 'Close rekordbox first', True],
                  undone=['B fake.mp3', ['All 6', 'Fake 3', 'Not sure 1', 'Upgraded 1'], 'The old one is back'])

    def test_play_the_old_and_the_new_one(self):
        self.says('upgrade', listen=['Play old', 'Play new'], listened=[['play', r'D:\Music\B fake.mp3'], ['play', r'D:\DJ\B new.wav']], no_old=['Play'])
        self.says('converted', listen=['Play'], old_news=False)

    def test_upgrade_all_leaves_out_what_was_taken_back(self):
        self.says('upgrade', just=True, these=[['upgrade', [r'D:\Music\C fake.wav', r'D:\Music\G fake.mp3'], '1']], stop=[['stop_getting_ready']])

    def test_undo_all(self):
        self.says('converted', calm=['Undo', '0', '1'], shown=['HI', 'was WAVUndo'], everywhere=False, first=[r'D:\Music\H.mp3', r'D:\Music\I.mp3'], toast='2 tracks are back as they were')

    def test_the_button_for_the_old_versions(self):
        size = ['Delete 2 old versions, 91 MB', '2 files, 91 MB, for the Recycle Bin. 1 old version with cues stays', False]
        self.says('olds', nowhere=[0, False], button=[1, size, 'PQRST', 'was MP3Undo'], playlist=[2, size], none=False)

    def test_an_old_version_on_the_right(self):
        self.says('olds', right=[[['Delete the old version, 40 MB'], []], [['Delete the old version, 12 MB'], ['The old version has 3 cues.']], [[], ["The old version stays: it's in a playlist again."]], [[], []], 4])

    def test_an_upgraded_track_that_a_gig_converted(self):
        self.says('twice', once=['Delete the old version, 5 MB', '1 file, 5 MB, for the Recycle Bin', 'was MP3Undo', 'Undo'], converted=[['Play old', 'Play new'], True], played=[['play', r'D:\Music\U.mp3']],
                  friday=['V', 'Delete the old version, 5 MB'], under_converted='was FLACUndo', peak=['U', 'Delete the old version, 5 MB'])

    def test_delete_one_with_its_cues(self):
        kinds = ['All 5', 'Upgraded 4']
        self.says('olds', busy=[['Delete 2 old versions, 91 MB', '2 files, 91 MB, for the Recycle Bin. 1 old version with cues stays', True], True],
                  one=[[['delete_old', [r'D:\Music\R.mp3'], True]], 'In the Recycle Bin.', 'PQRST', '', [], kinds, ['Delete 2 old versions, 91 MB', '2 files, 91 MB, for the Recycle Bin', False]])

    def test_delete_all_and_they_stay_in_the_list_for_now(self):
        self.says('olds', all=[[['delete_old', [r'D:\Music\P.mp3', r'D:\Music\Q.mp3'], False]], 'PQRST', '', False, 1, ['All 5', 'Upgraded 2']], later='ST')

    def test_when_the_app_is_asked_about_them(self):
        self.says('olds', elsewhere=1, working=[False, 0, [], False], over=[1, True], undone=1, unreadable=[False, "DJ Helper can't read this"])
        self.says('slow', another=0, before=0)

    def test_login_first_and_then_it_goes_on(self):
        self.says('login', asked=[True, [['upgrade', [r'D:\Music\B fake.mp3'], None]], 'Upgrade'], skip='',
                  goes_on=[False, [['log_in', 'me', 'secret'], ['upgrade', [r'D:\Music\B fake.mp3'], None]], 'Searching'])

    def test_a_refused_login_is_not_tried_again(self):
        self.says('login', wrong=[True, 'Wrong name or password', ''], again=[True, []], then=[['log_in', 'me', 'better'], ['upgrade', [r'D:\Music\B fake.mp3'], None]])


if __name__ == '__main__':
    unittest.main()
