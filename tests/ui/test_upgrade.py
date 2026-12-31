"""python -m unittest - upgrades in the window: how far they are, the doubts, the way back, and the login."""
import unittest

from tests.ui.world import FAKE, OPEN, Page, checked, chips, did, few, playlists, some, track

converted = [track(n, became='Converted', undo=[['1']], lists='1', was=dict(name=n[0] + '.wav', state='good', path=n[0] + '.wav')) for n in ('H.mp3', 'I.mp3')]
upgraded = [track(f'{n} new.wav', became='Replaced', undo=[['1']], lists='1', was=dict(name=f'{n}.mp3', state='low' if n in 'QR' else 'fake', path=rf'D:\Music\{n}.mp3')) for n in 'PQRST']
olds = [dict(new=[rf'D:\Music\{n} new.wav'], old=rf'D:\Music\{n}.mp3', size=size * 2 ** 20, cues=cues, why=why) for n, size, cues, why in (
    ('P', 40, 0, ''), ('Q', 51, 0, ''), ('R', 12, 3, ''), ('S', 7, 0, "It's in a playlist again"))]
# U was upgraded in two playlists, and a gig converted it for one of them
twice = [track('U new.flac', became='Replaced', undo=[['1', '2']], lists='2', was=dict(name='U.mp3', state='fake', path=r'D:\Music\U.mp3')),
         track('V new.aiff', became='Converted', upgraded=True, undo=[['1']], lists='1', was=dict(name='U new.flac', state='good', path=r'D:\Music\U new.flac'))]
TWICE = r'''
  const right = () => [[...$('draw').querySelectorAll('.two button')].map(b => b.textContent), text('draw').includes('Delete the old version, 5 MB')];
  go(acts); await wait(); said.once = [text('bin'), $('bin').title]; go(whole);
  row('V').box.click(); await wait(250); said.converted = right(); take(); press('Play old', $('draw')); said.played = take(); shut();
'''
OLDS = r'''
  const every = () => !!shown($('bin')) && [$('bin').textContent, $('bin').title, $('bin').disabled], old = () => [...$('draw').querySelectorAll('.set')].map(b => b.textContent).filter(t => /old version/.test(t));
  const gone = (...names) => ({ rows: names.map(n => { const { box, homes, kept, ...r } = row(n); return { ...r, became: '', upgraded: false, undo: [], was: null }; }), text: 'In the Recycle Bin.' });
  const start = answers.old_versions, open = async () => { go(whole); go(acts); await wait(); }, inside_ = () => acted.map(a => a.name[0]).join('');
  said.nowhere = [looks, every()];
  await open(); said.button = [looks, every(), inside_()]; press('Done 5'); await wait(); press('All 5'); await wait(); said.once = looks; go(whole); said.back = every(); take(); looks = 0;
  const right = async name => { row(name).box.click(); await wait(250); const x = [old(), [...$('draw').querySelectorAll('p')].map(p => p.textContent).filter(t => /old version/.test(t))]; return x; };
  said.right = [await right('P'), await right('R'), await right('S'), await right('T'), looks];
  await right('R'); answers.delete_old = gone('R'); answers.old_versions = answers.old_versions.filter(o => !o.new[0].includes('R new')); [...$('draw').querySelectorAll('.set')].find(b => /old version/.test(b.textContent)).click();
  said.busy = $('draw').querySelector('.set:last-child').disabled; await wait(); said.one = [take(), text('said'), names(), last('R'), old()]; shut();
  await open(); looks = 0; answers.delete_old = gone('P', 'Q'); answers.old_versions = answers.old_versions.slice(2); $('bin').click(); said.waits = every()[2]; $('bin').click(); await wait(); said.all = [take(), text('said'), inside_(), every(), looks, kinds()];
  go(whole); looks = 0; await right('S'); said.elsewhere = looks; shut();
  answers.getting_ready = { state: 'working', text: '', playlist: '1', goal: { sound: '320+', into: 'copy' }, folder: 'x', tracks: [], total: 1, done: 0 }; answers.old_versions = start; await follow(); await open(); looks = 0; go(whole); await right('S'); said.working = [every(), looks, old(), text('draw').includes('old version')];
  answers.getting_ready = { state: 'done', tracks: [] }; await follow(); await wait(); said.over = [looks, $('draw').textContent.includes("The old version stays: it's in a playlist again.")]; shut();
  await open(); looks = 0; answers.undo = []; await takeBack([row('T')]); await wait(); said.undone = looks;
  answers.old_versions = "DJ Helper can't read this"; await open(); said.unreadable = [every(), text('said')];
  const one = n => ({ ...start[1], new: [`D:\\Music\\${n} new.wav`], old: `D:\\Music\\${n}.mp3` }); answers.old_versions = [{ ...one('S'), doubt: 'May be another version' }, one('T')]; await open(); said.doubt = [every(), []]; go(whole); await right('S'); said.doubt[1].push(text('draw').includes('The new one may be another version.')); take(); [...$('draw').querySelectorAll('.set')].find(b => /old version/.test(b.textContent)).click(); await wait(); said.doubt[1].push(take()); shut();
'''
SLOW = r'''
  let let_go; const ask = window.pywebview.api; let first = true;
  window.pywebview.api = new Proxy({}, { get: (_, name) => name === 'old_versions' && first ? () => { first = false; return new Promise(done => let_go = () => done(answers.old_versions)); } : ask[name] });
  go(acts); await wait(); begin(); await wait(200); let_go(); await wait(); said.another = olds.length;
  first = true; go(acts); await wait(); answers.delete_old = { rows: [], text: 'x' }; const stale = let_go; olds = [answers.old_versions[0]]; discard(olds, false); answers.old_versions = []; await wait(); stale(); await wait(); said.before = olds.length;
'''
UPGRADE = r'''
  const job = (name, state, text = '', ask = '', new_ = '') => ({ path: `D:\\Music\\${name}`, do: 'find', state, text, ask, new: new_ });
  const works = (tracks, more) => { answers.getting_ready = { state: 'working', text: '', playlist: '1', login: false, tracks, ...more }; };
  const swapped = (name, to, more) => { const r = row(name); return { old: r.path, rows: [{ ...plainOf(r), away: true, lists: [] }, { ...plainOf(r), path: `D:\\DJ\\${to}`, name: to, state: 'good', bars: '3', verdict: 'OK', claims: 'WAV lossless', kbps: 1411, became: 'Replaced', upgraded: true, undo: [r.lists], was: { name: r.name, state: r.state, path: r.path }, ...more }] }; };
  const plainOf = r => { const { box, job, homes, kept, words, ...x } = r; return x; };
  list('Friday').click(); press('Fake 3');
  works([job('B fake.mp3', 'looking', 'Searching')]);
  press('Upgrade', row('B').box); await wait(); said.one = [take(), last('B'), last('C'), text('head').includes('Stop'), text('up'), names()];
  works([job('B fake.mp3', 'downloading', 'Downloading 45%'), job('C fake.wav', 'looking', 'Waiting 20 seconds')]);
  press('Upgrade', row('C').box); await wait(); said.joined = [take(), last('B'), last('C'), beside('Friday'), beside('Empty')];
  const top = names(), height = row('B').box.offsetHeight;
  answers.changed = [swapped('B', 'B new.wav')]; works([job('C fake.wav', 'checking')]);
  await wait(1200); said.swapped = [names() === top, row('B').name, last('B'), kinds(), beside('Friday'), row('B').box.offsetHeight === height, last('C')];
  works([job('C fake.wav', 'checking')], { state: 'rekordbox', text: OPEN });
  await wait(1200); said.open = [text('banner'), $('banner').classList.contains('warn')];
  list('All tracks').click(); said.everywhere = text('banner').startsWith('Close rekordbox'); list('Friday').click(); press('Fake 2'); said.away = names();
  works([job('C fake.wav', 'ready', 'Nobody has a better one'), job('F small.mp3', 'ask', 'May be another version. Listen before you use it', 'new', 'D:\\DJ\\f.wav')], { state: 'almost' });
  await wait(1200); said.over = [last('C').startsWith('No better one found'), text('banner'), text('said'), text('head').includes('Stop'), kinds()];
  press('All 6'); row('B').box.click(); await wait(); said.just = text('draw').includes('In rekordbox, select it and choose Analyze Track.'); shut();
  press('Not sure 2'); said.doubt = [names(), last('F'), row('F').box.children[1].firstChild.className, row('F').box.lastChild.title];
  row('F').box.click(); await wait(); said.both = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); press('Play new', $('draw')); press('Play old', $('draw')); said.played = take(); shut();
  works([job('F small.mp3', 'checking')]); answers.answer = { rows: [], gig: true }; press('Use new', row('F').box); await wait(); said.use = take();
  answers.changed.push(swapped('F', 'F new.wav')); answers.getting_ready = { state: 'done', tracks: [] }; await wait(1200); said.used = [last('F').includes('Undo'), text('said')];
  answers.undo = 'Close rekordbox first'; list('Friday').click(); said.upgraded = [last('B'), last('F')];
  row('B').box.click(); await wait(); said.listen = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); press('Play old', $('draw')); press('Play new', $('draw')); said.listened = take();
  const was = row('B').was; was.path = ''; info.shows = ''; info(); said.no_old = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); was.path = 'D:\\Music\\B fake.mp3'; shut();
  press('Undo', row('B').box); await wait(); said.refused = [take(), text('said'), last('B').includes('Undo')];
  const old = { ...answers.status.results.find(r => r.name[0] === 'B'), tried: 'You kept the old one' };
  answers.undo = [{ ...plainOf(row('B')), away: true, lists: [], undo: [], upgraded: false, became: '' }, old];
  press('Undo', row('B').box); await wait(); said.undone = [row('B').name, kinds(), text('said'), last('B')]; take();
  press('Fake 3'); works([]); press('Upgrade 1'); await wait(); said.these = take();
'''
CONVERTED = r'''
  const sees = () => getComputedStyle(row('H').box.querySelector('.last .pill').parentNode).opacity; said.calm = [last('H'), sees()];
  row('H').box.click(); await wait(); said.old_news = text('draw').includes('Analyze Track'); said.listen = [...$('draw').querySelectorAll('.two button')].map(b => b.textContent); shut();
'''
LOGIN = r'''
  answers.upgrade = 'login'; press('Fake 1'); press('Upgrade 1'); await wait(); said.asked = [$('login').open, take(), last('B')]; said.skip = text('skip');
  $('user').value = 'me'; $('password').value = 'secret'; answers.upgrade = ''; answers.getting_ready = { state: 'working', text: '', playlist: null, login: false, tracks: [{ path: all[0].path, do: 'find', state: 'looking', text: '', ask: '', new: '' }] };
  $('enter').click(); await wait(); said.goes_on = [$('login').open, take(), last('B')];
  answers.getting_ready = { state: 'failed', text: 'Wrong name or password', login: true, tracks: [] }; await wait(1200); said.wrong = [$('login').open, $('wrong').textContent, $('password').value]; take();
  $('cancel').click(); press('Upgrade', row('B').box); await wait(); said.again = [$('login').open, take()];
  $('user').value = 'me'; $('password').value = 'better'; $('enter').click(); await wait(); said.then = take();
'''

NOBODY, LOSSLESS, KEPT = 'Nobody has a better one', 'Nobody has it lossless', 'You kept the old one'
tried = [track('B fake.mp3', FAKE, level=160, lists='1', tried=NOBODY), track('C fake.mp3', FAKE, level=160, lists='1', tried=KEPT), track('D fake.mp3', FAKE, level=160, lists='1', tried=''),
         track('E good.mp3', lists='1', tried=LOSSLESS), track('F fake.mp3', FAKE, level=160, lists='2', tried=NOBODY), track('X real.wav', claims='WAV lossless', kbps=1411, lists='3', tried='')]
TRIED = r'''
  const up = () => [text('up'), $('up').title], opacity = name => [...row(name).box.lastChild.children].map(e => getComputedStyle(e).opacity);
  said.first = [up()[0], ...['B', 'C', 'D', 'E'].map(last)]; said.calm = [opacity('B'), opacity('C')];
  press('320 1'); said.lossless = up(); press('All 6');
  list('Other').click(); said.none = up(); list('Real').click(); said.nothing = up(); list('All tracks').click();
  const says = async (name, what, state, bars) => { answers.answer = { rows: [{ path: row(name).path, said: what, state, bars }] }; await answer(row(name), what); };
  await says('B', 'fake', 'fake', '1'); said.fake = [up()[0], last('B')];
  await says('C', 'good', 'good', '2'); said.good = [up()[0]]; press('320 2'); said.lossless_now = up()[0]; press('All 6');
  const job = (name, state, text = '', ask = '') => ({ path: row(name).path, do: 'find', state, text, ask, new: ask && 'x' });
  answers.getting_ready = { state: 'working', text: '', playlist: null, login: false, tracks: [job('F', 'looking', 'Searching'), job('E', 'ask', 'May be another version', 'new')] };
  await follow(); said.running = [last('F'), last('E'), up()[0]];
  await says('E', 'fake', 'fake', '1'); said.stays = last('E');
  begin(); await wait(100); said.again = [last('F'), last('E'), last('C')];
'''
AFTER_A_GIG = r'''
  said.before = text('up'); said.old = last('D'); const tracks = [{ path: row('B').path, do: 'find', state: 'looking', text: '', ask: '', new: '' }], gig = { text: '', playlist: '1', name: 'Friday', goal: { sound: '320+', player: '', into: 'copy' }, folder: '', login: false, done: 0, total: 1, tracks };
  answers.getting_ready = { ...gig, state: 'working' }; await follow(); said.during = [text('up'), last('B')];
  answers.tried = { [row('B').path]: 'Nobody has a better one', [row('C').path]: 'You kept the old one' }; answers.getting_ready = { ...gig, state: 'done' };
  await follow(); await wait(); said.after = [text('up'), last('B'), last('C'), last('D')];
'''


class Upgrade(Page):
    pages = dict(
        upgrade=(UPGRADE, dict(status=checked(some, few))),
        converted=(CONVERTED, dict(status=checked(converted, playlists(converted, ('1', 'Friday', 0, ''))))),
        olds=(OLDS, dict(status=checked(upgraded, playlists(upgraded, ('1', 'Friday', 0, ''), ('2', 'Empty', 0, ''))), old_versions=olds)),
        twice=(TWICE, dict(status=checked(twice, playlists(twice, ('1', 'Friday', 0, ''), ('2', 'Peak', 0, ''))),
                           old_versions=[dict(new=[r['path'] for r in twice], old=r'D:\Music\U.mp3', size=5 * 2 ** 20, cues=0, why='')])),
        slow=(SLOW, dict(status=checked(upgraded), old_versions=olds)),
        tried=(TRIED, dict(status=checked(tried, playlists(tried, ('1', 'Friday', 0, ''), ('2', 'Other', 0, ''), ('3', 'Real', 0, ''))))),
        after_a_gig=(AFTER_A_GIG, dict(status=checked([dict(r, tried=NOBODY if r['name'][0] == 'D' else '') for r in tried], playlists(tried, ('1', 'Friday', 0, ''))))),
        login=(LOGIN, dict(status=checked(some[:1], few), account=dict(name='', share=''))))

    def test_upgrade_one(self):
        self.says('upgrade', one=[[['upgrade', [r'D:\Music\B fake.mp3'], '1']], 'Searching', 'Upgrade', False, 'Upgrade 2', 'BCG'])

    def test_another_one_joins(self):
        self.says('upgrade', joined=[[['upgrade', [r'D:\Music\C fake.wav'], '1']], '45%', 'Waiting', '3 1', ''])

    def test_a_replaced_track_stays_until_another_list(self):
        self.says('upgrade', swapped=[True, 'B new.wav', 'Undo', chips('All 6', 'Fake 2', 'Not sure 1', 'Below 320 1', '320 1', 'Lossless 1'), '2 1', True, 'Checking'], away='CG')

    def test_rekordbox_is_open(self):
        self.says('upgrade', open=[OPEN + 'Stop', True], everywhere=True)

    def test_a_doubt(self):
        self.says('upgrade', over=[True, '', '1 track upgraded. In rekordbox, select it and choose Analyze Track. 1 needs your ears: look in Activity.', False,
                                   chips('All 6', 'Fake 2', 'Not sure 2', '320 1', 'Lossless 1')],
                  doubt=['DF', 'Use newKeep old', 'st unsure', 'May be another version. Listen before you use it'], both=['Play old', 'Play new', 'Use new', 'Keep old'],
                  played=[['play', r'D:\DJ\f.wav'], ['play', r'D:\Music\F small.mp3']], use=[['answer', r'D:\Music\F small.mp3', 'use', False]],
                  used=[True, '1 track upgraded. In rekordbox, select it and choose Analyze Track.'])

    def test_undo(self):
        self.says('upgrade', upgraded=['Undo', 'Undo'], refused=[[['undo', r'D:\DJ\B new.wav', ['1']]], 'Close rekordbox first', True],
                  undone=['B fake.mp3', chips('All 6', 'Fake 3', 'Not sure 1', '320 1', 'Lossless 1'), 'The old one is back', 'You kept the old oneUpgrade'])

    def test_play_the_old_and_the_new_one(self):
        self.says('upgrade', listen=['Play old', 'Play new'], listened=[['play', r'D:\Music\B fake.mp3'], ['play', r'D:\DJ\B new.wav']], no_old=['Play'])
        self.says('converted', listen=['Play'], old_news=False)

    def test_the_button_leaves_out_what_was_taken_back_and_what_nobody_has(self):
        self.says('upgrade', just=True, these=[['upgrade', [r'D:\Music\G fake.mp3'], '1']])

    def test_what_nobody_had_or_was_kept_on_another_day_does_not_count(self):
        self.says('tried', first=['Upgrade 1', 'No better one foundUpgrade', 'You kept the old oneUpgrade', 'Upgrade', 'Nobody has it losslessUpgrade'], calm=[['1', '0'], ['1', '0']])

    def test_why_there_is_nothing_to_upgrade(self):
        nobody = ['Upgrade 0', 'Nobody had a better one, or you kept the old one']
        self.says('tried', lossless=nobody, none=nobody, nothing=['Upgrade 0', 'Nothing to upgrade here'])

    def test_good_or_fake_makes_it_count_again(self):
        self.says('tried', fake=['Upgrade 2', ''], good=['Upgrade 2'], lossless_now='Upgrade 1')

    def test_what_a_gig_found_out_counts_right_away(self):
        """Also when it found what nobody had before."""
        self.says('after_a_gig', old='No better one foundUpgrade', before='Upgrade 3', during=['Upgrade 3', 'Upgrade'], after=['Upgrade 2', 'No better one foundUpgrade', 'You kept the old oneUpgrade', 'Upgrade'])

    def test_an_upgrade_that_works_on_it_says_more(self):
        self.says('tried', running=['Searching', 'Use newKeep old', 'Upgrade 2'], stays='Use newKeep old', again=['Searching', 'Use newKeep old', 'You kept the old oneUpgrade'])

    def test_undo_only_shows_under_the_mouse(self):
        self.says('converted', calm=['Undo', '0'])

    def test_the_button_for_the_old_versions(self):
        size = ['Delete 2 old versions, 91 MB', '2 files, 91 MB, for the Recycle Bin. 1 old version with cues stays', False]
        self.says('olds', nowhere=[0, False], button=[1, size, 'PQRST'], once=1, back=False)

    def test_an_old_version_on_the_right(self):
        self.says('olds', right=[[['Delete the old version, 40 MB'], []], [['Delete the old version, 12 MB'], ['The old version has 3 cues.']], [[], ["The old version stays: it's in a playlist again."]], [[], []], 4])

    def test_an_upgraded_track_that_a_gig_converted(self):
        self.says('twice', once=['Delete the old version, 5 MB', '1 file, 5 MB, for the Recycle Bin'], converted=[['Play old', 'Play new'], True], played=[['play', r'D:\Music\U.mp3']])

    def test_delete_one_with_its_cues(self):
        self.says('olds', busy=True, one=[[['delete_old', [r'D:\Music\R.mp3'], True, False]], 'In the Recycle Bin.', 'PQRST', 'Upgrade', []])

    def test_delete_all_of_them(self):
        self.says('olds', waits=True, all=[[['delete_old', [r'D:\Music\P.mp3', r'D:\Music\Q.mp3'], False, False]], 'In the Recycle Bin.', 'ST', False, 1, did('All 2', 'Done 2')])

    def test_the_new_one_may_be_another_version(self):
        """The button for all leaves it out, and the one on the right says it and takes it."""
        said = '1 file, 51 MB, for the Recycle Bin. 1 old version stays, because the new one may be another version'
        self.says('olds', doubt=[['Delete the old version, 51 MB', said, False], [True, [['delete_old', [r'D:\Music\S.mp3'], False, True]]]])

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
