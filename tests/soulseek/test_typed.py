"""python -m unittest - new tracks that the owner types in: searching, and downloading what it found."""
import os
from unittest import mock

from soulseek import Finder, choosing, downloads, memory
from tests.soulseek.world import ByHand, PretendNetwork, file

ALL = choosing.TYPES + ('.flac',)


class Searching(ByHand):
    def test_what_it_shows(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a'), file('Artist - Song.wav', 'b'), file('Artist - Song (Joe Remix).mp3', 'c', seconds=99)]
        found, = self.look('Artist - Song')
        self.assertEqual((found['text'], found['state'], found['wait'], found['worse']), ('Artist - Song', 'done', 0, 0))
        self.assertEqual([(v['name'], v['seconds'], v['kind'], v['people'], v['state']) for v in found['versions']],
                         [('Artist - Song', 60, 'WAV', 2, ''), ('Artist - Song (Joe Remix)', 99, 'MP3 320', 1, '')])
        self.assertEqual((self.world.what('search'), self.world.what('download')), (['artist song'], []))

    def test_same_text_again_sends_nothing(self):
        self.has('a')
        for text in ('Artist - Song', 'artist  SONG', 'Artist - Song'):
            self.assertEqual(len(self.look(text)), 1)
        self.assertEqual((len(self.world.what('search')), len(self.world.what('login'))), (1, 1))

    def test_same_text_again_a_day_later(self):
        self.has('a')
        self.look('Artist - Song')
        self.world.time += memory.DAY
        self.look('Artist - Song')
        self.assertEqual(len(self.world.what('search')), 2)

    def test_same_text_again_keeps_what_became_of_its_versions(self):
        self.has('a')
        self.world.bad = dict(a=('FAKE', 128))
        self.look('Artist - Song')
        before = self.take('Artist - Song')
        self.assertEqual(before[0]['versions'][0]['state'], 'only fakes')
        self.world.time += memory.DAY - 1000
        self.assertEqual(self.look('Artist - Song'), before)

    def test_same_text_again_after_it_was_stopped(self):
        self.during('search', lambda: self.look('Artist - Other', wait=False), lambda: (self.look('Artist - Song', wait=False), self.finder.stop()))
        self.assertEqual((self.finder.status()['new'][0]['state'], self.world.what('search')), ('stopped', ['artist other']))
        self.assertEqual((self.look('Artist - Song')[0]['state'], self.world.what('search')), ('done', ['artist other', 'artist song']))

    def test_knows_only_what_it_can_show(self):
        self.has('a')
        self.assertIs(self.finder.knows('Artist - Song'), False)
        seen = []

        def second():
            self.look('Artist - Other', wait=False)
            seen.extend(self.finder.knows(text) for text in ('Artist - Song', 'Artist - Other'))
            self.finder.stop()
        self.during('search', lambda: self.look('Artist - Song', wait=False), second)
        self.assertEqual((seen, self.finder.knows('Artist - Other')), ([False, False], False), 'while it searches and waits, and after it was stopped')
        self.look('Artist - Song')
        self.assertIs(self.finder.knows('ARTIST  song'), True)
        os.remove(os.path.join(os.path.dirname(self.state), 'answers.json'))
        again = self.opened()
        self.assertEqual((self.look('Artist - Song', again)[0]['state'], again.knows('Artist - Song')), ('again', False))

    def test_does_not_know_a_search_from_yesterday(self):
        """It would be sent again, and that needs the login."""
        self.has('a')
        self.look('Artist - Song')
        self.world.time += memory.DAY - 1000
        self.assertIs(self.finder.knows('Artist - Song'), True)
        self.world.time += 1000
        self.assertIs(self.finder.knows('Artist - Song'), False)

    def test_also_after_nobody_had_it(self):
        for finder in (self.finder, self.finder, self.opened()):
            s, = self.look('Artist - Song', finder)
            self.assertEqual((s['state'], s['versions'], s['worse']), ('done', [], 0))
        self.assertEqual(len(self.world.what('search')), 1)

    def test_newest_first_and_the_same_one_comes_back_to_the_top(self):
        for text in ('one two', 'three four', 'one two'):
            self.look(text)
        self.assertEqual([s['text'] for s in self.finder.status()['new']], ['one two', 'three four'])

    def test_only_worse_files(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a', kbps=192), file('Artist - Song.flac', 'b'), file('Artist - Song.m4a', 'c'),
                                             file('Artist - Song.mp3', 'd', kbps=128)]
        s, = self.look('Artist - Song')
        self.assertEqual((s['versions'], s['worse'], s['kinds']), ([], 1, ['FLAC', 'M4A', 'MP3 192']))
        self.finder.good_enough(192, ALL)               # another sentence at the top, without another search
        s, = self.finder.status()['new']
        self.assertEqual([(v['kind'], v['people']) for v in s['versions']], [('FLAC', 2)])
        self.assertEqual(len(self.world.what('search')), 1)

    def test_no_more_than_a_hundred(self):
        self.world.answers['artist'] = [file(f'Artist - Song {i}.mp3', f'u{n}', seconds=100 + 10 * i) for i in range(130) for n in range(1 + (i >= 40))]
        s, = self.look('Artist')
        self.assertEqual(([v['people'] for v in s['versions']], s['more'], s['worse']), ([2] * 90 + [1] * 10, 30, 0))
        self.assertEqual((s['files'], s['people']), (220, 2), 'of all of them')

    def test_counts_who_has_what(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a'), file('b\\Artist - Song.mp3', 'a'), file('Artist - Song.flac', 'a'), file('Artist - Song.wav', 'b'),
                                             file('Artist - Song.aiff', 'c'), file('Artist - Song.mp3', 'd', kbps=192), file('Artist - Song (Live).mp3', 'd')]
        self.finder.good_enough(320, ALL)
        s, = self.look('Artist - Song')
        self.assertEqual([(v['name'], v['people'], v['whole'], v['small']) for v in s['versions']], [('Artist - Song', 3, 3, 1), ('Artist - Song (Live)', 1, 0, 1)])
        self.assertEqual((s['files'], s['people'], s['more']), (6, 4, 0))

    def test_no_login(self):
        none = Finder(self.state, lambda: None, lambda: PretendNetwork(self.world), self.world)
        self.assertEqual(self.look('Artist - Song', none)[0]['state'], 'stopped')
        self.assertEqual((none.status()['state'], self.world.log), ('login', []))
        none._line._login = lambda: ('me', 'x')               # now there is one
        self.assertEqual(self.look('Artist - Song', none)[0]['state'], 'done')

    def test_stays_connected_for_five_minutes_only_after_a_search_by_hand(self):
        self.look('Artist - Song')
        self.assertEqual(self.world.when('close')[0] - self.world.when('search')[0], 45 + 5 * 60)
        self.run_all('Artist - Other')
        self.assertEqual(self.world.when('close')[1] - self.world.when('search')[1], 20)

    def test_logged_in_somewhere_else_while_only_connected(self):
        self.world.kick = [100]
        self.look('Artist - Song')
        self.assertEqual((self.finder.status()['state'], self.finder.status()['text']), ('done', ''))
        self.assertLess(self.world.when('close')[0] - self.world.when('login')[0], 110)


class Downloading(ByHand):
    def test_the_best_file_and_the_next_one_after_a_fake(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'mp3', speed=99), file('Artist - Song.wav', 'fake', free=False),
                                             file('Artist - Song (Joe Remix).wav', 'remix')]
        self.world.bad = dict(fake=('FAKE', 128))
        self.look('Artist - Song')
        s, = self.take('Artist - Song')
        got = {v['name']: v for v in s['versions']}['Artist - Song']
        self.assertEqual((got['state'], got['text'], got['new']), ('found', 'MP3 320', os.path.join(self.folder, 'Artist - Song.mp3')))
        self.assertEqual((self.world.what('download'), self.files()), (['fake', 'mp3'], ['Artist - Song.mp3']))
        self.assertEqual(self.finder.status()['done'], 0, 'the better versions are something else')

    def test_the_next_one_after_a_cut_off_file(self):
        self.has('cut', 'whole')
        self.world.bad = dict(cut=('OK', 320, 201.6))
        self.look('Artist - Song')
        self.assertEqual(self.take('Artist - Song')[0]['versions'][0]['state'], 'found')
        self.assertEqual((self.world.what('download'), self.files()), (['cut', 'whole'], ['Artist - Song.mp3']))

    def test_a_higher_bitrate_goes_first(self):
        self.finder.good_enough(192, ALL)
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'small', kbps=192, speed=99), file('Artist - Song.mp3', 'large')]
        self.look('Artist - Song')
        self.take('Artist - Song')
        self.assertEqual(self.world.what('download'), ['large'])

    def test_only_fakes_and_a_player_that_refuses(self):
        self.has('a', 'b')
        self.world.bad = dict(a=('FAKE', 128), b=('FAKE', 128))
        self.look('Artist - Song')
        v = self.take('Artist - Song')[0]['versions'][0]
        self.assertEqual((v['state'], v['text'], self.files()), ('only fakes', '2 not good enough', []))
        self.world.bad = {}
        self.has('c', line='artist other', name='Artist - Other.mp3')
        self.look('Artist - Other')
        self.assertEqual(self.take('Artist - Other', refuse=lambda r: True)[0]['versions'][0]['text'], "1 won't play on your player")

    def test_the_sentence_at_the_top_changes_after_the_download_began(self):
        self.has('a')
        self.world.answers['artist song'][0] = file('Artist - Song.mp3', 'a', kbps=192)
        self.world.bad = dict(a=('OK', 192))
        self.finder.good_enough(192, ALL)
        self.look('Artist - Song')
        self.during('download', lambda: self.take('Artist - Song', wait=False), lambda: self.finder.good_enough(320, ALL))
        v = self.end()[0]['versions'][0]
        self.assertEqual((v['state'], v['kind']), ('found', 'MP3 192'))
        os.remove(v['new'])
        v = self.take('Artist - Song')[0]['versions'][0]
        self.assertEqual((v['state'], v['text']), ('not found', 'only worse files'))

    def test_stays_connected_for_five_minutes_after_a_download(self):
        self.has('a')
        self.look('Artist - Song')
        self.take('Artist - Song')
        self.assertGreaterEqual(self.world.when('close')[1] - self.world.when('drop')[0], 5 * 60)

    def test_uses_the_connection_of_the_search(self):
        self.has('a')
        real = self.finder._show

        def show(state, *more):
            real(state, *more)
            if state == 'done':
                self.world.at('found it')
        with mock.patch.object(self.finder, '_show', show):     # the owner chooses, and the clock stands still for that
            self.during('found it', lambda: self.look('Artist - Song', wait=False), lambda: self.take('Artist - Song', wait=False))
            self.end()
        self.assertEqual((self.world.what('download'), len(self.world.what('login'))), (['a'], 1))

    def test_a_new_search_while_one_downloads(self):
        self.has('a')
        self.world.slow = {'a': 300}
        self.look('Artist - Song')
        self.during('download', lambda: self.take('Artist - Song', wait=False), lambda: self.look('Artist - Other', wait=False))
        new, old = self.end()
        self.assertEqual((new['state'], old['versions'][0]['state']), ('done', 'found'))
        self.assertLess(self.world.when('search')[1] - self.world.when('download')[0], 30)

    def test_downloads_while_it_looks_for_better_versions(self):
        self.has('a')
        self.look('Artist - Song')
        self.during('search', lambda: self.begin(*[f'Artist - Track {c}' for c in 'abcd']), lambda: self.take('Artist - Song', wait=False), count=2)
        self.end()
        self.assertEqual(self.finder.status()['new'][0]['versions'][0]['state'], 'found')
        self.assertLess(self.world.when('download')[0], self.world.when('search')[2], "it doesn't wait for the searches")

    def test_finished_better_versions_stay(self):
        self.has('a')
        before = self.run_all('Artist - Song')
        self.has('b', line='artist other', name='Artist - Other.mp3')
        self.look('Artist - Other')
        self.take('Artist - Other')
        after = self.finder.status()
        self.assertEqual([after[k] for k in ('tracks', 'total', 'done', 'found', 'better')], [before['tracks'], 1, 1, 1, False])

    def test_stop_ends_everything(self):
        self.has('a')
        self.world.nobody_sends = {'a'}
        self.look('Artist - Song')

        def more():
            self.finder._line.memory['search'] = self.world.time     # so the next ones still wait
            self.begin('Artist - Track')
            self.look('Artist - Other', wait=False)
            self.finder.stop()
        self.during('download', lambda: self.take('Artist - Song', wait=False), more)
        s = self.finder.status()
        self.assertEqual((s['state'], s['better'], s['tracks'][0]['state']), ('stopped', False, 'waiting'))
        self.assertEqual([(n['state'], [v['state'] for v in n['versions']]) for n in s['new']], [('stopped', []), ('done', [''])])
        self.assertEqual((self.files(), self.world.what('search')), ([], ['artist song']))
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))
        self.world.nobody_sends = set()
        self.look('Artist - Other')                     # doesn't wake up what was stopped
        self.assertEqual(self.world.what('search'), ['artist song', 'artist other'])
        self.assertEqual(self.take('Artist - Song')[1]['versions'][0]['state'], 'found')

    def test_what_is_there_is_not_downloaded_again(self):
        self.has('a')
        self.look('Artist - Song')
        new = self.take('Artist - Song')[0]['versions'][0]['new']
        self.take('Artist - Song')
        again = self.opened()
        self.assertEqual(self.look('Artist - Song', again)[0]['versions'][0]['new'], new)
        self.assertEqual(len(self.world.what('download')), 1)
        os.remove(new)
        self.take('Artist - Song', finder=again)
        self.assertEqual(len(self.world.what('download')), 2)
