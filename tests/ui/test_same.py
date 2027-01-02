"""python -m unittest - Same file everywhere in the window: row, right, Activity, cues question, and taking back Same track."""
import json
import unittest

from tests.ui.world import FAKE, Page, checked, playlists, track

MB = 2 ** 20
rows = [
    track('Selma - Undertow.flac', claims='FLAC lossless', kbps=1012, lists='12', size=47 * MB),
    track('Selma - Undertow.mp3', lists='3', size=16 * MB),
    track('Oru - Ferry.mp3', lists='1', size=12 * MB),
    track('Oru - Ferry (Old).mp3', FAKE, level=128, lists='2', size=8 * MB),
    track('Both - Fake 1.mp3', FAKE, level=128, lists='1', size=5 * MB),
    track('Both - Fake 2.mp3', FAKE, level=160, lists='2', size=5 * MB),
    track('Tie - One.aiff', claims='AIFF lossless', kbps=1411, lists='1', size=50 * MB),
    track('Tie - Two.aiff', claims='AIFF lossless', kbps=1411, lists='23', size=50 * MB),
    track('Kept - Good.aiff', claims='AIFF lossless', kbps=1411, lists='1', size=50 * MB),
    track('Kept - Old.mp3', lists='2', size=10 * MB, tried='You kept both'),
    track('Failed - Good.flac', claims='FLAC lossless', kbps=1012, lists='1', size=40 * MB),
    track('Failed - Old.mp3', FAKE, level=128, lists='2', size=8 * MB, tried='Nobody has a better one'),
    track('Done - Track.aiff', claims='AIFF lossless', kbps=1411, lists='12', size=50 * MB, became='Same', undo=[['1'], ['2']], many=True),
]
p = [r['path'] for r in rows]
done_files = [
    dict(track('Done - Track.flac', claims='FLAC lossless', kbps=1012, size=40 * MB), copy=''),
    dict(track('Done - Track.mp3', lists='', size=12 * MB), copy=''),
    dict(track('Other - Track.mp3', lists='', size=12 * MB), copy=''),
]
versions = dict(
    tracks=[[p[0], p[1]], [p[2], p[3]], [p[4], p[5]], [p[6], p[7]], [p[8], p[9]], [p[10], p[11]], [p[12], done_files[0]['path'], done_files[1]['path']]],
    asks=[],
    said=[dict(pair=f'{p[0].lower()}|{p[1].lower()}', paths=[p[0], p[1]], what='same'),
          dict(pair=f'{done_files[0]["path"].lower()}|{done_files[1]["path"].lower()}', paths=[done_files[0]['path'], done_files[1]['path']], what='same'),
          dict(pair=f'{done_files[1]["path"].lower()}|{done_files[2]["path"].lower()}', paths=[done_files[1]['path'], done_files[2]['path']], what='other')],
    files=done_files,
    cues={p[6].lower(): 2},
    working=False,
)

STEPS = r"""
  const btn = r => [...r.box.lastChild.querySelectorAll('button')].map(b => b.textContent);
  said.buttons = [btn(row('Selma')), btn(row('Oru')), btn(row('Both')), btn(row('Kept')), btn(row('Failed'))];
  said.tie = [sameInfo(row('Tie')).winner.path === answers.status.results[6].path];
  row('Selma').box.click(); await wait();
  said.rightSelma = [[...$('draw').querySelectorAll('.big')].map(b => b.textContent), text('draw').includes('You said these are the same track.')];
  press('Undo', $('draw')); await wait();
  said.undoSameTrack = take();
  row('Done').box.click(); await wait();
  said.rightMany = [[...$('draw').querySelectorAll('button')].map(b => b.textContent).filter(t => t.startsWith('Undo')),
    text('draw').includes('You said these are the same track.'), text('draw').includes("You said it's not the same track as Other - Track.")];
  shut();
  go(acts); await wait();
  said.actBtn = [shown($('same')), $('same').textContent];
  $('same').click(); await wait();
  said.started = take();
  answers.getting_ready = { state: 'almost', text: '', playlist: null, name: '', goal: { sound: 'same', into: 'here' }, folder: '', kind: '', login: false, done: 0, total: 1,
    tracks: [{ path: answers.status.results[0].path, place: null, do: '', state: 'ask', text: 'The MP3 has 3 cues', ask: 'same', new: '', olds: [answers.status.results[1].path], as_: 'AIFF', was: '2' }] };
  await follow(); await wait();
  said.cuesAct = [acted[0].kind, text('about'), acted[0].was, acted[0].now, [...acted[0].box.lastChild.querySelectorAll('button')].map(b => b.textContent)];
  const v = { own: all[0], active: false, path: 'v1', name: 'Selma - Undertow', seconds: 200, people: 2, whole: 1, small: 1, kind: 'FLAC', kbps: 1000, state: '', text: '', new: '' };
  said.newDuringSame = [heard(v) === all[0].path, ending(v).slice(0, 3)];
  press('Keep both', acted[0].box); await wait();
  said.keepBoth = take();
"""

SET = 'You kept both. Set the cues'
both_rows = [
    track('Wren - Dusk.flac', claims='FLAC lossless', kbps=1012, lists='1', size=40 * MB, tried=SET),
    track('Wren - Dusk.mp3', lists='2', size=12 * MB, tried=SET),
    track('Wren - Dusk.aiff', claims='AIFF lossless', kbps=1411, lists='2', size=50 * MB, became='Added', undo=[['2']], both=True),
    track('Xeno - Ended.wav', claims='WAV lossless', kbps=1411, lists='1', size=50 * MB, tried='You kept both'),
    track('Xeno - Ended.aiff', claims='AIFF lossless', kbps=1411, lists='1', size=50 * MB),
    track('Yola - New.wav', claims='WAV lossless', kbps=1411, lists='1', size=50 * MB),
    track('Zed - Last.mp3', lists='1', size=12 * MB),
]
w = [r['path'] for r in both_rows]
fresh = track('Yola - New.aiff', claims='AIFF lossless', kbps=1411, lists='1', size=50 * MB, became='Added', undo=[['1']], both=True)
both_versions = dict(tracks=[w[:3], w[3:5]], asks=[], said=[], files=[], cues={w[0].lower(): 1, w[1].lower(): 3, w[2].lower(): 2, w[3].lower(): 2}, working=False)

BOTH = r"""
  const btn = box => [...box.querySelectorAll('button')].filter(b => !b.className.includes('play')).map(b => b.textContent), end = name => { const r = rows.find(r => r.name.startsWith(name)); return [r.box.lastChild.firstChild.textContent, r.box.lastChild.title, btn(r.box)]; };
  const paths = answers.status.results.map(r => r.path), count = n => { answers.versions.cues[paths[2].toLowerCase()] = n; };
  const back = async () => { dispatchEvent(new Event('focus')); await wait(); };
  said.waits = [end('Wren'), end('Xeno')];
  const offers = async (p, name) => { go(p); await wait(); rows.find(r => r.name.startsWith(name)).box.click(); await wait(); return btn($('draw')).filter(t => /Undo/.test(t)); };
  said.elsewhere = [await offers(playlists[0], 'Wren')]; press('Undo, take it out again', $('draw')); await wait(); said.elsewhere.push(take()); shut();
  row('Wren - Dusk.aiff').both = false; said.elsewhere.push(await offers(playlists[0], 'Wren')); row('Wren - Dusk.aiff').both = true; shut();      // it was added some other way
  go(playlists[1]); await wait();
  said.friday = [rows.map(r => r.name), end('Wren')];
  rows[0].box.click(); await wait();
  said.right = [text('draw').includes("Set the cues on the AIFF in rekordbox. It's in Warm-up."), [...btn($('draw'))].filter(t => /every|Undo|both/.test(t))];
  press('Undo, take it out again', $('draw')); await wait(); said.undo = take(); shut();
  go(acts); await wait();
  said.early = [shown($('same')), acted.length, text('toActs')];
  count(3); const before = returns; await back();
  said.nothingNew = [returns - before, acted.length];
  answers.library_changed = true; await back();
  said.ready = [acted[0].part, acted[0].name, acted[0].kind, acted[0].was, acted[0].now, btn(acted[0].box), text('about'), $('same').textContent, $('toActs').textContent.includes('1 needs you')];
  acted[0].box.click(); await wait();
  said.readyRight = [text('draw').includes('The AIFF has 3 cues now.'), [...btn($('draw'))].filter(t => /every|both/.test(t))]; shut();
  go(playlists[1]); await wait(); said.readyRow = end('Wren'); go(acts); await wait();
  const everywhere = (state, ...tracks) => { answers.getting_ready = { state, text: '', playlist: null, name: '', goal: { sound: 'same', into: 'here' }, folder: '', kind: '', login: false, done: 0, total: 1, tracks }; };
  everywhere('rekordbox', { path: paths[2], place: null, do: '', state: 'waiting', text: '', ask: '', new: '', olds: paths.slice(0, 2), target: '', as_: 'AIFF', was: '2' }); await follow(); said.stopped = [$('toActs').lastChild.textContent];
  answers.tried = { [paths[0]]: answers.status.results[0].tried, [paths[1]]: answers.status.results[1].tried }; everywhere('done'); press('Stop', acted[0].box); await wait(); said.stopped.push($('toActs').lastChild.textContent, text('about'), acted[0].part); answers.getting_ready = { state: 'idle' }; take();
  press('AIFF everywhere', acted[0].box); await wait(); said.use = take();
  run = { state: 'idle' }; for (const r of all.filter(r => r.name.startsWith('Wren'))) { r.job = null; leave(r, r.tried); } await back();
  press('Keep both', acted[0].box); await wait();
  said.keep = [take(), acted.length, shown($('same'))];
  const ended = returns; await back(); said.afterTheEnd = returns - ended;
"""
# One WAV: Keep both is pressed in its row, and the AIFF comes
COMES = r"""
  go(playlists[0]); await wait();
  const yola = row('Yola'), t = { path: yola.path, place: '1', do: 'aiff', state: 'ask', text: 'The WAV has 2 cues', ask: 'same', new: '', olds: [], target: '', as_: 'AIFF', was: '' };
  const same = (state, more) => ({ state, text: '', playlist: '1', name: '', goal: { sound: 'same', into: 'here' }, folder: '', kind: '', login: false, done: 0, total: 1, tracks: [{ ...t, ...more }] });
  answers.getting_ready = same('working', { state: 'waiting', ask: '' }); await follow(); answers.getting_ready = same('almost'); await follow(); await wait(); said.asks = text('said');
  answers.getting_ready = same('done', { state: 'ready', ask: '', text: 'You kept both. Set the cues', target: FRESH.path }); answers.changed = [{ old: '', new: true, twin: yola.path, rows: [FRESH] }];
  answers.versions.tracks.push([yola.path, FRESH.path]); answers.versions.cues[yola.path.toLowerCase()] = 2;
  press('Keep both', yola.box); await wait(60);
  said.pressed = take();
  said.comes = [rows.map(r => r.name), yola.box.lastChild.firstChild.textContent, text('said')];
  const same_ = more => ({ ...FRESH, ...more });
  answers.changed.push({ old: yola.path, new: false, rows: [{ ...answers.status.results[5], lists: [], away: true }, same_({ became: 'Same', undo: [['1'], ['1']], both: false })] });
  answers.getting_ready = same('done', { state: 'ready', ask: '', text: '', target: '' }); await follow(); go(playlists[0]); await wait(); said.order = [rows.map(r => r.name)];
  answers.undo = [same_(), { ...answers.status.results[5], tried: 'You kept both' }]; await takeBack([row('Yola - New.aiff')], null); go(playlists[0]); await wait(); said.order.push(rows.map(r => r.name));
  const returned = returns; for (const r of all) r.job = null; dispatchEvent(new Event('focus')); await wait(); said.nobodyWaits = returns - returned;
"""


class SameUI(Page):
    _lists = playlists(rows, ('1', 'Friday', 0, ''), ('2', 'Warm-up', 0, ''), ('3', 'Peak time', 0, ''))
    pages = dict(main=(STEPS, dict(status=checked(rows, _lists), versions=versions, same_everywhere='', same_track='', answer=dict(rows=[], gig=True, login=False))),
                 both=(BOTH, dict(status=checked(both_rows, playlists(both_rows, ('1', 'Friday', 0, ''), ('2', 'Warm-up', 0, ''))), versions=both_versions, same_everywhere='', keep_both=None)),
                 comes=(COMES.replace('FRESH', json.dumps(fresh)), dict(status=checked(both_rows, playlists(both_rows, ('1', 'Friday', 0, ''), ('2', 'Warm-up', 0, ''))), versions=both_versions, answer=dict(rows=[], gig=True, login=False))))

    def test_after_keep_both_the_row_says_set_the_cues(self):
        self.says('both', waits=[['Set the cues', "Set the cues on the AIFF in rekordbox. It's in Warm-up", ['AIFF everywhere']], ['You kept both', 'You kept both', ['AIFF everywhere']]],
                  friday=[['Wren - Dusk.mp3'], ['Set the cues', "Set the cues on the AIFF in rekordbox. It's in Warm-up", ['AIFF everywhere']]],
                  right=[True, ['AIFF everywhere', 'Undo, take it out again']], undo=[['undo', w[2], ['2']]], early=[False, 1, 'Activity'])

    def test_it_reminds_when_the_aiff_has_the_cues(self):
        self.says('both', nothingNew=[1, 1],
                  ready=['Needs you', 'Wren - Dusk', 'The AIFF has 3 cues now', '2', '3', ['AIFF everywhere', 'Keep both'], '1 needs you', 'Same file everywhere 1', True],
                  readyRight=[True, ['AIFF everywhere', 'Keep both']], readyRow=['AIFF everywhere', '', ['AIFF everywhere']],
                  use=[['same_everywhere', [[w[2], [w[0], w[1]]]], None]])

    def test_it_still_reminds_after_stop(self):
        self.says('both', stopped=['1 left', '1 needs you', '1 needs you', 'Needs you'])

    def test_undo_from_another_playlist_of_the_track(self):
        self.says('both', elsewhere=[['Undo, take it out again'], [['undo', w[2], ['2']]], []])

    def test_a_question_about_cues_needs_no_ears(self):
        self.says('comes', asks='1 needs you: look in Activity.')

    def test_the_aiff_keeps_the_place_of_the_old_file(self):
        before, after = ['Wren - Dusk.flac', 'Xeno - Ended.wav'], ['Zed - Last.mp3']
        self.says('comes', order=[[*before, 'Yola - New.aiff', *after], [*before, 'Yola - New.wav', *after]])

    def test_keep_both_again_ends_it(self):
        self.says('both', afterTheEnd=0, keep=[[['keep_both', [w[0], w[1]]]], 1, False])

    def test_the_aiff_joins_the_row_of_its_track(self):
        self.says('comes', pressed=[['answer', w[5], 'keep', False, '1']], nobodyWaits=0,
                  comes=[['Wren - Dusk.flac', 'Xeno - Ended.wav', 'Yola - New.wav', 'Zed - Last.mp3'], 'Set the cues', "In rekordbox, choose Analyze Track, then set the cues on the AIFF. It's in Friday."])

    def test_row_buttons_and_winner_selection(self):
        self.says('main', buttons=[['AIFF everywhere'], ['MP3 320 everywhere'], ['Upgrade'], ['AIFF everywhere'], ['AIFF everywhere']], tie=[True])

    def test_right_panel_same_button_many_undo_and_undo_same_track(self):
        self.says('main', rightSelma=[['AIFF everywhere'], True], undoSameTrack=[['same_track', f'{p[0].lower()}|{p[1].lower()}', '']],
                  rightMany=[['Undo', 'Undo', 'Undo, put the old ones back'], True, True])

    def test_activity_same_file_everywhere_leaves_out_kept_both_and_asks_cues(self):
        self.says('main', actBtn=[True, 'Same file everywhere 4'],
                  started=[['same_everywhere', [[p[0], [p[1]]], [p[2], [p[3]]], [p[6], [p[7]]], [p[10], [p[11]]]], None]],
                  cuesAct=['The MP3 has 3 cues', '1 needs you', '2', '3', ['AIFF everywhere', 'Keep both']],
                  newDuringSame=[True, ['word', 'Waiting', '']],
                  keepBoth=[['answer', p[0], 'keep', False, None]])


if __name__ == '__main__':
    unittest.main()
