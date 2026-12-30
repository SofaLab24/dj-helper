"""python -m unittest - new tracks that the owner types in, with the same pretend Soulseek as in test_soulseek.py."""
import json
import os
import time
import unittest
from unittest import mock

import files
import players
import settings
import soulseek
from api import Api
from tests.sounds import busy
from tests.test_soulseek import Finding, PretendNetwork, file

ALL = soulseek.TYPES + ('.flac',)


def sorted_out(typed, *files):
    """files: name, or name and seconds. Each is from somebody else. -> name, seconds and how many files, for each version"""
    files = [(f, 380) if isinstance(f, str) else f for f in files]
    found = soulseek.versions([file(name, f'user {i}', seconds=s) for i, (name, s) in enumerate(files)], typed)
    return [(v.name, v.seconds, len(v.files)) for v in found]


class Versions(unittest.TestCase):
    TYPED = 'kolm ninth floor'

    def test_one_track_with_all_the_names_people_give_it(self):
        self.assertEqual(sorted_out(
            self.TYPED, r'Music\Kolm - Ninth Floor.mp3', r'@@abc\Techno\01 - Kolm - Ninth Floor.mp3', r'x\03. Kolm - Ninth Floor.wav',
            r'WEB\Kolm_-_Ninth_Floor_(Extended_Mix)-WEB.flac', r'x\01-kolm-ninth_floor-web-2024-grp.mp3', r'Kolm\Low Tide EP\A1. Ninth Floor.wav',
            r'Kolm - Low Tide EP (2024)\02 Ninth Floor.flac', r'x\A2 - Kolm - Ninth Floor.aiff', r'KOLM - NINTH FLOOR (Original Mix).mp3',
            r'Kolm - Ninth Floor [Harbour 012].flac', r'x\Kolm – Ninth Floor.mp3', r'Kolm - Ninth Floor (320 kbps).mp3'),
            [('Kolm - Ninth Floor', 380, 12)])

    def test_length_tells_the_mixes_apart(self):
        self.assertEqual(sorted_out(self.TYPED, *[('Kolm - Ninth Floor (Extended Mix).mp3', s) for s in (400, 401, 402)],
                                    ('Kolm - Ninth Floor.wav', 402), *[('Kolm - Ninth Floor (Radio Mix).mp3', s) for s in (200, 199)]),
                         [('Kolm - Ninth Floor (Extended Mix)', 402, 4), ('Kolm - Ninth Floor (Radio Mix)', 200, 2)])

    def test_a_long_row_of_lengths_does_not_become_one_version(self):
        found = sorted_out(self.TYPED, *[('Kolm - Ninth Floor.mp3', 300 + s) for s in range(0, 20, 2)])
        self.assertGreater(len(found), 2)

    def test_words_like_remix_are_other_versions(self):
        found = sorted_out(self.TYPED, 'Kolm - Ninth Floor.mp3', 'Kolm - Ninth Floor (Oru Remix).mp3', 'Kolm - Ninth Floor (Oru Rmx).wav', '01 Kolm - Ninth Floor (Oru Remix).wav',
                           'Kolm - Ninth Floor (Live).mp3', 'Kolm - Ninth Floor (Marta Velo Remix).mp3', r'Live Sets\Kolm - Ninth Floor.mp3')
        self.assertEqual({name: n for name, _, n in found}, {
            'Kolm - Ninth Floor': 2, 'Kolm - Ninth Floor (Oru Remix)': 3, 'Kolm - Ninth Floor (Live)': 1, 'Kolm - Ninth Floor (Marta Velo Remix)': 1})

    def test_a_typed_remix_is_nothing_special(self):
        self.assertEqual(sorted_out('kolm ninth floor remix', 'Kolm - Ninth Floor (Oru Remix).mp3', 'Kolm - Ninth Floor Remix.mp3'),
                         [('Kolm - Ninth Floor (Oru Remix)', 380, 2)])

    def test_other_tracks_of_the_same_length_stay_apart(self):
        self.assertEqual([n for *_, n in sorted_out('kolm', 'Kolm - Ninth Floor.mp3', 'Kolm - Signal Hill.mp3', 'Kolm - Ninth Floor.wav')], [2, 1])

    def test_a_folder_may_have_the_artist_but_not_the_title(self):
        files = 'Kolm - Ninth Floor.mp3', r'Kolm - Ninth Floor\Kolm - Copper.mp3', r'Kolm - Ninth Floor\02 Copper.mp3', r'Kolm\01 Ninth Floor.mp3'
        for typed in (self.TYPED, 'ninth floor kolm', 'Kolm - Ninth Floor'):
            self.assertEqual(sorted_out(typed, *files), [('Kolm - Ninth Floor', 380, 2)], typed)
        self.assertEqual(sorted_out(self.TYPED, *files[1:]), [('Ninth Floor', 380, 1)], 'when no name is complete')

    def test_files_without_a_length(self):
        plain, long = ('Kolm - Ninth Floor.mp3', 210), ('Kolm - Ninth Floor (Extended Mix).mp3', 400)
        unknown = ('Kolm - Ninth Floor (Extended Mix).wav', 0)
        self.assertEqual(sorted_out(self.TYPED, plain, long, unknown),
                         [('Kolm - Ninth Floor (Extended Mix)', 400, 2), ('Kolm - Ninth Floor', 210, 1)])
        self.assertIn(('Kolm - Ninth Floor', 0, 2), sorted_out(self.TYPED, plain, ('Kolm - Ninth Floor.mp3', 400), *[('Kolm - Ninth Floor.wav', 0)] * 2),
                      'two lengths have this name')

    def test_accents_and_other_letters(self):
        self.assertEqual(sorted_out('mo dont', 'MØ - Don’t.mp3', "Mo - Don't.mp3")[0][2], 2)
        self.assertEqual(sorted_out('夜 東京', '夜 - 東京.mp3'), [('夜 - 東京', 380, 1)])

    def test_only_music(self):
        self.assertEqual(sorted_out('kolm', 'Kolm - Ninth Floor.jpg', 'Kolm - Ninth Floor.mp4', 'Kolm.nfo'), [])

    def test_strange_names(self):
        for name in ('.mp3', '-WEB.mp3', 'A1. .mp3', '____.mp3', '(kolm).mp3', '<img src=x> kolm.mp3', 'kolm' * 200 + '.mp3', r'\\\.mp3', 'A1.kolm'):
            sorted_out('kolm', name, (name, 0))

    def test_most_people_first(self):
        found = soulseek.versions([file('Kolm - A.mp3', u, seconds=100) for u in 'aaaa'] + [file('Kolm - B.mp3', u, seconds=200) for u in 'bc'], 'kolm')
        self.assertEqual([v.name for v in found], ['Kolm - B', 'Kolm - A'])

    def test_many_files_do_not_take_long(self):
        files = [file(f'Kolm - Track {i % 700}.mp3', f'u{i}', seconds=200 + i % 90) for i in range(soulseek.MOST)]
        begun = time.perf_counter()
        soulseek.versions(files, 'kolm')
        self.assertLess(time.perf_counter() - begun, 3)


class ByHand(Finding):
    """The finder with searches by hand."""

    def look(self, text, finder=None, wait=True):
        finder = finder or self.finder
        finder.look(text, self.folder)
        return self.end(finder) if wait else None

    def end(self, finder=None):
        self.assertTrue((finder or self.finder)._ended.wait(20))
        return (finder or self.finder).status()['new']

    def take(self, *names, finder=None, wait=True, **more):
        """Downloads the versions with these names."""
        finder = finder or self.finder
        rows = [v for s in finder.status()['new'] for v in s['versions']]
        finder.download([v['path'] for v in rows if v['name'] in names], self.folder, **more)
        return self.end(finder) if wait else None

    def during(self, phase, begin, act, count=1):
        """begin(), then act() while the clock stands still at this moment. It goes on after that."""
        self.world.freeze, self.world.freeze_after = phase, count
        begin()
        self.assertTrue(self.world.frozen.wait(10))
        act()
        self.world.freeze = ''
        self.world.frozen.clear()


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
        self.world.time += soulseek.DAY
        self.look('Artist - Song')
        self.assertEqual(len(self.world.what('search')), 2)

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

    def test_no_more_than_thirty(self):
        self.world.answers['artist'] = [file(f'Artist - Song {i}.mp3', f'u{n}', seconds=100 + 10 * i) for i in range(40) for n in range(i + 1)]
        s, = self.look('Artist')
        self.assertEqual(([v['people'] for v in s['versions']], s['worse']), (list(range(40, 10, -1)), 0))

    def test_no_login(self):
        none = soulseek.Finder(self.state, lambda: None, lambda: PretendNetwork(self.world), self.world)
        self.assertEqual(self.look('Artist - Song', none)[0]['state'], 'stopped')
        self.assertEqual((none.status()['state'], self.world.log), ('login', []))
        none._login = lambda: ('me', 'x')               # now there is one
        self.assertEqual(self.look('Artist - Song', none)[0]['state'], 'done')

    def test_stays_connected_for_five_minutes_only_after_a_search_by_hand(self):
        self.look('Artist - Song')
        self.assertEqual(self.world.when('close')[0] - self.world.when('search')[0], soulseek.LISTEN + soulseek.LINGER)
        self.run_all('Artist - Other')
        self.assertEqual(self.world.when('close')[1] - self.world.when('search')[1], soulseek.LISTEN)

    def test_logged_in_somewhere_else_while_only_connected(self):
        self.world.kick = [100]
        self.look('Artist - Song')
        self.assertEqual((self.finder.status()['state'], self.finder.status()['text']), ('done', ''))
        self.assertLess(self.world.when('close')[0] - self.world.when('login')[0], 110)


class Pace(ByHand):
    def typed_as_well(self, first, after):
        """Looks for better versions of two songs. This many seconds after the first search the owner types one of them."""
        self.has('a', 'b')
        self.has('c', line='other song', name='Other - Song.mp3')
        typed = []

        async def sleep(seconds, real=self.world.sleep):
            sent = self.world.when('search')
            if not typed and sent and self.world.time - sent[0] >= after:
                typed.append(self.finder.look('Artist - Song', self.folder))
            await real(seconds)
        with mock.patch.object(self.world, 'sleep', sleep):
            self.begin(*sorted(['Artist - Song', 'Other - Song'], key=lambda line: line != first))
            new = self.end()
        self.assertEqual(sorted(self.world.what('search')), ['artist song', 'other song'])
        self.assertEqual([(s['state'], len(s['versions'])) for s in new], [('done', 1)])
        self.assertEqual([t['state'] for t in self.finder.status()['tracks']], ['found', 'found'])

    def test_a_text_that_is_next_for_a_better_version_is_sent_once(self):
        self.typed_as_well('Other - Song', 5)

    def test_a_text_that_was_just_sent_for_a_better_version_is_not_sent_again(self):
        self.typed_as_well('Artist - Song', 5)

    def test_a_text_that_was_answered_for_a_better_version_is_not_sent_again(self):
        self.typed_as_well('Artist - Song', 25)

    def gaps(self, what='search'):
        times = self.world.when(what)
        return [round(b - a, 3) for a, b in zip(times, times[1:])]

    def test_the_second_search_waits_and_says_how_long(self):
        waits = []

        def second():
            self.look('second one', wait=False)
            self.look('third one', wait=False)
            for _ in range(200):                        # the clock stands still, so it stays like this
                waits.append([s['wait'] for s in self.finder.status()['new']])
        self.during('search', lambda: self.look('first one', wait=False), second)
        self.end()
        self.assertEqual(waits[-1], [40, 20, 0])
        self.assertEqual(self.world.what('search'), ['first one', 'second one', 'third one'])
        self.assertEqual((self.gaps(), len(self.world.what('login'))), ([20, 20], 1))

    def test_what_was_typed_goes_before_the_better_versions(self):
        tracks = [f'Artist - Track {c}' for c in 'abcd']
        self.during('search', lambda: self.begin(*tracks), lambda: self.look('typed now', wait=False), count=2)
        self.end()
        self.assertEqual(self.world.what('search'), ['artist track a', 'artist track b', 'typed now', 'artist track c', 'artist track d'])
        self.assertEqual((self.gaps(), len(self.world.what('login'))), ([20] * 4, 1))
        self.assertEqual({t['state'] for t in self.finder.status()['tracks']}, {'not found'})

    def test_also_before_one_that_is_waiting_already(self):
        real = self.finder._turn

        async def turn(by_hand):
            self.world.at('turn')
            if by_hand:
                await self.world.sleep(8.2)             # so the other one is ready first
            await real(by_hand)
        with mock.patch.object(self.finder, '_turn', turn):
            self.during('turn', lambda: self.begin('Artist - Track a', 'Artist - Track b', 'Artist - Track c'),
                        lambda: self.look('typed now', wait=False), count=2)
            self.end()
        self.assertEqual(self.world.what('search')[1:], ['typed now', 'artist track b', 'artist track c'])
        self.assertGreaterEqual(min(self.gaps()), 20)

    def test_better_versions_can_start_while_typed_ones_run(self):
        self.has('a', line='artist track')
        self.during('search', lambda: self.look('typed one', wait=False), lambda: self.begin('Artist - Track'))
        self.end()
        self.assertEqual((self.world.what('search'), self.gaps()), (['typed one', 'artist track'], [20]))

    def test_opening_the_app_again_keeps_the_gaps(self):
        for n, gap in enumerate((60, 0)):
            with mock.patch.object(soulseek, 'LOGIN_GAP', gap), mock.patch.object(soulseek, 'LINGER', 0):
                self.world.log.clear()
                self.look(f'first one {n}')
                self.look(f'second one {n}', self.opened())
                self.assertGreaterEqual(min(self.gaps()), 20)
                self.assertGreaterEqual(min(self.gaps('login')), gap)

    def test_lost_connection_pauses_and_goes_on(self):
        self.has('a')
        self.world.lose = [5]                           # while it listens
        s, = self.look('Artist - Song')
        self.assertEqual((s['state'], len(s['versions'])), ('done', 1), 'the answers so far')
        self.world.lose, self.world.slow = [30], {'a': 100}
        self.assertEqual(self.take('Artist - Song')[0]['versions'][0]['state'], 'found')
        self.assertGreaterEqual(min(self.gaps('login')), 35 * 60)
        self.assertEqual(len(self.world.what('search')), 1)

    def test_lost_while_only_connected_still_means_a_pause(self):
        self.world.lose = [100]
        self.look('Artist - Song')
        self.look('Artist - Other')
        self.assertGreaterEqual(self.gaps('login')[0], 35 * 60)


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
            self.finder._memory['search'] = self.world.time     # so the next ones still wait
            self.begin('Artist - Track')
            self.look('Artist - Other', wait=False)
            self.finder.stop()
        self.during('download', lambda: self.take('Artist - Song', wait=False), more)
        s = self.finder.status()
        self.assertEqual((s['state'], s['better'], s['tracks'][0]['state']), ('stopped', False, 'waiting'))
        self.assertEqual([(n['state'], [v['state'] for v in n['versions']]) for n in s['new']], [('stopped', []), ('done', [''])])
        self.assertEqual((self.files(), self.world.what('search')), ([], ['artist song']))
        self.assertFalse(os.path.exists(os.path.join(self.folder, soulseek.UNFINISHED)))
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


class NextDay(ByHand):
    """What is left after opening the app again."""

    def setUp(self):
        super().setUp()
        self.kept = os.path.join(os.path.dirname(self.state), 'answers.json')

    def test_answers_are_still_there(self):
        self.has('a', 'b')
        before = self.look('Artist - Song')
        again = self.opened()
        self.assertEqual(self.look('Artist - Song', again), before)
        self.assertEqual((len(self.world.what('search')), len(self.world.what('login'))), (1, 1))
        self.assertEqual(self.take('Artist - Song', finder=again)[0]['versions'][0]['state'], 'found')

    def test_does_not_wait_behind_another_search(self):
        self.has('a')
        self.look('Artist - Song')
        again, seen = self.opened(), []

        def second():
            self.look('Artist - Song', again, wait=False)
            for _ in range(500):
                seen[:] = [s['state'] for s in again.status()['new']]
                if seen[0] == 'done':
                    break
                time.sleep(.005)
        self.during('search', lambda: self.look('Artist - Other', again, wait=False), second, count=2)
        self.end(again)
        self.assertEqual(seen, ['done', 'looking'])

    def test_also_what_came_before_it_was_stopped(self):
        self.has('a')
        self.world.freeze = 'search'
        self.look('Artist - Song', wait=False)
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.world.freeze = ''
        self.world.frozen.clear()
        self.assertEqual(len(self.look('Artist - Song', self.opened())[0]['versions']), 1)
        self.assertEqual(len(self.world.what('search')), 1)

    def test_not_for_longer_than_a_day(self):
        self.has('a')
        self.look('Artist - Song')
        self.world.time += soulseek.DAY
        self.look('Artist - Other', self.opened())
        self.look('Artist - Song', self.opened())
        self.assertEqual(self.world.what('search'), ['artist song', 'artist other', 'artist song'])

    def test_a_file_that_is_in_use_for_a_moment(self):
        self.has('a')
        before = self.look('Artist - Song')
        with busy(self.kept, 1):
            self.assertEqual(self.look('Artist - Song', self.opened()), before)
        self.assertEqual(len(self.world.what('search')), 1)

    def test_damaged_file(self):
        self.has('a')
        self.look('Artist - Song')
        with open(self.kept, encoding='utf-8') as f:
            good = f.read()
        for bad in ('', '{"art', '[]', '{"artist song": 5}', '{"artist song": {"when": "x", "files": []}}', good.replace('60', '"60"'), good.replace('"a"', '7')):
            with open(self.kept, 'w', encoding='utf-8') as f:
                f.write(bad)
            s, = self.look('Artist - Song', self.opened())
            self.assertEqual(s['state'], 'again', bad)
            self.assertRegex(s['note'], r'^\d\d:\d\d$')
        self.assertEqual(len(self.world.what('search')), 1)

    def test_not_more_than_twenty_searches_and_two_thousand_files(self):
        kept = soulseek.Answers(self.kept, self.world.time)
        for i in range(25):
            kept.keep(f'text {i}', self.world.time, [file('x.mp3')])
        self.assertEqual(list(soulseek.Answers(self.kept, self.world.time)), [f'text {i}' for i in range(5, 25)])
        self.world.answers['artist'] = [file(f'Artist - {i}.mp3', f'u{i}') for i in range(2500)]
        self.look('Artist')
        with open(self.kept, encoding='utf-8') as f:
            self.assertEqual(len(json.load(f)['artist']['files']), 2000)

    def test_better_versions_leave_nobodys_name_behind(self):
        self.has('stranger')
        self.run_all('Artist - Song')
        self.assertFalse(os.path.exists(self.kept))

    def test_a_disk_that_is_full_only_forgets_them(self):
        self.has('a')
        real = files.write
        with mock.patch.object(files, 'write', lambda path, text: real(path, text) if path == self.state else self.full()):
            self.assertEqual(self.look('Artist - Song')[0]['state'], 'done')

    def full(self):
        raise OSError(28, 'No space left')


class Buttons(unittest.TestCase):
    """What the page calls, without a network and without the real login."""

    def setUp(self):
        self.login, self.finder = ('me', 'secret'), mock.Mock()
        self.finder.knows.return_value = False
        for target, name, value in ((soulseek, 'load_login', lambda: self.login), (soulseek, 'Finder', mock.Mock(return_value=self.finder)),
                                    (settings, 'new_files', lambda: 'C:/new'), (settings, 'load', lambda: dict(share='C:/share')),
                                    (os, 'startfile', mock.Mock())):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Api()

    def test_too_short(self):
        for text in ('', ' ', 'ab', 'a - b', '!!!!'):
            self.assertEqual(self.api.look(text), 'short', text)
        self.finder.look.assert_not_called()
        self.assertEqual(self.api.look('ab1'), '')

    def test_login_first(self):
        self.login = None
        self.assertEqual((self.api.look('Kolm'), self.api.download(['x'])), ('login', 'login'))
        self.finder.look.assert_not_called()
        self.finder.download.assert_not_called()

    def test_what_is_there_needs_no_login(self):
        self.api.look('Kolm')
        self.login, self.finder.knows.return_value = None, True
        self.assertEqual(self.api.look('Kolm'), '')

    def test_the_player_decides(self):
        for goal, flac in (({}, False), (dict(player='CDJ-2000NXS'), False), (dict(player='CDJ-3000'), True), (dict(player='XDJ-XZ'), True),
                               (dict(player='CDJ-2000NXS', goal=dict(player='CDJ-3000')), True)):       # the last one of a gig
            with mock.patch.object(settings, 'load', lambda: goal):
                self.api.look('Kolm')
                self.api.download(['x'])
            got, types = self.finder.good_enough.call_args.args
            self.assertEqual((got, '.flac' in types), (320, flac))
            refuse = self.finder.download.call_args.args[3]
            self.assertEqual(refuse(dict(problems=players.problems('FLAC', 'flac', 44100, 16))), not flac)

    def test_plays_only_what_it_downloaded(self):
        new = dict(path='new: kolm', state='found', new=__file__)
        self.finder.status.side_effect = lambda: dict(state='done', text='', new=[dict(versions=[dict(new), dict(new, new='C:/gone.mp3')])])
        self.api.look('Kolm')
        self.assertEqual([v['new'] for v in self.api.finding()['new'][0]['versions']], [__file__, ''])
        for path in ('C:/gone.mp3', '', 'C:/Windows/notepad.exe', __file__):
            self.api.play(path)
        os.startfile.assert_called_once_with(__file__)
