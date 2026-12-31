"""python -m unittest - Good and Fake: in the row, on the right, and in the text at the bottom."""
import unittest

from tests.window.world import CHECK, FAKE, GIG, Page, checked, playlists, some, track

rows = [*some, track('H maybe.mp3', CHECK, level=192, lists='1'), track('S stops.mp3', stops=20, lists='1'),
        track('U maybe.mp3', CHECK, level=192, lists='1', became='Converted', undo=[['1']], was=dict(name='U.wav', state='unsure'))]
SAYS = GIG + r'''
  const reply = (name, said, state, bars) => { answers.answer = [{ path: path(name), said, state, bars }]; }, numbers_ = () => [list('Friday').lastChild.textContent, kinds()];
  const mark_ = name => row(name).box.children[1].firstChild.className, shy = name => getComputedStyle(row(name).box.querySelector('.shy')).opacity;
  const right = () => shown($('draw')) && [$('draw').querySelector('.say span:last-child').textContent, [...$('draw').querySelectorAll('button')].filter(shown).map(b => b.textContent)];
'''
ROW = SAYS + r'''
  list('Friday').click(); said.all = [last('D'), last('E'), shy('D')];
  press('Not sure 3'); said.before = [names(), shy('H'), numbers_()];
  const [good, fake] = row('D').box.querySelectorAll('.last button'); row('D').box.focus(); said.tab = [good.tabIndex, fake.tabIndex, row('H').box.querySelector('.last button').tabIndex];
  reply('D', 'good', 'good', '2'); good.focus(); good.click(); await wait();
  said.good = [take(), names(), mark_('D'), last('D'), document.activeElement === row('D').box, numbers_(), text('said')]; render(); said.stays = names();
  key('ArrowDown'); said.next = document.activeElement === row('H').box;
  reply('H', 'fake', 'fake', '1'); press('Fake', row('H').box); await wait(); said.fake = [take(), names(), mark_('H'), numbers_(), text('said')];
  said.no_upgrade = [last('H'), lastOf(row('H'))[0]];
  answers.answer = 'It is busy'; press('Undo', $('said')); await wait(); said.busy = [take()[0], mark_('H'), text('said')]; say('You did', 8000, () => answer(row('H'), '')); 
  reply('H', '', 'unsure', 'q1'); press('Undo', $('said')); await wait(); said.back = [take(), text('said'), last('H'), numbers_()];
  answers.answer = []; press('Good', row('H').box); await wait(); said.cannot = [take(), text('said'), last('H')];
  list('All tracks').click(); press('Not sure 2'); said.later = names();
  press('Converted 1'); said.converted = last('U');
  said.quiet = [working(), text('halt'), text('banner'), text('head').includes('Stop')];
  works('done', []); await follow(); reply('U', 'good', 'good', '2'); go(whole); press('Good', row('U').box); await wait(); said.after = text('said');
  reply('H', 'fake', 'fake', '1'); press('Fake', row('H').box); await wait(); said.just = last('H'); list('Friday').click(); said.upgrade = last('H');
  renew(row('H'), [{ ...row('H'), away: true }, { ...row('H'), name: 'X.aiff', path: 'X', state: 'good', became: 'Converted', undo: [['1']], was: { name: 'H.wav' } }]); said.converted_now = last('X');
'''
RIGHT = SAYS + r'''
  row('D').box.click(); said.unsure = right(); reply('D', 'fake', 'fake', '1'); press('Fake', $('draw')); await wait(); said.fake = [take(), right(), shown($('draw').querySelector('.go'))];
  reply('D', '', 'unsure', 'q1'); press('Undo', $('draw')); await wait(); said.back = [take(), right()[0], text('said')];
  row('B').box.click(); said.bad = right(); reply('B', 'good', 'good', '2'); press("No, it's good", $('draw')); await wait(); said.good = [take(), right(), last('B'), numbers_()];
  row('S').box.click(); said.stops = right()[1]; row('E').box.click(); said.fine = right()[1]; row('U').box.click(); said.undo = right()[1];
  renew(row('B'), [{ ...row('B'), said: '', state: 'fake', bars: '1', became: 'Converted', undo: [['1']], was: { name: 'B.wav', state: 'fake', path: 'B.wav' } }]); row('B').box.click(); said.still_bad = [last('B'), right()[1]]; go(at, 'conv'); said.under_converted = last('B'); go(at);
  begun({}); works('working', [job(path('C'), 'looking')], { goal: { sound: 'upgrade' } }); await follow(); row('C').box.click(); said.busy = right()[1];
'''
IN_GIG = SAYS + r'''
  list('Friday').click(); works('almost', [job(path('D'), 'ask', 'Nobody knows', 'sound'), job(path('H'), 'ask', 'Nobody knows', 'sound')]); await follow(); await open();
  reply('D', 'fake', 'fake', '1'); works('working', [job(path('D'), 'looking'), job(path('H'), 'ask', 'Nobody knows', 'sound')]); press('Fake', line(0)); await wait();
  said.behind = [take(), mark_('D'), text('said'), numbers_()[1], box()[1]];
  $('gigClose').click(); await wait(); works('almost', [job(path('H'), 'ask', 'Nobody knows', 'sound')]); await follow(); said.waits = [text('toGig'), working()];
  answers.answer = []; press('Good', row('U').box); await wait(); said.other = working(); take();
  reply('H', 'good', 'good', '2'); works('working', [job(path('H'), 'converting')]); press('Good', row('H').box); await wait(); said.goes_on = [take(), working(), text('said')];
  answers.answer = 'login'; answers.account.name = ''; works('almost', [job(path('U'), 'ask', 'x', 'sound')]); await follow(); press('Fake', row('U').box); await wait(); said.login = [$('login').open, mark_('U'), text('skip')];
  said.sounds = [sounds({ ...row('B'), said: 'fake' }), sounds(row('B'))];
'''
COPIED = SAYS + r'''
  copy(COPY).button.click(); await wait(); said.row = rows.map(r => r.box.lastChild.textContent); rows[0].box.click(); await wait(); said.unsure = right()[1]; rows[1].box.click(); await wait(); said.said = right();
  await open(); said.list = $('gigBody').textContent.includes("you said it's fake");
'''
copied = [{k: v for k, v in track(n, v, lists='', level=320, **more).items() if k not in ('lists', 'undo')} for n, v, more in (
    ('D maybe.mp3', CHECK, {}), ('H maybe.mp3', FAKE, dict(said='good')), ('J maybe.mp3', CHECK, dict(said='fake')))]


class Answers(Page):
    given = dict(status=checked(rows, playlists(rows, ('1', 'Friday', 0, ''))))
    pages = dict(row=(ROW, given), right=(RIGHT, given), gig=(IN_GIG, given),
                 copy=(COPIED, dict(given, copies=[dict(folder='Friday (CDJ-2000)', playlist='1', when=1, tracks=3, size=1, state='')], copy_tracks=copied)))
    D, H = r'D:\Music\D maybe.mp3', r'D:\Music\H maybe.mp3'

    def test_only_a_track_that_nobody_is_sure_about_has_the_buttons(self):
        self.says('row', all=['GoodFake', '', '0'])

    def test_they_are_always_there_under_not_sure(self):
        self.says('row', before=['DHU', '1', ['4', ['All 9', 'Fake 4', 'Not sure 3', 'Below 320 1', 'Converted 1']]])

    def test_a_converted_one_has_undo_under_its_chip(self):
        self.says('row', converted='was WAVUndo')

    def test_with_the_keyboard(self):
        self.says('row', tab=[0, 0, -1], next=True)

    def test_good(self):
        self.says('row', good=[[['answer', self.D, 'good', False]], 'DHU', 'st good', '', True, ['4', ['All 9', 'Fake 4', 'Not sure 2', 'Below 320 1', 'Converted 1']], "You said it's good.Undo"])

    def test_fake(self):
        self.says('row', fake=[[['answer', self.H, 'fake', False]], 'DHU', 'st fake', ['5', ['All 9', 'Fake 5', 'Not sure 1', 'Below 320 1', 'Converted 1']], "You said it's fake.Undo"])

    def test_undo_in_the_text_at_the_bottom(self):
        self.says('row', back=[[['answer', self.H, '', False]], '', 'GoodFake', ['4', ['All 9', 'Fake 4', 'Not sure 2', 'Below 320 1', 'Converted 1']]])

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
                  good=[[['answer', r'D:\Music\B fake.mp3', 'good', False]], ["You said it's good", ['', 'Play', 'Undo', 'Show the file']], '', ['3', ['All 9', 'Fake 3', 'Not sure 3', 'Below 320 1', 'Converted 1']]])

    def test_where_there_is_nothing_to_say(self):
        self.says('right', stops=['', 'Play', 'Upgrade', 'Show the file'], fine=['', 'Play', 'Show the file'], busy=['', 'Play', 'Show the file'],
                  undo=['', 'Play', 'Good', 'Fake', 'Undo, put the old one back', 'Show the file'])

    def test_a_converted_track_that_is_still_a_fake(self):
        self.says('right', still_bad=['Upgrade', ['', 'Play', 'Upgrade', 'Undo, put the old one back', "No, it's good", 'Show the file']], under_converted='was WAVUndo')

    def test_the_list_behind_the_gig(self):
        self.says('gig', behind=[[['answer', self.D, 'fake', False]], 'st fake', '', ['All 9', 'Fake 5', 'Not sure 2', 'Below 320 1', 'Converted 1'],
                                 'Almost?D maybeSearching?H maybeNobody knowsGoodFake'])

    def test_an_answer_in_the_list_lets_the_gig_go_on(self):
        self.says('gig', waits=['Almost', False], other=False, goes_on=[[['answer', self.H, 'good', False]], True, "You said it's good.Undo"], login=[True, 'st unsure', 'Skip'])

    def test_what_the_last_page_says(self):
        self.says('gig', sounds=["you said it's fake", 'sounds like 160'])
        self.says('copy', list=True)

    def test_a_copy_has_no_buttons_for_it(self):
        self.says('copy', row=['', '', ''], unsure=['', 'Play', 'Show the file'], said=["You said it's good", ['', 'Play', 'Show the file']])


if __name__ == '__main__':
    unittest.main()
