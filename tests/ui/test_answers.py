"""python -m unittest - Good and Fake: in the row, on the right, and in the text at the bottom."""
import unittest

from tests.ui.world import CHECK, FAKE, GIG, SIZES, Page, checked, chips, playlists, some, track

rows = [*some, track('H maybe.mp3', CHECK, level=192, lists='1'), track('S stops.mp3', stops=20, lists='1'),
        track('U maybe.mp3', CHECK, level=192, lists='1', became='Converted', undo=[['1']], was=dict(name='U.wav', state='unsure'))]
SAYS = GIG + r'''
  const reply = (name, said, state, bars, more) => { answers.answer = { rows: [{ path: path(name), said, state, bars }], ...more }; }, tally_ = () => [beside('Friday'), kinds()];
  const mark_ = name => row(name).box.children[1].firstChild.className, shy = name => getComputedStyle(row(name).box.querySelector('.shy')).opacity;
  const right = () => shown($('draw')) && [$('draw').querySelector('.say span:last-child').textContent, [...$('draw').querySelectorAll('button')].filter(shown).map(b => b.textContent)];
'''
ROW = SAYS + r'''
  list('Friday').click(); said.all = [last('D'), last('E'), shy('D')];
  press('Not sure 3'); said.before = [names(), shy('H'), tally_()];
  const [good, fake] = row('D').box.querySelectorAll('.last button'); row('D').box.focus(); said.tab = [good.tabIndex, fake.tabIndex, row('H').box.querySelector('.last button').tabIndex];
  reply('D', 'good', 'good', '2'); good.focus(); good.click(); await wait();
  said.good = [take(), names(), mark_('D'), last('D'), document.activeElement === row('D').box, tally_(), text('said')]; render(); said.stays = names();
  key('ArrowDown'); said.next = document.activeElement === row('H').box;
  reply('H', 'fake', 'fake', '1'); press('Fake', row('H').box); await wait(); said.fake = [take(), names(), mark_('H'), tally_(), text('said')];
  said.no_upgrade = [last('H'), lastOf(row('H'))[0]];
  answers.answer = 'It is busy'; press('Undo', $('said')); await wait(); said.busy = [take()[0], mark_('H'), text('said')]; say('You did', 8000, () => answer(row('H'), '')); 
  reply('H', '', 'unsure', 'q1'); press('Undo', $('said')); await wait(); said.back = [take(), text('said'), last('H'), tally_()];
  answers.answer = { rows: [] }; press('Good', row('H').box); await wait(); said.cannot = [take(), text('said'), last('H')];
  list('All tracks').click(); press('Not sure 2'); said.later = names();
  said.quiet = [working(), text('halt'), text('banner'), text('head').includes('Stop')];
  works('done', []); await follow(); reply('U', 'good', 'good', '2'); go(whole); press('Good', row('U').box); await wait(); said.after = text('said');
  reply('H', 'fake', 'fake', '1'); press('Fake', row('H').box); await wait(); said.just = last('H'); list('Friday').click(); said.upgrade = last('H');
  renew(row('H'), [{ ...row('H'), away: true }, { ...row('H'), name: 'X.aiff', path: 'X', state: 'good', became: 'Converted', undo: [['1']], was: { name: 'H.wav' } }]); said.converted_now = last('X');
'''
RIGHT = SAYS + r'''
  row('D').box.click(); said.unsure = right(); reply('D', 'fake', 'fake', '1'); press('Fake', $('draw')); await wait(); said.fake = [take(), right(), shown($('draw').querySelector('.go'))];
  reply('D', '', 'unsure', 'q1'); press('Undo', $('draw')); await wait(); said.back = [take(), right()[0], text('said')];
  row('B').box.click(); said.bad = right(); reply('B', 'good', 'good', '2'); press("No, it's good", $('draw')); await wait(); said.good = [take(), right(), last('B'), tally_()];
  row('S').box.click(); said.stops = right()[1]; row('E').box.click(); said.fine = right()[1]; row('U').box.click(); said.undo = right()[1];
  renew(row('B'), [{ ...row('B'), said: '', state: 'fake', bars: '1', became: 'Converted', undo: [['1']], was: { name: 'B.wav', state: 'fake', path: 'B.wav' } }]); row('B').box.click(); said.still_bad = [last('B'), right()[1]];
  begun({}); works('working', [job(path('C'), 'looking')], { goal: { sound: 'upgrade' } }); await follow(); row('C').box.click(); said.busy = right()[1];
'''
IN_GIG = SAYS + r'''
  list('Friday').click(); works('almost', [job(path('D'), 'ask', 'Nobody knows', 'sound'), job(path('H'), 'ask', 'Nobody knows', 'sound')]); await follow(); await open();
  reply('D', 'fake', 'fake', '1', { gig: true }); works('working', [job(path('D'), 'looking'), job(path('H'), 'ask', 'Nobody knows', 'sound')]); press('Fake', line(0)); await wait();
  said.behind = [take(), mark_('D'), text('said'), tally_()[1], box()[1]];
  $('gigClose').click(); await wait(); works('almost', [job(path('H'), 'ask', 'Nobody knows', 'sound')]); await follow(); said.waits = [text('toGig'), working()];
  answers.answer = { rows: [] }; press('Good', row('U').box); await wait(); said.other = working(); take();
  reply('H', 'good', 'good', '2', { gig: true }); works('working', [job(path('H'), 'converting')]); press('Good', row('H').box); await wait(); said.goes_on = [take(), working(), text('said')];
  reply('U', 'fake', 'fake', '1', { login: true }); answers.account.name = ''; works('almost', [job(path('U'), 'ask', 'x', 'sound')]); await follow(); press('Fake', row('U').box); await wait(); said.login = [$('login').open, mark_('U'), text('skip')];
  said.sounds = [sounds({ ...row('B'), said: 'fake' }), sounds(row('B'))];
'''
# close() tells the page with the next picture, which may never come in a window that nobody sees. So these steps say it themselves
UNDO = SAYS + r'''
  const D_ = job(path('D'), 'ask', 'Nobody knows', 'sound'), mine_ = () => $('said').querySelector('button');
  const seen_ = () => { const b = mine_()?.getBoundingClientRect(); return !!b && document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) === mine_(); };
  list('Friday').click(); works('almost', [D_]); await follow(); await open();
  reply('D', 'good', 'good', '2', { gig: true }); works('done', [job(path('D'), 'ready')]); press('Good', line(0)); await wait(); said.ready = [box()[1].slice(0, 9), text('said'), seen_(), mine_().tabIndex]; take();
  reply('D', '', 'unsure', 'q1', { gig: true }); works('almost', [D_]); press('Undo', $('said')); await wait();
  said.back = [take(), box()[1], text('said'), document.activeElement.id, text('toGig'), mark_('D')];
  reply('D', 'fake', 'fake', '1', { gig: true }); works('done', [job(path('D'), 'ready')]); press('Fake', line(0)); await wait();
  answers.answer = 'The new one is there'; press('Undo', $('said')); await wait(); said.cannot = [text('said'), box()[1].slice(0, 9), mark_('D')];
  $('gigClose').click(); await wait(); say('Hello'); said.closed = [text('said'), $('window').contains($('said'))]; await open(); key('Escape'); $('gig').close(); $('gig').dispatchEvent(new Event('close')); said.escape = $('window').contains($('said'));
'''
LOGIN = SAYS + r'''
  const D_ = job(path('D'), 'ask', 'Nobody knows', 'sound'), fake_ = async () => { reply('D', 'fake', 'fake', '1', { login: true }); press('Fake', line(0)); await wait(); };
  answers.account.name = ''; list('Friday').click(); works('almost', [D_]); await follow(); await open();
  await fake_(); said.first = [$('login').open, mark_('D'), text('said')]; $('cancel').click(); $('login').dispatchEvent(new Event('close')); await wait(); said.closed = [text('said'), box()[1], [...line(0).querySelectorAll('button')].some(b => b.disabled)];
  await fake_(); take(); reply('D', 'fake', 'fake', '1', { gig: true }); works('done', [job(path('D'), 'ready')]); $('skip').click(); await wait(); said.skip = [take(), text('said')];
  works('almost', [D_]); await follow(); await fake_(); take(); reply('D', 'fake', 'fake', '1', { gig: true }); $('user').value = 'me'; $('password').value = 'x'; $('enter').click(); await wait(); said.enter = [take().at(-1), text('said')];
'''
ROOM = SAYS + r'''
  list('Friday').click(); const many_ = all.concat(all, all).map(r => job(r.path, 'ask', 'It only rarely reaches 19.6 kHz', 'sound')); works('almost', many_); await follow(); await open(); reply('D', 'good', 'good', '2', { gig: true }); press('Good', line(0)); await wait();
  const list_ = $('gigBody').querySelector('.many'), top_ = $('said').getBoundingClientRect().top; list_.scrollTop = 1e6; const last_ = [...list_.querySelectorAll('.pill')].at(-1).getBoundingClientRect();
  said.scrolls = list_.scrollHeight > list_.clientHeight; said.free = last_.bottom <= top_; said.where = [last_.bottom, top_];
'''
COPIED = SAYS + r'''
  copy(COPY).button.click(); await wait(); said.row = rows.map(r => r.box.lastChild.textContent); rows[0].box.click(); await wait(); said.unsure = right()[1]; rows[1].box.click(); await wait(); said.said = right();
  await open(); said.list = $('gigBody').textContent.includes("you said it's fake");
'''
copied = [{k: v for k, v in track(n, v, lists='', level=320, **more).items() if k not in ('lists', 'undo')} for n, v, more in (
    ('D maybe.mp3', CHECK, {}), ('H maybe.mp3', FAKE, dict(said='good')), ('J maybe.mp3', CHECK, dict(said='fake')))]


class Answers(Page):
    given = dict(status=checked(rows, playlists(rows, ('1', 'Friday', 0, ''))))
    pages = dict(row=(ROW, given), right=(RIGHT, given), gig=(IN_GIG, given), undo=(UNDO, given), login=(LOGIN, given), small=(ROOM, dict(given, size=SIZES[0])), usual=(ROOM, dict(given, size=SIZES[1])),
                 copy=(COPIED, dict(given, copies=[dict(folder='Friday (CDJ-2000)', playlist='1', when=1, tracks=3, size=1, state='')], copy_tracks=copied)))
    D, H = r'D:\Music\D maybe.mp3', r'D:\Music\H maybe.mp3'

    def test_only_a_track_that_nobody_is_sure_about_has_the_buttons(self):
        self.says('row', all=['GoodFake', 'Upgrade', '0'])

    def test_they_are_always_there_under_not_sure(self):
        self.says('row', before=['DHU', '1', ['4 3', chips('All 9', 'Fake 4', 'Not sure 3', 'Below 320 1', '320 1')]])

    def test_with_the_keyboard(self):
        self.says('row', tab=[0, 0, -1], next=True)

    def test_good(self):
        self.says('row', good=[[['answer', self.D, 'good', False]], 'DHU', 'st good', '', True, ['4 2', chips('All 9', 'Fake 4', 'Not sure 2', 'Below 320 1', '320 2')], "You said it's good.Undo"])

    def test_fake(self):
        self.says('row', fake=[[['answer', self.H, 'fake', False]], 'DHU', 'st fake', ['5 1', chips('All 9', 'Fake 5', 'Not sure 1', 'Below 320 1', '320 2')], "You said it's fake.Undo"])

    def test_undo_in_the_text_at_the_bottom(self):
        self.says('row', back=[[['answer', self.H, '', False]], '', 'GoodFake', ['4 2', chips('All 9', 'Fake 4', 'Not sure 2', 'Below 320 1', '320 2')]])

    def test_nothing_happens_when_it_can_not_be_marked(self):
        self.says('row', cannot=[[['answer', self.H, 'good', False]], '', 'GoodFake'])

    def test_no_other_button_comes_where_one_was_just_pressed(self):
        self.says('row', no_upgrade=['', 'can'], just='', upgrade='Upgrade', converted_now='Undo')

    def test_it_can_not_be_taken_back_now(self):
        self.says('row', busy=[['answer', self.H, '', False], 'st fake', 'It is busy'])

    def test_it_stays_until_another_list(self):
        self.says('row', stays='DHU', later='HU')

    def test_no_run_seems_to_start(self):
        self.says('row', quiet=[False, '', '', False], after="You said it's good.Undo")       # and not again that the last gig is ready

    def test_the_right_side_when_nobody_is_sure(self):
        self.says('right', unsure=['Says 320, maybe only 192', ['', 'Play', 'Good', 'Fake', 'Show the file']],
                  fake=[[['answer', self.D, 'fake', False]], ["You said it's fake", ['', 'Play', 'Upgrade', 'Undo', 'Show the file']], True],
                  back=[[['answer', self.D, '', False]], 'Says 320, maybe only 192', ''])

    def test_a_fake_that_is_good(self):
        self.says('right', bad=['Says 320, sounds like 160', ['', 'Play', 'Upgrade', "No, it's good", 'Show the file']],
                  good=[[['answer', r'D:\Music\B fake.mp3', 'good', False]], ["You said it's good", ['', 'Play', 'Upgrade', 'Undo', 'Show the file']], '', ['3 3', chips('All 9', 'Fake 3', 'Not sure 3', 'Below 320 1', '320 2')]])

    def test_where_there_is_nothing_to_say(self):
        self.says('right', stops=['', 'Play', 'Upgrade', 'Show the file'], fine=['', 'Play', 'Upgrade', 'Show the file'], busy=['', 'Play', 'Show the file'],
                  undo=['', 'Play', 'Good', 'Fake', 'Undo, put the old one back', 'Show the file'])

    def test_a_converted_track_that_is_still_a_fake(self):
        self.says('right', still_bad=['Upgrade', ['', 'Play', 'Upgrade', 'Undo, put the old one back', "No, it's good", 'Show the file']])

    def test_the_list_behind_the_gig(self):
        self.says('gig', behind=[[['answer', self.D, 'fake', False]], 'st fake', "You said it's fake.Undo", chips('All 9', 'Fake 5', 'Not sure 2', 'Below 320 1', '320 1'),
                                 'Almost?D maybeSearching?H maybeNobody knowsGoodFake'])

    def test_an_answer_in_the_list_lets_the_gig_go_on(self):
        self.says('gig', waits=['Almost', False], other=False, goes_on=[[['answer', self.H, 'good', False]], True, "You said it's good.Undo"], login=[True, 'st fake', 'Skip'])

    def test_undo_over_the_export_window(self):
        self.says('undo', ready=['Gig-ready', "You said it's good.Undo", True, 0],
                  back=[[['answer', self.D, '', False]], 'Almost?D maybeNobody knowsGoodFake', '', 'gigClose', 'Almost', 'st unsure'],
                  cannot=['The new one is there', 'Gig-ready', 'st fake'], closed=['Hello', True], escape=True)

    def test_fake_without_a_login(self):
        self.says('login', first=[True, 'st fake', ''], closed=["You said it's fake.Undo", 'Almost?D maybeNobody knowsGoodFake', False],
                  skip=[[['answer', self.D, 'fake', True]], "You said it's fake. Friday gets ready without Soulseek.Undo"],
                  enter=[['answer', self.D, 'fake', False], "You said it's fake.Undo"])

    def test_the_line_never_covers_a_question(self):
        for size in ('small', 'usual'):
            self.says(size, scrolls=True, free=True)

    def test_what_the_last_page_says(self):
        self.says('gig', sounds=["you said it's fake", 'sounds like 160'])
        self.says('copy', list=True)

    def test_a_copy_has_no_buttons_for_it(self):
        self.says('copy', row=['', '', ''], unsure=['', 'Play', 'Show the file'], said=["You said it's good", ['', 'Play', 'Show the file']])


if __name__ == '__main__':
    unittest.main()
