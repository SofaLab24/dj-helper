"""python -m unittest - asking several people for one track, and several tracks at once."""
import asyncio
import os
import shutil
from unittest import mock

from soulseek import choosing, downloads, pace
from tests.soulseek.world import Finding, PretendNetwork, file


class AskingSeveral(Finding):
    """Many people have a queue, so more and more of them are asked until one starts to send."""

    def asked(self):
        """Who was asked, and how many seconds after the first one."""
        times = self.world.when('download')
        return [(user, t - times[0]) for user, t in zip(self.world.what('download'), times)]

    def texts(self, *lines):
        """Runs, and -> all the texts that the first row had"""
        seen, real = [], PretendNetwork.progress

        def progress(net, t):
            text = self.finder.status()['tracks'][0]['text']
            if text not in seen:
                seen.append(text)
            return real(net, t)
        with mock.patch.object(PretendNetwork, 'progress', progress):
            self.run_all(*lines)
        return seen

    def test_next_one_after_ten_seconds_and_the_first_stays_in_line(self):
        self.has('silent', 'silent 2', 'good')
        self.world.nobody_sends = {'silent', 'silent 2'}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.asked(), [('silent', 0), ('silent 2', 10), ('good', 20)])
        self.assertGreater(min(self.world.when('drop')), self.world.when('download')[2])
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_one_who_starts_in_time_is_the_only_one_asked(self):
        self.has('a', 'b')
        self.world.late, self.world.slow = {'a': 9}, {'a': 60}
        self.run_all('Artist - Song')
        self.assertEqual(self.world.what('download'), ['a'])

    def test_whoever_starts_first_wins_also_the_first_one_asked(self):
        self.has('a', 'b', 'c')
        for late, winner in (({'a': 25, 'b': 99, 'c': 99}, 'a'), ({'a': 99, 'b': 13, 'c': 99}, 'b')):
            self.world.late = late
            self.world.log.clear()
            t = self.run_all('Artist - Song')['tracks'][0]
            self.assertEqual(self.world.what('download'), ['a', 'b', 'c'])
            self.assertEqual(self.world.what('drop')[-1], winner)
            with open(t['new']) as f:
                self.assertEqual(f.read(), winner)
            os.remove(t['new'])

    def test_the_others_are_taken_back_at_once(self):
        self.has('a', 'b', 'c')
        self.world.late, self.world.slow = {'a': 25, 'b': 99, 'c': 99}, {'a': 60}
        self.run_all('Artist - Song')
        drops = dict(zip(self.world.what('drop'), self.world.when('drop')))
        begun = self.world.when('download')[0]
        self.assertEqual({u: round(t - begun) for u, t in drops.items() if u != 'a'}, dict(b=26, c=26))
        self.assertGreaterEqual(drops['a'] - begun, 25 + 60)

    def test_two_start_in_the_same_moment(self):
        self.has('a', 'b')
        self.world.late = dict(a=15, b=5)
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('drop'), ['b', 'a'])
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_refusal_asks_the_next_one_right_away(self):
        self.has('no', 'no 2', 'good')
        self.world.refuses = {'no', 'no 2'}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.asked(), [('no', 0), ('no 2', .5), ('good', 1)])

    def test_who_refuses_is_asked_once_and_taken_back_right_away(self):
        self.has('no', 'no 2', 'late')
        self.world.refuses, self.world.late = {'no', 'no 2'}, {'late': 40}
        self.world.answers['artist other'] = [file('Artist - Other.mp3', u) for u in ('no', 'no 2')]
        s = self.run_all('Artist - Song', 'Artist - Other')
        self.assertEqual([(t['state'], t['text']) for t in s['tracks']], [('found', 'MP3 320'), ('not found', '2 did not arrive')])
        self.assertEqual(self.world.what('download'), ['no', 'no 2', 'late', 'no', 'no 2'])
        asked, back = self.world.when('download'), self.world.when('drop')
        self.assertEqual([round(back[i] - asked[i], 3) for i in (0, 1)], [.5, .5])

    def test_what_others_sent_is_deleted_right_away(self):
        async def download(net, file, path, real=PretendNetwork.download):
            open(path, 'w').close()
            return await real(net, file, path)
        self.has('no', 'late', 'good')
        self.world.refuses, self.world.late = {'no'}, dict(late=99, good=5)
        with mock.patch.object(PretendNetwork, 'download', download):
            self.run_all('Artist - Song')
        self.assertEqual(self.world.what('download'), ['no', 'late', 'good'])
        self.assertEqual([len(there) for there in self.world.what('check')], [1])

    def test_one_who_was_taken_back_is_asked_again_after_a_fake(self):
        self.has('late', 'fake', 'silent')
        self.world.late, self.world.nobody_sends = {'late': 15}, {'silent'}
        self.world.bad = dict(fake=('FAKE', 128))
        t = self.run_all('Artist - Song')['tracks'][0]
        self.assertEqual((t['state'], self.files()), ('found', ['Artist - Song.mp3']))
        self.assertEqual(self.world.what('download'), ['late', 'fake', 'silent', 'late'], 'first those who were not asked yet')

    def test_also_after_one_that_breaks_off(self):
        self.has('late', 'breaks off')
        self.world.late, self.world.breaks_off = {'late': 15}, {'breaks off'}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['late', 'breaks off', 'late'])

    def test_nobody_sends(self):
        for people, seconds, text in ((1, 60, '1 did not arrive'), (7, 120, '7 did not arrive'), (30, 160, '11 did not arrive')):
            users = [f'user {i}' for i in range(people)]
            self.has(*users, line=f'artist song {people}', name=f'Artist - Song {people}.mp3')
            self.world.nobody_sends = set(users)
            self.world.log.clear()
            t = self.run_all(f'Artist - Song {people}')['tracks'][0]
            self.assertEqual((t['state'], t['text']), ('not found', text))
            self.assertEqual(self.world.when('close')[0] - self.world.when('download')[0], seconds)
            self.assertLessEqual(self.most_at_once(), 10)

    def test_refusals_do_not_make_it_longer(self):
        users = [f'user {i}' for i in range(40)]
        self.has(*users)
        self.world.nobody_sends = set(users)
        real = PretendNetwork.progress
        with mock.patch.object(PretendNetwork, 'progress',
                               lambda net, t: ('failed', 0) if self.world.time - t['begun'] > 50 else real(net, t)):
            self.run_all('Artist - Song')
        self.assertLessEqual(self.world.when('close')[0] - self.world.when('download')[0], 160)

    def test_who_does_not_start_uses_up_no_try(self):
        silent, fakes = [f'silent {i}' for i in range(6)], [f'fake {i}' for i in range(4)]
        self.has(*silent, *fakes, 'good', 'too many')
        self.world.nobody_sends, self.world.bad = set(silent), {u: ('FAKE', 128) for u in fakes}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertIn('good', self.world.what('download'))
        self.assertNotIn('too many', self.world.what('download'))

    def test_stands_still_for_half_a_minute(self):
        self.has('stalls', 'good')
        self.world.stalls = {'stalls'}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        (_, _), (user, seconds) = self.asked()
        self.assertEqual(user, 'good')
        self.assertAlmostEqual(seconds, 30, delta=1)

    def test_same_person_is_never_asked_twice_at_once(self):
        names = ('Artist - Song.mp3', 'Artist - Song.wav')
        self.world.answers = {'artist song': [file(n, u) for u in ('anna', 'ben') for n in names],
                              'artist song b': [file('Artist - Song b.mp3', u) for u in ('anna', 'ben', 'carl')]}
        self.world.nobody_sends, self.world.late = {'anna'}, {'ben': 45, 'carl': 5}
        s = self.run_all('Artist - Song', 'Artist - Song b')
        self.assertEqual([t['state'] for t in s['tracks']], ['found', 'found'])
        self.assertEqual(self.world.what('download')[:3], ['anna', 'ben', 'carl'], 'the second track skips who is asked already')
        self.most_at_once()

    def test_waits_for_somebody_who_is_still_sending_another_track(self):
        self.world.answers = {'artist song': [file('Artist - Song.mp3', 'anna')],
                              'artist song b': [file('Artist - Song b.mp3', u) for u in ('anna', 'ben')]}
        self.world.slow, self.world.nobody_sends = {'anna': 300}, {'ben'}
        s = self.run_all('Artist - Song', 'Artist - Song b')
        self.assertEqual([t['state'] for t in s['tracks']], ['found', 'found'])
        self.assertEqual(self.world.what('download'), ['anna', 'ben', 'anna'])
        self.most_at_once()

    def test_texts(self):
        self.has('a', 'b', 'c')
        self.world.nobody_sends = {'a', 'b'}
        texts = self.texts('Artist - Song')
        self.assertEqual(texts[:3], ['Waiting for the download to start', 'Asked 2 people, waiting for the first to start',
                                     'Asked 3 people, waiting for the first to start'])
        self.assertRegex(texts[3], r'^Downloading \d+%$')

    def test_lost_connection_while_several_wait(self):
        self.has('a', 'b', 'c')
        self.world.late, self.world.lose = dict(a=99, b=99, c=13), [20 + 25]
        s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['tracks'][0]['state'], self.files()), ('done', 'found', ['Artist - Song.mp3']))
        self.assertEqual(self.world.what('download'), ['a', 'b', 'c'] * 2)
        self.assertEqual((self.world.left_behind, len(self.world.what('login'))), ([[], []], 2))

    def stop_when(self, phase, count):
        self.world.freeze, self.world.freeze_after = phase, count
        self.begin('Artist - Song')
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.assertEqual((self.finder.status()['state'], self.world.left_behind), ('stopped', [[]]))
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))
        self.assertEqual((self.files(), self.finder._downloads._busy, self.finder._downloads._needed), ([], set(), {}))

    def test_stop_while_several_wait(self):
        self.has('a', 'b', 'c')
        self.world.nobody_sends = {'a', 'b', 'c'}
        self.stop_when('download', 3)

    def stop_while_taking_back(self, count):
        async def drop(net, t):
            self.world.at('drop', t['file'].user)
            await asyncio.sleep(.1)
            net.busy.remove(t['path'])
        with mock.patch.object(PretendNetwork, 'drop', drop):
            self.stop_when('drop', count)

    def test_stop_while_the_others_are_taken_back(self):
        self.has('a', 'b', 'c')
        self.world.nobody_sends = {'a', 'b'}
        self.stop_while_taking_back(2)

    def test_stop_in_the_moment_a_download_is_done(self):
        self.has('a')
        self.stop_while_taking_back(1)


class SideBySide(Finding):
    """The downloads run next to the searches."""
    kind = 'slow'

    SONGS = [f'Artist - Song {c}' for c in 'abcdefgh']

    def setUp(self):
        super().setUp()
        for i, song in enumerate(self.SONGS):       # everybody has one of them
            self.has(f'user {i}', line=choosing.spaced(song).lower(), name=f'{song}.mp3')

    def test_searches_go_on_while_downloads_stand_still(self):
        self.world.nobody_sends = {f'user {i}' for i in range(8)}
        self.run_all(*self.SONGS)
        times = self.world.when('search')
        self.assertEqual([round(b - a, 3) for a, b in zip(times, times[1:])], [20] * 7)

    def test_five_at_once_and_the_others_wait(self):
        self.world.nobody_sends = {f'user {i}' for i in range(8)}
        seen = []
        real = PretendNetwork.progress

        def progress(net, t):
            s = self.finder.status()
            seen.append((s['downloading'], [t['text'] for t in s['tracks']].count('Waiting for a free download place')))
            return real(net, t)
        with mock.patch.object(PretendNetwork, 'progress', progress), \
                mock.patch.object(pace, 'SEARCH_GAP', 13), mock.patch.object(downloads, 'GIVE_UP', 150):
            s = self.run_all(*self.SONGS)
        self.assertEqual(self.most_at_once(), 5)
        self.assertEqual(max(seen), (5, 3))
        self.assertEqual([t['text'] for t in s['tracks']], ['1 did not arrive'] * 8)

    def test_only_one_from_the_same_person(self):
        for song in self.SONGS[:3]:
            self.has('anna', line=choosing.spaced(song).lower(), name=f'{song}.mp3')
        self.has('anna', 'ben', line='artist song d', name='Artist - Song d.mp3')
        self.world.slow = {'anna': 100}
        s = self.run_all(*self.SONGS[:4])
        self.assertEqual([t['state'] for t in s['tracks']], ['found'] * 4)
        self.assertEqual(self.most_at_once(), 2)
        self.assertEqual(self.world.what('download'), ['anna', 'ben', 'anna', 'anna'], 'song d comes from somebody else')

    def test_one_lost_connection_is_one_pause_and_no_new_search(self):
        self.world.slow = {f'user {i}': 500 for i in range(8)}
        self.world.lose = [115]                     # five of them are downloading, six were searched
        s = self.run_all(*self.SONGS)
        self.assertEqual([t['state'] for t in s['tracks']], ['found'] * 8)
        self.assertEqual(len(self.world.what('search')), 8)
        self.assertEqual((len(self.world.what('login')), len(self.world.what('close'))), (2, 2))
        pause = self.world.when('login')[1] - self.world.when('close')[0]
        self.assertTrue(35 * 60 <= pause <= 35 * 60 + 5, pause)
        self.assertEqual(self.world.left_behind, [[], []])
        self.assertEqual(self.finder._line._losses, 1)

    def test_somebody_who_breaks_off_is_not_a_lost_connection(self):
        self.world.breaks_off = {'user 0'}
        s = self.run_all(*self.SONGS[:2])
        self.assertEqual([t['state'] for t in s['tracks']], ['not found', 'found'])
        self.assertEqual(len(self.world.what('login')), 1)

    def test_stop_with_several_downloads_leaves_nothing(self):
        self.world.slow = {f'user {i}': 500 for i in range(8)}
        self.world.freeze, self.world.freeze_after = 'download', 5
        self.begin(*self.SONGS)
        self.assertTrue(self.world.frozen.wait(10))
        self.assertEqual(self.finder.status()['downloading'], 5)
        self.assertEqual(len(os.listdir(os.path.join(self.folder, downloads.UNFINISHED))), 4, 'the last one just began')
        self.finder.stop()
        s = self.finder.status()
        self.assertEqual((s['state'], s['downloading'], {t['state'] for t in s['tracks']}), ('stopped', 0, {'waiting'}))
        self.assertEqual(self.files(), [])
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))

    def test_a_better_one_is_called_like_the_old_track(self):
        self.has('anna', name=r'Artist - Album\04 Song [www.tracks.example].mp3')
        self.assertEqual((self.run_all('Artist - Song')['tracks'][0]['state'], self.files()), ('found', ['Artist - Song.mp3']))

    def test_same_name_at_the_same_moment(self):
        self.has('user 0', 'user 1', line='artist song a', name='Artist - Song a.mp3')
        s = self.run_all('Artist - Song: a', 'Artist - Song? a')
        self.assertEqual(self.files(), ['Artist - Song- a (2).mp3', 'Artist - Song- a.mp3'])
        self.assertEqual(len({t['new'] for t in s['tracks']}), 2)
        self.assertEqual([t['state'] for t in self.saved()['tracks'].values()], ['found', 'found'])

    def test_no_more_than_two_checks_at_once(self):
        self.world.slow = {f'user {i}': 200 - 20 * i for i in range(5)}      # all of them arrive together
        self.world.check_takes = .05
        self.run_all(*self.SONGS[:5])
        self.assertEqual(self.world.most_checks, 2)

    def test_disk_has_to_fit_what_is_still_coming(self):
        for i, song in enumerate(self.SONGS):
            self.has(f'user {i}', line=choosing.spaced(song).lower(), name=f'{song}.mp3', size=10 ** 9)
        self.world.slow = {f'user {i}': 500 for i in range(8)}
        with mock.patch.object(shutil, 'disk_usage', return_value=mock.Mock(free=2.6e9)):
            s = self.run_all(*self.SONGS)
        self.assertEqual((s['text'], len(self.world.what('download'))), ('The disk is almost full.', 2))

    def test_disk_has_to_fit_only_the_rest_of_what_is_coming(self):
        def progress(net, t):                       # after 20 of its 100 seconds, when the second one is asked, .8 GB are missing
            age = self.world.time - t['begun']
            open(t['path'], 'w').close()
            return 'done' if age >= 100 else 'running', age * 10 ** 7
        for i, song in enumerate(self.SONGS[:4]):
            self.has(f'user {i}', line=choosing.spaced(song).lower(), name=f'{song}.mp3', size=10 ** 9)
        # .8, 1 for the second one and .5 to spare
        for free, text, songs in ((2.25e9, 'The disk is almost full.', self.SONGS[:2]), (2.35e9, '', self.SONGS[2:4])):
            with mock.patch.object(shutil, 'disk_usage', return_value=mock.Mock(free=free)), mock.patch.object(PretendNetwork, 'progress', progress):
                self.assertEqual(self.run_all(*songs)['text'], text)

    def two_large_ones(self, slow):
        for i, song in enumerate(self.SONGS[:2]):
            self.has(f'user {i}', line=choosing.spaced(song).lower(), name=f'{song}.mp3', size=10 ** 9)
        self.world.late, self.world.slow = {'user 0': 40}, slow
        with mock.patch.object(shutil, 'disk_usage', return_value=mock.Mock(free=1.6e9)):
            return self.run_all(*self.SONGS[:2])['text']

    def test_waiting_in_line_needs_no_room_on_the_disk(self):
        self.assertEqual(self.two_large_ones({}), '')

    def test_disk_is_checked_again_when_it_starts(self):
        self.assertEqual(self.two_large_ones({'user 1': 99}), 'The disk is almost full.')
