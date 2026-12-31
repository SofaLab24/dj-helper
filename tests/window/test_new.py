"""python -m unittest - the search for new tracks in the window."""
import unittest

from tests.window.world import Page, checked, few, some

NEW = r'''
  list('Friday').click(); type('search', 'oru copper'); press('Find “oru copper” as a new track'); await wait(); said.sent = [take(), text('title'), $('new').value, shown($('list')), text('done')];
  answers.finding = { state: 'working', text: '', new: [search('oru copper', [v('Oru (Dub)', 'WAV', 1411), v('Oru', 'MP3 320', 320)], { worse: 1, kinds: ['MP3 192'] })] }; await follow();
  const lines = () => [...$('versions').children].map(b => b.className === 'lead' ? b.textContent : [...b.children].map(c => c.textContent).join('|'));
  const box = name => [...versions.values()].find(x => x.name === name).box;
  said.versions = lines(); said.grey = [box('Oru (Dub)').children[1].firstChild.className, box('Oru (Dub)').children[4].firstChild.className, $('versions').querySelectorAll('i i, em').length];
  press('Download', box('Oru')); await wait(); said.download = take();
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, 'downloading', 'Downloading 45%'); await follow(); said.progress = [box('Oru').querySelector('.word').textContent, list('Friday').lastChild.textContent, text('shelfHead').includes('Stop')];
  const stop = box('Oru').querySelector('.shy button'), sees = e => +getComputedStyle(e).opacity; said.hidden = [stop.textContent, sees(stop.parentNode)];
  box('Oru').focus(); stop.focus(); said.keyboard = [stop.tabIndex, document.activeElement === stop, sees(stop.parentNode), getComputedStyle(box('Oru').querySelector('.word')).visibility];
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, 'downloading', 'Downloading 60%'); await follow(); said.later = [document.activeElement === stop, box('Oru').querySelector('.word').textContent, box('Oru').lastChild.title];
  stop.click(); await wait(); said.stop = take();
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320); await follow(); said.stopped = [box('Oru').lastChild.textContent, document.activeElement === box('Oru'), text('shelfHead').includes('Stop')];
  answers.finding.new.unshift(search('waits', [], { state: 'waiting' })); await follow(); press('Stop', $('shelfHead')); await wait(); said.all = take(); answers.finding.new.shift();
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, 'downloading', 'Downloading 60%'); await follow();
  $('done').click(); said.back = [shown($('list')), names(), $('search').value]; list('All tracks').click(); $('toNew').click(); said.stay = lines().length;
  answers.finding.new[0].versions[1] = v('Oru', 'MP3 320', 320, 'found', 'MP3 320', 'D:\\DJ\\oru.mp3'); await follow();
  said.found = [box('Oru').lastChild.textContent, box('Oru').children[1].firstChild.className, box('Oru').children[4].firstChild.className.trim()];
  press('Show the file', box('Oru')); box('Oru').querySelector('.play').click(); said.file = take();
  answers.finding.new.unshift(search('ab cd', [], { state: 'waiting', wait: 20 })); type('new', 'ab cd'); $('ask').requestSubmit(); await wait(); said.next = [take(), lines()[0], shelved.map(x => x.name)];
  answers.look = 'short'; type('new', 'a'); $('ask').requestSubmit(); await wait(); said.short = text('said');
  said.messages = [{ state: 'looking' }, { state: 'done' }, { state: 'done', worse: 2, kinds: ['MP3 192', 'OGG'] }, { state: 'again', note: '18:00' }].map(s => message(search('x', [], s)));
  said.owned = [owned('good e'), owned('nothing')];
  answers.finding = { state: 'pausing', text: 'Soulseek sent us away. It goes on in 10 minutes', new: [] }; await follow(); said.pause = text('banner');
'''
NEW = r'''const v = (name, kind, kbps, state = '', text = '', new_ = '') => ({ path: 'new: ' + name, name, seconds: 200, kind, kbps, people: 9, state, text, new: new_ });
  const search = (text, versions, more) => ({ text, state: 'done', wait: 0, note: '', worse: 0, kinds: [], versions, ...more });
''' + NEW


class NewTracks(Page):
    pages = dict(new=(NEW, dict(status=checked(some, few))))

    def test_from_the_track_search(self):
        self.says('new', sent=[[['look', 'oru copper']], 'Friday', 'oru copper', False, 'Done'])

    def test_versions(self):
        self.says('new', versions=['oru copper1 more version is only there as MP3 192.', '||Oru (Dub)|3:20||WAV|1411|9|Download', '||Oru|3:20||MP3|320|9|Download'],
                  grey=['st raw', 'bars b3 raw', 0])

    def test_download(self):
        self.says('new', download=[['download', ['new: Oru']]], progress=['45%', '46%', True], found=['Show the file', 'st good', 'bars b2'],
                  file=[['reveal', r'D:\DJ\oru.mp3'], ['play', r'D:\DJ\oru.mp3']])

    def test_stop_in_a_row(self):
        self.says('new', hidden=['Stop', 0], keyboard=[0, True, 1, 'hidden'], later=[True, '60%', 'Downloading 60%'], stop=[['stop_finding', 'new: Oru']], stopped=['Download', True, False])

    def test_stop_above_the_versions(self):
        self.says('new', all=[['stop_finding']])

    def test_going_away_and_back(self):
        self.says('new', back=[True, 'BCDEFG', ''], stay=3)

    def test_the_next_search_goes_on_top(self):
        self.says('new', next=[[['look', 'ab cd']], 'ab cdStarts in 20 seconds. Soulseek blocks people who search too quickly.', ['Oru']], short='Type at least 3 letters or digits.')

    def test_what_a_search_says(self):
        self.says('new', messages=['Searching. This takes 12 seconds.', 'Nobody has it right now. Check the spelling, or try fewer words.', 'People only have it as MP3 192 and OGG.',
                                   'Already searched for today. It can search again after 18:00.'],
                  owned=['You already have E good (Friday)', ''], pause='Soulseek sent us away. It goes on in 10 minutesStop')


if __name__ == '__main__':
    unittest.main()
