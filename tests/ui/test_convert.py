"""python -m unittest - Convert WAVs and FLACs to AIFF in the window: Lossless chip, tooltips, right side, cues, broken, Undo, and folder mode."""
import unittest

from tests.ui.world import FAKE, Page, checked, playlists, track

MB = 2 ** 20
rows = [
    track('Tin Parade - Overpass.wav', claims='WAV lossless', kbps=1411, lists='12', size=59 * MB, seconds=334, rate=44100, channels=2, bits=16),
    track('Heron Club - Saltwater.aiff', claims='AIFF lossless', kbps=1411, lists='1', size=55 * MB, seconds=310, rate=44100, channels=2, bits=16),
    track('Kolm - Ninth Floor.flac', claims='FLAC lossless', kbps=958, lists='1', size=38 * MB, seconds=320, rate=48000, channels=2, bits=24),
    track('High - Rate.aiff', claims='AIFF lossless', kbps=3072, lists='1', size=100 * MB, seconds=200, rate=96000, channels=2, bits=16,
          problems=[dict(short='96 kHz', text='96 kHz is too high for {}', sure=True, players=[4])]),
    track('Loose - Track.wav', claims='WAV lossless', kbps=1411, lists='', size=40 * MB, seconds=200, rate=44100, channels=2, bits=16),
    track('Kept - Track.flac', claims='FLAC lossless', kbps=900, lists='1', size=30 * MB, seconds=200, rate=44100, channels=2, bits=16, tried='You kept the old one'),
    track('Fake - Lossless.wav', FAKE, claims='WAV lossless', level=160, kbps=1411, lists='1', size=40 * MB, seconds=200, rate=44100, channels=2, bits=16),
    track('Multi - Track.flac', claims='FLAC lossless', kbps=900, lists='1', size=35 * MB, seconds=200, rate=44100, channels=2, bits=16),
    track('Multi - Track.mp3', lists='2', size=10 * MB, seconds=200),
]
p = [r['path'] for r in rows]
versions = dict(tracks=[[p[7], p[8]]], asks=[], said=[], files=[], cues={p[0].lower(): 2, p[8].lower(): 1}, working=False)

STEPS = r"""
  const btn = r => [...r.box.lastChild.querySelectorAll('button')].map(b => b.textContent);
  const opacity = r => [...r.box.lastChild.children].map(e => getComputedStyle(e).opacity);
  said.allChip = [text('up'), btn(row('Tin')), btn(row('Heron')), opacity(row('Tin'))];
  list('Friday').click(); press('Lossless 6'); await wait();
  said.playlistWithMulti = [text('up'), $('up').title];
  $('up').click(); await wait();
  said.startedMulti = take();
  list('All tracks').click(); press('Lossless 6'); await wait();
  said.losslessChip = [text('up'), $('up').disabled, $('up').title, $('up').querySelectorAll('.bars').length,
    btn(row('Tin')), btn(row('Heron')), btn(row('Kolm')), btn(row('High')), btn(row('Loose')), btn(row('Kept')),
    opacity(row('Tin')), row('Tin').box.lastChild.querySelector('button').title];
  row('Tin').box.click(); await wait();
  said.rightWav = [[...$('draw').querySelectorAll('.big')].map(b => b.textContent),
    [...$('draw').querySelectorAll('p')].map(e => e.textContent)];
  row('Heron').box.click(); await wait();
  said.rightAiff = [...$('draw').querySelectorAll('.big')].map(b => b.textContent);
  row('Kept').box.click(); await wait();
  said.rightKept = [[...$('draw').querySelectorAll('.big')].map(b => b.textContent), last('Kept')];
  shut();
  answers.getting_ready = { state: 'working', text: '', playlist: '1', name: '', goal: { sound: 'same', into: 'here' }, folder: '', kind: '', login: false, done: 0, total: 3,
    tracks: [{ path: p0, place: '1', do: 'aiff', state: 'converting', text: '', ask: '', new: '', olds: [], as_: 'AIFF', was: '' }] };
  $('up').click(); await wait();
  said.started = take();
  answers.getting_ready = { state: 'done', text: '', playlist: '1', name: '', goal: { sound: 'same', into: 'here' }, folder: '', kind: '', login: false, done: 3, total: 3,
    tracks: [
      { path: p0, place: '1', do: 'aiff', state: 'ready', text: '', ask: '', new: '', olds: [], as_: 'AIFF', was: '' },
      { path: p2, place: '1', do: 'aiff', state: 'ready', text: "It can't be converted", ask: '', new: '', olds: [], as_: 'AIFF', was: '' },
    ] };
  await follow(); await wait();
  said.afterRun = [text('said'), last('Kolm')];
""".replace('p0', repr(p[0])).replace('p2', repr(p[2]))

FOLDER_STEPS = r"""
  press('Lossless 1'); await wait();
  said.folder = [text('up'), $('up').disabled, [...row('Tin').box.lastChild.querySelectorAll('button')].map(b => b.textContent)];
"""


class ConvertUI(Page):
    _lists = playlists(rows, ('1', 'Friday', 0, ''), ('2', 'Warm-up', 0, ''))
    pages = dict(
        main=(STEPS, dict(status=checked(rows, _lists), versions=versions, same_everywhere='')),
        folder=(FOLDER_STEPS, dict(status=checked(rows[:1], folder=r'D:\Music\House'))),
    )

    def test_lossless_chip_counts_and_always_shows_convert(self):
        self.says('main',
                  allChip=['Upgrade 1', ['Convert'], [], ['0']],
                  losslessChip=[
                      'Convert 3', False,
                      'Turn 3 tracks into AIFF. Needs about 181 MB until you delete the old ones. 1 track has cues. rekordbox has to analyze them again',
                      0,
                      ['Convert'], [], ['Convert'], ['Convert'], [], ['Convert'],
                      ['1'],
                      'Turn into AIFF. Needs about 56 MB until you delete the old one. Has 2 cues. rekordbox has to analyze it again',
                  ])

    def test_right_panel_shows_convert_to_aiff_and_note(self):
        self.says('main',
                  rightWav=[['Convert to AIFF'], ['Drawing', 'Friday and Warm-up. 2 cues', 'Sounds the same. Needs about 56 MB until you delete the old one. Has 2 cues. rekordbox has to analyze it again.']],
                  rightAiff=[],
                  rightKept=[['Convert to AIFF'], 'You kept the old oneConvert'])

    def test_clicking_convert_starts_run_and_reports_broken_and_done(self):
        self.says('main',
                  started=[['same_everywhere', [[p[3], []], [p[2], []], [p[0], []]], None]],
                  afterRun=['1 track converted to AIFF. In rekordbox, select it and choose Analyze Track.', "It can't be convertedConvert"])

    def test_playlist_convert_includes_multi_file_track_and_replaces_other_files(self):
        self.says('main',
                  playlistWithMulti=['Convert 4', 'Turn 4 tracks into AIFF. Needs about 214 MB until you delete the old ones. 2 tracks have cues. rekordbox has to analyze them again'],
                  startedMulti=[['same_everywhere', [[p[0], []], [p[2], []], [p[3], []], [p[7], [p[8]]]], '1']])

    def test_no_convert_in_folder_mode(self):
        self.says('folder', folder=['Download 0', True, []])


if __name__ == '__main__':
    unittest.main()
