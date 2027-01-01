"""python -m unittest - Same file everywhere in the window: row, right, Activity, cues question, and taking back Same track."""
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


class SameUI(Page):
    _lists = playlists(rows, ('1', 'Friday', 0, ''), ('2', 'Warm-up', 0, ''), ('3', 'Peak time', 0, ''))
    pages = dict(main=(STEPS, dict(status=checked(rows, _lists), versions=versions, same_everywhere='', same_track='', answer=dict(rows=[], gig=True, login=False))))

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
                  keepBoth=[['answer', p[0], 'keep', False]])


if __name__ == '__main__':
    unittest.main()
