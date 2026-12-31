"""python -m unittest - new tracks that the owner types in: searching, and downloading what it found."""
import asyncio
import os
import time
from unittest import mock

from check import realquality as q
from soulseek import downloads, finder, memory, pace
from tests.pretend.soulseek import ByHand, file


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

    def test_it_says_when_the_answers_are_from_before(self):
        self.has('a')
        self.assertEqual(self.look('Artist - Song')[0]['when'], 0)
        sent = self.world.when('search')[0]
        self.world.time += 5000
        self.assertEqual([self.look('Artist - Song', f)[0]['when'] for f in (self.finder, self.opened())], [sent, sent], 'also after opening the app again')
        self.assertGreaterEqual(self.look('Artist - Song')[0]['asked'], sent + 5000, 'when somebody typed it')
        self.world.time += memory.DAY
        self.assertEqual(self.look('Artist - Song')[0]['when'], 0, 'it was sent again')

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
        self.assertEqual(self.look('Artist - Song'), self.later(before))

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
        self.assertEqual((self.look('Artist - Song', again)[0]['when'], again.knows('Artist - Song'), len(self.world.what('search'))), (0, True, 2), 'its answers are gone, so it was sent again')

    def test_does_not_know_a_search_from_yesterday(self):
        """It would be sent again, and that needs the login."""
        self.has('a')
        self.look('Artist - Song')
        self.world.time += memory.DAY - 1000
        self.assertIs(self.finder.knows('Artist - Song'), True)
        self.world.time += 1000
        self.assertIs(self.finder.knows('Artist - Song'), False)

    def test_what_nobody_had_is_sent_again(self):
        """There is nothing to show, and somebody may have it by now."""
        for finder in (self.finder, self.finder, self.opened()):
            s, = self.look('Artist - Song', finder)
            self.assertEqual((s['state'], s['versions'], s['worse']), ('done', [], 0))
        self.assertEqual((len(self.world.what('search')), min(self.gaps()) >= 20), (3, True))


class Again(ByHand):
    """The owner pressed Search again."""

    def again(self, finder=None, wait=True):
        (finder or self.finder).look('Artist - Song', self.folder, fresh=True)
        return self.end(finder)[0] if wait else None

    def test_it_is_sent_after_the_usual_gap(self):
        self.has('a')
        with mock.patch.multiple(finder, BY_HAND=6, LINGER=0), mock.patch.object(pace, 'LOGIN_GAP', 0):       # shorter than the gap
            self.look('Artist - Song')
            for _ in range(3):
                self.assertEqual((self.again()['state'], self.finder.status()['new'][0]['when']), ('done', 0))
        self.assertEqual((self.world.what('search'), self.gaps()), (['artist song'] * 4, [20] * 3))

    def test_what_is_new_comes_after_what_is_there(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a')]
        before, = self.look('Artist - Song')
        self.world.answers['artist song'] = [file('Artist - Song (Dub).mp3', 'b', seconds=99), file('Artist - Song.mp3', 'c')]
        s = self.again()
        self.assertEqual([(v['name'], v['people']) for v in s['versions']], [('Artist - Song', 2), ('Artist - Song (Dub)', 1)], 'whoever is gone for a moment stays')
        self.assertEqual((s['versions'][0]['path'], s['files']), (before['versions'][0]['path'], 3))
        self.assertEqual(len(self.look('Artist - Song', self.opened())[0]['versions']), 2, 'also after opening the app again')

    def test_the_list_stays_while_it_searches(self):
        self.has('a')
        self.look('Artist - Song')
        self.world.answers['artist song'], seen = [], []
        self.during('search', lambda: self.again(wait=False), lambda: seen.append(self.finder.status()['new'][0]), count=1)
        s, = self.end()
        self.assertEqual((seen[0]['state'], len(seen[0]['versions']), s['state'], len(s['versions'])), ('looking', 1, 'done', 1))

    def test_a_download_stays_as_it_is(self):
        self.has('a')
        self.look('Artist - Song')
        self.take('Artist - Song')
        self.assertEqual((self.again()['versions'][0]['state'], len(self.world.what('download'))), ('found', 1))

    def test_stopped_before_anybody_answered(self):
        self.has('a')
        self.look('Artist - Song')
        self.world.answers['artist song'] = []
        self.during('search', lambda: self.again(wait=False), self.finder.stop_new, count=1)
        s, = self.end()
        self.assertEqual((s['state'], len(s['versions'])), ('stopped', 1), 'what was there before')
        self.world.answers['artist song'] = [file('Artist - Song (Dub).mp3', 'b', seconds=99)]
        self.assertEqual((len(self.again()['versions']), len(self.world.what('search'))), (2, 3))

    def test_stopped_after_somebody_new_answered(self):
        self.has('a')
        self.look('Artist - Song')
        self.world.answers['artist song'] = [file('Artist - Song (Dub).mp3', 'b', seconds=99)]

        def stop():
            while len(self.finder.status()['new'][0]['versions']) < 2:      # it shows them after 3 seconds
                time.sleep(.001)
            self.finder.stop_new()
        real = self.world.sleep

        async def sleep(seconds):                   # so that it still listens when it's stopped
            await asyncio.sleep(.01)
            await real(seconds)
        with mock.patch.object(self.world, 'sleep', sleep), mock.patch.object(finder, 'LINGER', 0):
            self.again(wait=False)
            stop()
            s, = self.end()
        self.assertEqual((s['state'], s['when'], [v['name'] for v in s['versions']]), ('done', 0, ['Artist - Song', 'Artist - Song (Dub)']))

    def test_pressed_twice(self):
        self.has('a')
        self.look('Artist - Song')
        self.again(wait=False)
        self.again()
        self.assertEqual(len(self.world.what('search')), 2)


class Finding(ByHand):

    def test_newest_first_and_the_same_one_comes_back_to_the_top(self):
        for text in ('one two', 'three four', 'one two'):
            self.look(text)
        self.assertEqual([s['text'] for s in self.finder.status()['new']], ['one two', 'three four'])

    def test_only_worse_files(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a', kbps=192), file('Artist - Song.ogg', 'b'), file('Artist - Song.m4a', 'c'),
                                             file('Artist - Song.mp3', 'd', kbps=128)]
        s, = self.look('Artist - Song')
        self.assertEqual((s['versions'], s['worse'], s['kinds']), ([], 1, ['M4A', 'OGG', 'MP3 192']))
        self.assertEqual(len(self.world.what('search')), 1)

    def test_no_more_than_a_hundred(self):
        self.world.answers['artist'] = [file(f'Artist - Song {i}.mp3', f'u{n}', seconds=100 + 10 * i) for i in range(130) for n in range(1 + (i >= 40))]
        s, = self.look('Artist')
        self.assertEqual(([v['people'] for v in s['versions']], s['more'], s['worse']), ([2] * 90 + [1] * 10, 30, 0))
        self.assertEqual((s['files'], s['people']), (220, 2), 'of all of them')

    def test_counts_who_has_what(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a'), file('b\\Artist - Song.mp3', 'a'), file('Artist - Song.flac', 'a'), file('Artist - Song.wav', 'b'),
                                             file('Artist - Song.aiff', 'c'), file('Artist - Song.mp3', 'd', kbps=192), file('Artist - Song (Live).mp3', 'd')]
        s, = self.look('Artist - Song')
        self.assertEqual([(v['name'], v['people'], v['whole'], v['small']) for v in s['versions']], [('Artist - Song', 3, 3, 1), ('Artist - Song (Live)', 1, 0, 1)])
        self.assertEqual((s['files'], s['people'], s['more']), (6, 4, 0))

    def test_the_other_format_afterwards(self):
        self.world.answers['artist song'] = [file('Artist - Song.flac', 'a')]
        self.look('Artist - Song')
        for small, new in ((True, ['Artist - Song.mp3']), (True, ['Artist - Song.mp3']), (False, ['Artist - Song.aiff', 'Artist - Song.mp3']), (False, ['Artist - Song.aiff', 'Artist - Song.mp3'])):
            v, = self.take('Artist - Song', small=small)[0]['versions']
            self.assertEqual((v['state'], os.path.basename(v['new']), self.files()), ('found', 'Artist - Song.mp3' if small else 'Artist - Song.aiff', new))
        self.assertEqual(self.world.what('download'), ['a', 'a'], 'what is there already stays')

    def other(self, act=None):
        """An MP3 is there, and as an AIFF there are only fakes. act: what happens while that is downloaded. -> its row, now and after opening the app again"""
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'a'), file('Artist - Song.flac', 'b')]
        self.world.bad['b'] = q.FAKE, 128
        self.look('Artist - Song')
        self.new = self.take('Artist - Song')[0]['versions'][0]['new']
        take = lambda: self.take('Artist - Song', small=False, wait=False)
        self.during('download', take, act, count=2) if act else take()
        row, = self.end()[0]['versions']
        again, = self.look('Artist - Song', self.opened())[0]['versions']
        return [(v['state'], v['text'], v['new']) for v in (row, again)]

    def test_the_first_file_is_still_known_when_the_other_format_does_not_work_out(self):
        self.assertEqual(self.other(), [('only fakes', '1 not good enough', self.new), ('found', 'MP3 320', self.new)])
        self.take('Artist - Song')
        self.assertEqual(self.world.what('download'), ['a', 'b'], 'it is not downloaded again')

    def test_the_first_file_is_still_known_when_the_other_format_is_stopped(self):
        self.assertEqual(self.other(self.finder.stop_new), [('found', 'MP3 320', self.new)] * 2)

    def test_the_first_file_moves_while_the_other_format_comes(self):
        def moves():
            self.finder.follow(self.new, before := self.new.replace('Artist', 'Moved'))
            os.rename(self.new, before)
            self.new = before
        self.assertEqual(self.other(moves)[0], ('only fakes', '1 not good enough', self.new))

    def test_no_login(self):
        none = self.opened(login=None)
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
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'mp3', speed=99), file('Artist - Song.flac', 'fake'), file('Artist - Song.wav', 'good', free=False),
                                             file('Artist - Song (Joe Remix).wav', 'remix')]
        self.world.bad = dict(fake=('FAKE', 128))
        self.look('Artist - Song')
        s, = self.take('Artist - Song', small=False)
        got = {v['name']: v for v in s['versions']}['Artist - Song']
        self.assertEqual((got['state'], got['text'], got['new']), ('found', 'AIFF lossless', os.path.join(self.folder, 'Artist - Song.aiff')))
        self.assertEqual((self.world.what('download'), self.files()), (['fake', 'good'], ['Artist - Song.aiff']))
        self.assertEqual(self.world.what('convert'), [('good', '.aiff')], 'the fake is thrown away before that')
        self.assertEqual(self.finder.status()['done'], 0, 'the better versions are something else')

    def test_the_file_is_called_like_its_row(self):
        """Not like the file of whoever sent it, because that's the name in your list later."""
        self.world.answers['artist song'] = [file(r'Artist - Album\\04 Song [www.tracks.example].flac', 'anna'), file('Artist／Other - Song (Joe Remix).mp3', 'ben', seconds=90)]
        self.assertEqual([v['name'] for v in self.look('Artist - Song')[0]['versions']], ['Artist - Song', 'Artist/Other - Song (Joe Remix)'])
        self.take('Artist - Song', small=False)
        self.take('Artist/Other - Song (Joe Remix)')
        self.assertEqual(sorted(self.files()), ['Artist - Song.aiff', 'Artist-Other - Song (Joe Remix).mp3'])

    def test_the_next_one_after_a_cut_off_file(self):
        self.has('cut', 'whole')
        self.world.bad = dict(cut=('OK', 320, 201.6))
        self.look('Artist - Song')
        self.assertEqual(self.take('Artist - Song')[0]['versions'][0]['state'], 'found')
        self.assertEqual((self.world.what('download'), self.files()), (['cut', 'whole'], ['Artist - Song.mp3']))

    def test_a_higher_bitrate_goes_first(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'small', kbps=192, speed=99), file('Artist - Song.mp3', 'large')]
        with mock.patch.object(finder, 'LIMIT', 192):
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

    def mixed(self):
        """People have this version as MP3 and lossless."""
        self.world.answers['artist song'] = [file('Artist - Song.flac', 'flac'), file('Artist - Song.mp3', 'mp3', free=False),
                                             file('Artist - Song.mp3', 'other mp3', free=False, queue=9)]
        self.look('Artist - Song')

    def test_as_mp3_the_mp3s_go_first(self):
        self.mixed()
        self.world.bad = {u: ('FAKE', 128) for u in ('mp3', 'other mp3')}
        self.assertEqual(self.take('Artist - Song')[0]['versions'][0]['text'], 'MP3 320')
        self.assertEqual((self.world.what('download'), self.world.what('convert'), self.files()),
                         (['mp3', 'other mp3', 'flac'], [('flac', '.mp3')], ['Artist - Song.mp3']))

    def test_what_it_says_while_it_converts(self):
        self.mixed()
        seen = []
        for small in (False, True):
            self.world.nobody_sends = {'mp3', 'other mp3'}
            self.during('convert', lambda: self.take('Artist - Song', wait=False, small=small),
                        lambda: (seen.append([self.finder.status()['new'][0]['versions'][0][k] for k in ('state', 'text', 'into')]), self.finder.stop()),
                        count=len(seen) + 1)
        self.assertEqual(seen, [['converting', 'Making the AIFF', 'aiff'], ['converting', 'Making the MP3', 'mp3']])
        self.assertEqual((self.files(), self.finder.status()['new'][0]['versions'][0]['state']), ([], ''))

    def test_as_aiff_nobody_is_asked_for_an_mp3(self):
        self.mixed()
        self.world.bad = dict(flac=('FAKE', 320))
        self.assertEqual(self.take('Artist - Song', small=False)[0]['versions'][0]['state'], 'only fakes')
        self.assertEqual((self.world.what('download'), self.files()), (['flac'], []))

    def test_as_aiff_an_mp3_with_the_name_of_a_flac_is_no_use(self):
        self.mixed()
        self.world.claims = dict(flac='MP3 320')
        self.assertEqual(self.take('Artist - Song', small=False)[0]['versions'][0]['state'], 'not found')
        self.assertEqual(self.files(), [])

    def test_only_mp3s_can_not_become_an_aiff(self):
        self.has('mp3')
        self.look('Artist - Song')
        v = self.take('Artist - Song', small=False)[0]['versions'][0]
        self.assertEqual((v['state'], v['text'], self.world.what('download')), ('not found', 'only worse files', []))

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
