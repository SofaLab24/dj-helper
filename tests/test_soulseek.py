"""python -m unittest - looking for better versions, with a pretend Soulseek and a made-up clock: no network, no waiting."""
import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

import soulseek
from soulseek import File, safe_name, shorter
from tests.sounds import busy


def file(name, user='anna', size=100, kbps=320, seconds=60, free=True, queue=0, speed=1):
    return File(user, name, size, kbps, seconds, free, queue, speed)


def fits(name, line='Artist - Song', whole=None, seconds=60, limit=320, types=soulseek.TYPES, **more):
    return soulseek.fits(file(name, **more), line, whole or line, seconds, limit, types)


class Choosing(unittest.TestCase):
    def test_every_word_has_to_be_there(self):
        self.assertTrue(fits(r'Music\Artist - Song.mp3'))
        self.assertFalse(fits(r'Music\Artist - Other.mp3'))
        self.assertFalse(fits(r'Music\Somebody - Song.mp3'))

    def test_artist_may_be_the_folder_but_the_title_may_not(self):
        self.assertTrue(fits(r'Artist\01 Song.mp3'))
        self.assertFalse(fits(r'Song\Artist - Track 1.mp3'))

    def test_accents_capitals_and_apostrophes(self):
        self.assertTrue(fits('BEYONCE - Dont Stop.mp3', 'Beyoncé - Don’t Stop'))
        self.assertTrue(fits('Mø - Łove.mp3', 'MO - Love'))
        self.assertTrue(fits('夜 - 東京.mp3', '夜 - 東京'))

    def test_types(self):
        self.assertFalse(fits('Artist - Song.flac'))
        self.assertTrue(fits('Artist - Song.FLAC', types=('.flac',)))
        self.assertFalse(fits('Artist - Song.mp3.exe'))
        self.assertFalse(fits('Artist - Song.mp3', size=0))

    def test_claimed_bitrate(self):
        self.assertFalse(fits('Artist - Song.mp3', kbps=256))
        self.assertTrue(fits('Artist - Song.mp3', kbps=256, limit=256))
        self.assertTrue(fits('Artist - Song.mp3', kbps=0), 'unknown')
        self.assertTrue(fits('Artist - Song.wav', kbps=1), 'only counts for MP3')

    def test_length(self):
        self.assertTrue(fits('Artist - Song.mp3', seconds=65))
        self.assertFalse(fits('Artist - Song.mp3', seconds=66))
        self.assertTrue(soulseek.fits(file('Artist - Song.mp3', seconds=0), 'Artist - Song', 'Artist - Song', 300, 320, ('.mp3',)))
        self.assertTrue(fits('Artist - Song.mp3', seconds=0))

    def test_another_version(self):
        for name in ('Song (Joe Remix)', 'Song (Radio Edit)', 'Song live', 'Song [Instrumental]', 'Song (A Cappella)',
                     'Song karaoke', 'Song (cover)', 'Song BOOTLEG', 'Song_mashup'):
            self.assertFalse(fits(f'Artist - {name}.mp3'), name)
        self.assertTrue(fits('Artist - Song (Joe Remix).mp3', 'Artist - Song (Joe Remix)'))
        self.assertTrue(fits(r'Live Sets\Artist - Song.mp3'), 'only the name counts')

    def test_best_first(self):
        files = [file('a.mp3', 'busy', free=False, speed=99), file('a.mp3', 'queue', queue=3), file('a.mp3', 'slow'),
                 file('a.mp3', 'far', seconds=63, speed=99), file('a.wav', 'lossless', queue=9),
                 file('a.mp3', 'fast', speed=9), file('a.wav', 'busy lossless', free=False)]
        self.assertEqual([f.user for f in sorted(files, key=lambda f: soulseek.order(f, 60))],
                         ['lossless', 'busy lossless', 'fast', 'slow', 'far', 'queue', 'busy'])


class SearchText(unittest.TestCase):
    def test_punctuation_becomes_spaces(self):
        self.assertEqual(soulseek._spaced('AC/DC - T.N.T. (-live) *x _y'), 'AC DC T N T live x y')

    def test_shorter(self):
        for line, less in (('Artist - Song (Original Mix)', 'Artist - Song'),
                           ('Artist - Song [Label 001]', 'Artist - Song'),
                           ('Artist - Song (Joe Remix) [Label]', 'Artist - Song (Joe Remix)'),
                           ('Artist feat. Some Body - Song', 'Artist - Song'),
                           ('Artist - Song ft. Some Body (Joe Remix)', 'Artist - Song (Joe Remix)'),
                           ('Artist - Song - Original Mix', 'Artist - Song'),
                           ('Artist - 6 Ft Under', 'Artist - 6 Ft Under'),
                           ('Artist - Song', 'Artist - Song')):
            self.assertEqual(shorter(line), less)


class NamesFromStrangers(unittest.TestCase):
    def test_only_the_last_part_and_only_what_windows_allows(self):
        for path, name in ((r'..\..\x.mp3', 'x.mp3'), ('C:evil.mp3', 'C-evil.mp3'), (r'C:\Windows\a.mp3', 'a.mp3'),
                           ('../../y.wav', 'y.wav'), (r'\\server\share\z.mp3', 'z.mp3'), ('CON.mp3', '_CON.mp3'),
                           ('nul.x.mp3', '_nul.x.mp3'), ('com1 .mp3', '_com1.mp3'), ('a<b>"c"|d?*.mp3', 'a-b--c--d--.mp3'),
                           ('a\0\n\u202eb.mp3', 'ab.mp3'), ('. . .mp3', 'track.mp3'), (' ..song. .mp3', 'song.mp3'),
                           ('Šokiai 夜.mp3', 'Šokiai 夜.mp3')):
            self.assertEqual(safe_name(path), name)

    def test_not_too_long(self):
        self.assertEqual(len(safe_name('x' * 999 + '.mp3')), 124)


class Login(unittest.TestCase):
    TARGET = 'DJ Helper test'

    def setUp(self):
        soulseek.forget_login(self.TARGET)
        self.addCleanup(soulseek.forget_login, self.TARGET)

    def test_save_load_forget(self):
        self.assertIsNone(soulseek.load_login(self.TARGET))
        soulseek.save_login('Žąsis', 'pass wörd 夜', self.TARGET)
        self.assertEqual(soulseek.load_login(self.TARGET), ('Žąsis', 'pass wörd 夜'))
        soulseek.save_login('b', 'new', self.TARGET)
        self.assertEqual(soulseek.load_login(self.TARGET), ('b', 'new'))
        soulseek.forget_login(self.TARGET)
        self.assertIsNone(soulseek.load_login(self.TARGET))


class Messages(unittest.TestCase):
    def said(self, text, server=True):
        net = soulseek.Network()
        net._client = mock.Mock()                   # still connected
        net._message(mock.Mock(message=mock.Mock(message=text, is_server_message=lambda: server)))
        return net.trouble()

    def test_banned_counts_as_lost_when_the_server_says_so(self):
        self.assertEqual(self.said('You have been banned for 30 minutes.'), 'lost')
        self.assertEqual(self.said('Welcome'), '')
        self.assertEqual(self.said('You are banned', server=False), '')


class LibrarySettings(unittest.TestCase):
    def test_leaves_the_router_alone_and_never_reconnects_by_itself(self):
        with mock.patch.dict(os.environ, DEBUG='yes', NETWORK='x'):
            s = soulseek.Network.settings('me', 'x', '', 'C:/new')
        self.assertFalse(s.network.upnp.enabled)
        self.assertFalse(s.network.server.reconnect.auto)
        self.assertEqual(s.shares.directories, [])

    def test_shares_only_the_folder_that_was_given(self):
        s = soulseek.Network.settings('me', 'x', os.path.dirname(__file__), 'C:/new')
        self.assertEqual([(d.path, d.share_mode.value) for d in s.shares.directories], [(os.path.dirname(__file__), 'everyone')])

    def test_another_port_when_the_usual_one_is_taken(self):
        with soulseek.socket.socket() as s:
            s.bind(('0.0.0.0', 0))
            taken = s.getsockname()[1]
            self.assertNotIn(soulseek._free_port(taken), (0, taken))


class World:
    """The pretend Soulseek, its clock and everything that happened in it."""

    def __init__(self):
        self.time, self.log, self.answers, self.bad, self.lose, self.kick = 1e9, [], {}, {}, [], []
        self.nobody_sends, self.stalls, self.refused = set(), set(), None
        self.freeze, self.freeze_after, self.frozen = '', 1, threading.Event()
        self.waiting, self.checking = {}, 0
        self.slow, self.breaks_off, self.left_behind = {}, set(), []         # slow: seconds that a download takes
        self.late, self.refuses = {}, set()         # late: seconds until somebody starts to send
        self.check_takes, self.checks, self.most_checks = 0, 0, 0

    # the clock. It only moves on when nobody has anything else to do
    def now(self):
        return self.time

    async def sleep(self, seconds):
        me = object()
        self.waiting[me] = until = self.time + seconds
        try:
            while self.time < until:
                for _ in range(5):
                    await asyncio.sleep(0)
                if self.frozen.is_set() or self.checking:       # frozen: until somebody presses stop
                    await asyncio.sleep(.001)
                elif until == min(self.waiting.values()):
                    self.time = max(self.time, until)
        finally:
            del self.waiting[me]

    async def to_thread(self, work, real=asyncio.to_thread):
        self.checking += 1
        try:
            return await real(work)
        finally:
            self.checking -= 1

    def at(self, phase, detail=''):
        self.log.append((phase, self.time, detail))
        if phase == self.freeze and len(self.what(phase)) >= self.freeze_after:
            self.frozen.set()

    def when(self, phase):
        return [t for p, t, _ in self.log if p == phase]

    def what(self, phase):
        return [d for p, _, d in self.log if p == phase]

    # in the place of realquality.scan
    def scan(self, paths):
        self.at('check', os.listdir(os.path.dirname(paths[0])))
        self.checks += 1
        self.most_checks = max(self.most_checks, self.checks)
        time.sleep(self.check_takes)
        self.checks -= 1
        with open(paths[0]) as f:
            name = f.read()
        verdict, level, *stops = self.bad.get(name, (soulseek.q.OK, 320))
        yield {**soulseek.q.result(paths[0], verdict), 'level': level, 'claims': 'WAV lossless' if paths[0].endswith('.wav') else 'MP3 320', 'stops': sum(stops)}


class PretendNetwork:
    def __init__(self, world):
        self.world, self.gone, self.busy = world, '', []

    async def open(self, name, password, share, folder):
        self.world.at('login')
        if self.world.refused:
            raise self.world.refused
        self.since = self.world.time

    async def close(self):
        self.world.at('close')
        self.world.left_behind.append(list(self.busy))

    def trouble(self):
        for times, what in ((self.world.lose, 'lost'), (self.world.kick, 'kicked')):
            if times and self.world.time >= self.since + times[0]:
                times.pop(0)
                self.gone = what
        return self.gone

    async def search(self, text):
        self.world.at('search', text)
        return text

    def answers(self, text):
        return self.world.answers.get(text, [])

    async def download(self, file, path):
        self.world.at('download', file.user)
        self.busy.append(path)
        return dict(file=file, path=path, begun=self.world.time)

    def progress(self, t):
        name = t['file'].user
        age = self.world.time - t['begun'] - self.world.late.get(name, 0)
        if name in self.world.refuses:
            return 'failed', 0
        if name in self.world.nobody_sends or age < 0:
            return 'running', 0
        with open(t['path'], 'w') as f:
            f.write(name)
        if name in self.world.stalls:
            return 'running', 50
        if name in self.world.breaks_off:
            return 'running' if age < 2 else 'failed', 50
        takes = self.world.slow.get(name, 3)
        return ('done', 100) if age > takes else ('running', int(age / takes * 99))

    async def drop(self, t):
        self.world.at('drop', t['file'].user)
        self.busy.remove(t['path'])


class Finding(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder, self.state = os.path.join(tmp.name, 'new'), os.path.join(tmp.name, 'app', 'soulseek.json')
        self.world = World()
        for target, name in ((soulseek.q, 'scan'), (soulseek.asyncio, 'to_thread')):
            patch = mock.patch.object(target, name, getattr(self.world, name))
            patch.start()
            self.addCleanup(patch.stop)
        self.finder = self.opened()

    def opened(self):
        """As after opening the app again."""
        return soulseek.Finder(self.state, lambda: ('me', 'secret pass'), lambda: PretendNetwork(self.world), self.world)

    def begin(self, *lines, finder=None, **more):
        wanted = [dict(path=f'C:/{line}.mp3', search=line, seconds=60, lossless=more.pop('lossless', False)) for line in lines]
        (finder or self.finder).start(wanted, more.pop('limit', 320), self.folder, **more)

    def run_all(self, *lines, finder=None, **more):
        finder = finder or self.finder
        self.begin(*lines, finder=finder, **more)
        self.assertTrue(finder._ended.wait(20))
        return finder.status()

    def has(self, *users, line='artist song', name='Artist - Song.mp3', size=None):
        self.world.answers[line] = [file(name, user, size=size or 100 + i, speed=100 - i)
                                    for i, user in enumerate(users)]

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.folder) for d, _, fs in os.walk(self.folder) for f in fs)

    def saved(self):
        with open(self.state, encoding='utf-8') as f:
            return json.load(f)

    def most_at_once(self):
        now, most = [], []
        for phase, _, user in self.world.log:
            if phase == 'download':
                self.assertNotIn(user, now, 'two from the same person')
                now.append(user)
                most = max(most, list(now), key=len)
            elif phase == 'drop':
                now.remove(user)
        return len(most)


class Tracks(Finding):
    def test_nothing_happens_before_start(self):
        self.assertEqual(self.finder.status(), dict(state='idle', text='', until=0, total=0, searched=0, done=0, found=0,
                                                     downloading=0, tracks=[], better=False, new=[]))
        self.assertEqual(self.world.log, [])

    def test_found(self):
        self.has('anna')
        s = self.run_all('Artist - Song')
        new = os.path.join(self.folder, 'Artist - Song.mp3')
        self.assertEqual(s, dict(state='done', text='', until=0, total=1, searched=1, done=1, found=1, downloading=0, better=False, new=[], tracks=[
            dict(path='C:/Artist - Song.mp3', search='Artist - Song', state='found', text='MP3 320', new=new)]))
        self.assertEqual(self.files(), ['Artist - Song.mp3'])
        self.assertFalse(os.path.exists(os.path.join(self.folder, soulseek.UNFINISHED)))

    def test_the_best_version_goes_first(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'quick', speed=99), file('Artist - Song.wav', 'lossless', free=False)]
        self.run_all('Artist - Song')
        self.assertEqual(self.world.what('download'), ['lossless'])

    def test_mp3_first_for_a_small_playlist(self):
        self.has('mp3', 'other mp3')
        self.world.answers['artist song'] += self.lossless('wav')
        self.world.bad = {u: ('FAKE', 128) for u in ('mp3', 'other mp3')}
        self.run_all('Artist - Song', mp3_first=True)
        self.assertEqual(self.world.what('download'), ['mp3', 'other mp3', 'wav'])

    def lossless(self, *users):
        return [file('Artist - Song.wav', u, size=200 + i, speed=100 - i) for i, u in enumerate(users)]

    def test_fake_lossless_files_leave_two_tries_for_mp3(self):
        self.has('mp3', 'other mp3', 'third mp3')
        self.world.answers['artist song'] += self.lossless(*'abcde')
        self.world.bad = {u: ('FAKE', 128) for u in [*'abcde', 'mp3', 'other mp3']}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'only fakes')
        self.assertEqual(self.world.what('download'), ['a', 'b', 'c', 'mp3', 'other mp3'])

    def test_an_mp3_gets_its_turn_when_nobody_sends_a_lossless_file(self):
        self.has('mp3')
        self.world.answers['artist song'] += self.lossless(*'abcdefghijkl')
        self.world.nobody_sends = set('abcdefghijkl')
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), [*'abcde', 'mp3'])

    def test_without_an_mp3_all_tries_are_for_lossless(self):
        self.has('mp3')
        self.world.answers['artist song'] += self.lossless(*'abcdef')
        self.world.bad = {u: ('FAKE', 128) for u in [*'abcdef', 'mp3']}
        self.run_all('Artist - Song')
        self.assertEqual(self.world.what('download'), ['a', 'b', 'c', 'mp3', 'd'])

    def test_fake_leads_to_the_next_one_without_a_new_search(self):
        self.has('fake', 'unsure', 'low', 'good')
        self.world.bad = dict(fake=('FAKE', 128), unsure=('CHECK', 320), low=('OK', 256))
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['fake', 'unsure', 'low', 'good'])
        self.assertEqual(len(self.world.what('search')), 1)
        self.assertEqual([len(there) for there in self.world.what('check')], [1, 1, 1, 1], 'fakes are deleted right away')
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_same_size_as_a_fake_goes_last_but_is_not_skipped(self):
        self.has('fake', 'same size', 'other')
        answers = self.world.answers['artist song']
        answers[1] = answers[1]._replace(size=answers[0].size)
        self.world.bad = dict(fake=('FAKE', 128), other=('FAKE', 128))
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['fake', 'other', 'same size'])

    def test_gives_up_after_five(self):
        self.has(*'abcdefg')
        self.world.bad = {u: ('FAKE', 128) for u in 'abcdefg'}
        t = self.run_all('Artist - Song')['tracks'][0]
        self.assertEqual((t['state'], t['text']), ('only fakes', '5 not good enough'))
        self.assertEqual(self.world.what('download'), list('abcde'))
        self.assertEqual(self.files(), [])

    def test_a_cut_off_file_is_thrown_away(self):
        self.has('cut', 'whole')
        self.world.bad = dict(cut=('OK', 320, 201.6))
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual((self.world.what('download'), self.files()), (['cut', 'whole'], ['Artist - Song.mp3']))

    def test_only_cut_off_files(self):
        self.has('a', 'b')
        self.world.bad = {u: ('OK', 320, 201.6) for u in 'ab'}
        t = self.run_all('Artist - Song')['tracks'][0]
        self.assertEqual((t['state'], t['text'], self.files()), ('only fakes', '2 not good enough', []))

    def test_player_can_refuse(self):
        self.has('a')
        t = self.run_all('Artist - Song', refuse=lambda r: 'too modern')['tracks'][0]
        self.assertEqual((t['state'], t['text']), ('not found', "1 won't play on your player"))

    def test_only_a_lossless_one_is_better_than_a_320(self):
        self.has('mp3')
        self.assertEqual(self.run_all('Artist - Song', lossless=True)['tracks'][0]['state'], 'not found')
        self.world.answers['other song'] = [f._replace(path=f.path.replace('Artist', 'Other')) for f in self.world.answers['artist song'] + self.lossless('fake', 'real')]
        self.world.bad = dict(fake=('FAKE', 320))
        self.assertEqual(self.run_all('Other - Song', lossless=True)['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['fake', 'real'])

    def test_never_replaces_a_file(self):
        self.has('a')
        os.makedirs(self.folder)
        for name in ('Artist - Song.mp3', 'Artist - Song (2).mp3'):
            with open(os.path.join(self.folder, name), 'w') as f:
                f.write('mine')
        self.assertTrue(self.run_all('Artist - Song')['tracks'][0]['new'].endswith('Artist - Song (3).mp3'))
        with open(os.path.join(self.folder, 'Artist - Song.mp3')) as f:
            self.assertEqual(f.read(), 'mine')

    def test_second_search_only_when_nothing_fits(self):
        self.has('a')
        s = self.run_all('Artist - Song (Original Mix)', 'Artist - Other')
        self.assertEqual([t['state'] for t in s['tracks']], ['found', 'not found'])
        self.assertEqual(self.world.what('search'), ['artist song original mix', 'artist song', 'artist other'])

    def test_apostrophe(self):
        self.world.answers['artist don t'] = [file("Artist - Don't.mp3")]
        self.assertEqual(self.run_all("Artist - Don't")['tracks'][0]['state'], 'found')

    def test_full_disk(self):
        self.has('a')
        with mock.patch.object(soulseek.shutil, 'disk_usage', return_value=mock.Mock(free=1000)):
            s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['text']), ('problem', 'The disk is almost full.'))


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
        self.world.late, self.world.lose = dict(a=99, b=99, c=13), [12 + 25]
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
        self.assertFalse(os.path.exists(os.path.join(self.folder, soulseek.UNFINISHED)))
        self.assertEqual((self.files(), self.finder._busy, self.finder._needed), ([], set(), {}))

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


class TakingBack(unittest.TestCase):
    def test_waits_for_a_file_that_is_just_being_made(self):
        """Otherwise it would appear after we deleted it."""
        with tempfile.TemporaryDirectory() as folder:
            path, there = os.path.join(folder, 'x'), []
            t = mock.Mock(local_path=path)
            t.state.VALUE.name = 'DOWNLOADING'
            net = soulseek.Network()
            net._client = mock.Mock()
            net._client.transfers.remove = mock.AsyncMock(side_effect=lambda t: there.append(os.path.exists(path)))

            async def both():
                asyncio.get_running_loop().call_later(.1, lambda: open(path, 'w').close())
                await net.drop(t)
            asyncio.run(both())
        self.assertEqual(there, [True])


class Pace(Finding):
    LINES = [f'Artist - Track {c}' for c in 'abcdef']

    def gaps(self, what):
        times = self.world.when(what)
        return [round(b - a, 3) for a, b in zip(times, times[1:])]

    def test_twenty_seconds_between_searches(self):
        self.run_all(*self.LINES)
        self.assertEqual(len(self.gaps('search')), 5)
        self.assertGreaterEqual(min(self.gaps('search')), 20)
        self.assertEqual(len(self.world.what('login')), 1)

    def test_also_after_stopping_and_after_opening_the_app_again(self):
        for gap in (60, 0):                         # without the one for logins the searches still have theirs
            with mock.patch.object(soulseek, 'LOGIN_GAP', gap):
                self.world.log.clear()
                self.run_all(f'Artist - First {gap}')
                self.run_all(f'Artist - Second {gap}')
                self.run_all(f'Artist - Third {gap}', finder=self.opened())
                self.assertEqual(len(self.gaps('search')), 2)
                self.assertGreaterEqual(min(self.gaps('search')), 20)
                self.assertGreaterEqual(min(self.gaps('login')), gap)

    def test_time_is_saved_before_the_search_is_sent(self):
        async def crash(net, text):
            self.assertEqual(self.saved()['search'], self.world.time)
            self.assertIn(text, self.saved()['searches'])
            self.world.at('search', text)
            raise RuntimeError('crash')
        with mock.patch.object(PretendNetwork, 'search', crash):
            self.assertEqual(self.run_all(self.LINES[0])['text'], 'Something went wrong (RuntimeError)')
        with mock.patch.object(soulseek, 'LOGIN_GAP', 0):
            self.run_all(self.LINES[1], finder=self.opened())
        self.assertGreaterEqual(min(self.gaps('search')), 20)

    def test_clock_of_the_pc_was_set_back(self):
        self.run_all(self.LINES[0])
        self.world.time -= 9999
        before = self.world.time
        self.run_all(self.LINES[1])
        self.assertEqual(self.world.when('search')[1] - before, 60 + 20)     # careful, but not hours

    def test_never_the_same_search_within_a_day(self):
        for finder in (self.finder, self.finder, self.opened()):
            self.assertEqual(self.run_all('Artist - Song', 'ARTIST: Song!', finder=finder)['tracks'][0]['state'], 'not found')
        self.assertEqual(self.world.what('search'), ['artist song'])
        self.assertEqual(len(self.world.what('login')), 1, 'nothing to do, so no login')
        self.world.time += soulseek.DAY
        self.run_all('Artist - Song', finder=self.opened())
        self.assertEqual(len(self.world.what('search')), 2)

    def test_found_is_not_searched_again_while_the_file_is_there(self):
        self.has('a')
        new = self.run_all('Artist - Song')['tracks'][0]['new']
        self.world.time += 9 * soulseek.DAY
        self.assertEqual(self.run_all('Artist - Song', finder=self.opened())['tracks'][0]['new'], new)
        self.assertEqual(len(self.world.what('search')), 1)
        os.remove(new)
        self.assertEqual(self.run_all('Artist - Song', finder=self.opened())['tracks'][0]['state'], 'found')
        self.assertEqual(len(self.world.what('search')), 2)

    def test_found_before_for_another_player_is_no_use(self):
        self.has('a')
        new = self.run_all('Artist - Song')['tracks'][0]['new']
        t = self.run_all('Artist - Song', refuse=lambda r: r['path'] == new)['tracks'][0]
        self.assertEqual((t['state'], os.path.basename(t['new']), os.path.isfile(new)), ('found', 'Artist - Song (2).mp3', True))

    def test_answers_are_gone_after_opening_the_app_again(self):
        self.has('a')
        self.world.freeze = 'download'
        self.begin('Artist - Song')
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.world.freeze = ''
        self.world.frozen.clear()
        t = self.run_all('Artist - Song', finder=self.opened())['tracks'][0]
        self.assertEqual(t['state'], 'waiting')
        self.assertIn('Already searched for today', t['text'])
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found', 'the first window still has them')
        self.assertEqual(len(self.world.what('search')), 1)


class LosingTheConnection(Finding):
    def test_waits_35_minutes_and_goes_on(self):
        self.has('a')
        self.world.lose = [20]                      # between two searches
        s = self.run_all('Artist - Other', 'Artist - Song')
        self.assertEqual([t['state'] for t in s['tracks']], ['not found', 'found'])
        self.assertGreaterEqual(self.world.when('login')[1] - self.world.when('close')[0], 35 * 60)

    def test_download_is_done_again_from_the_same_answers(self):
        self.has('a')
        self.world.lose = [13]                      # the search takes 12
        s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['tracks'][0]['state']), ('done', 'found'))
        self.assertEqual(self.world.what('search'), ['artist song'])
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_waits_longer_and_then_gives_up(self):
        self.world.lose = [1, 1, 1, 1]
        s = self.run_all('Artist - Song', 'Artist - Other', 'Artist - Third', 'Artist - Fourth')
        self.assertEqual((s['state'], s['text']), ('problem', 'Soulseek keeps closing the connection. Try again in a few hours.'))
        logins, closed = self.world.when('login'), self.world.when('close')
        self.assertEqual(len(logins), 3)
        self.assertGreaterEqual(logins[1] - closed[0], 35 * 60)
        self.assertGreaterEqual(logins[2] - closed[1], 70 * 60)

    def test_opening_the_app_again_does_not_end_the_pause(self):
        self.world.lose = [1]
        self.world.freeze = 'close'
        self.begin('Artist - Song', 'Artist - Third')
        self.assertTrue(self.world.frozen.wait(10))
        for _ in range(1000):
            if self.finder.status()['state'] == 'pausing':
                break
            time.sleep(.005)
        s = self.finder.status()
        self.assertEqual(s['until'], self.world.time + 35 * 60)
        self.assertIn('It goes on at', s['text'])
        self.finder.stop()
        self.world.freeze = ''
        self.world.frozen.clear()
        self.run_all('Artist - Other', finder=self.opened())
        self.assertGreaterEqual(self.world.when('login')[1] - self.world.when('login')[0], 35 * 60)

    def test_logged_in_somewhere_else(self):
        self.world.kick = [5]
        s = self.run_all('Artist - Song')
        self.assertEqual(s['state'], 'problem')
        self.assertIn('somewhere else', s['text'])
        self.assertEqual(len(self.world.what('login')), 1)

    def test_wrong_password_or_no_login(self):
        self.world.refused = soulseek.BadLogin('wrong')
        self.assertEqual(self.run_all('Artist - Song')['state'], 'login')
        self.assertEqual(len(self.world.what('login')), 1)
        none = soulseek.Finder(self.state, lambda: None, lambda: PretendNetwork(self.world), self.world)
        s = self.run_all('Artist - Song', finder=none)
        self.assertEqual((s['state'], s['text']), ('login', 'Log in to Soulseek first.'))
        self.assertEqual(len(self.world.what('login')), 1)


class SideBySide(Finding):
    """The downloads run next to the searches."""
    SONGS = [f'Artist - Song {c}' for c in 'abcdefgh']

    def setUp(self):
        super().setUp()
        for i, song in enumerate(self.SONGS):       # everybody has one of them
            self.has(f'user {i}', line=soulseek._spaced(song).lower(), name=f'{song}.mp3')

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
                mock.patch.multiple(soulseek, SEARCH_GAP=13, GIVE_UP=150):
            s = self.run_all(*self.SONGS)
        self.assertEqual(self.most_at_once(), 5)
        self.assertEqual(max(seen), (5, 3))
        self.assertEqual([t['text'] for t in s['tracks']], ['1 did not arrive'] * 8)

    def test_only_one_from_the_same_person(self):
        for song in self.SONGS[:3]:
            self.has('anna', line=soulseek._spaced(song).lower(), name=f'{song}.mp3')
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
        self.assertEqual(self.finder._losses, 1)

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
        self.assertEqual(len(os.listdir(os.path.join(self.folder, soulseek.UNFINISHED))), 4, 'the last one just began')
        self.finder.stop()
        s = self.finder.status()
        self.assertEqual((s['state'], s['downloading'], {t['state'] for t in s['tracks']}), ('stopped', 0, {'waiting'}))
        self.assertEqual(self.files(), [])
        self.assertFalse(os.path.exists(os.path.join(self.folder, soulseek.UNFINISHED)))

    def test_same_name_at_the_same_moment(self):
        self.world.slow = {'user 0': 23, 'user 1': 3}
        for i in range(2):
            self.has(f'user {i}', line=f'artist song {"ab"[i]}', name='Artist - Song a b.mp3')
        s = self.run_all(*self.SONGS[:2])
        self.assertEqual(self.files(), ['Artist - Song a b (2).mp3', 'Artist - Song a b.mp3'])
        self.assertEqual(len({t['new'] for t in s['tracks']}), 2)
        self.assertEqual([t['state'] for t in self.saved()['tracks'].values()], ['found', 'found'])

    def test_no_more_than_two_checks_at_once(self):
        self.world.slow = {f'user {i}': 200 - 20 * i for i in range(5)}      # all of them arrive together
        self.world.check_takes = .05
        self.run_all(*self.SONGS[:5])
        self.assertEqual(self.world.most_checks, 2)

    def test_disk_has_to_fit_what_is_still_coming(self):
        for i, song in enumerate(self.SONGS):
            self.has(f'user {i}', line=soulseek._spaced(song).lower(), name=f'{song}.mp3', size=10 ** 9)
        self.world.slow = {f'user {i}': 500 for i in range(8)}
        with mock.patch.object(soulseek.shutil, 'disk_usage', return_value=mock.Mock(free=2.6e9)):
            s = self.run_all(*self.SONGS)
        self.assertEqual((s['text'], len(self.world.what('download'))), ('The disk is almost full.', 2))

    def two_large_ones(self, slow):
        for i, song in enumerate(self.SONGS[:2]):
            self.has(f'user {i}', line=soulseek._spaced(song).lower(), name=f'{song}.mp3', size=10 ** 9)
        self.world.late, self.world.slow = {'user 0': 40}, slow
        with mock.patch.object(soulseek.shutil, 'disk_usage', return_value=mock.Mock(free=1.6e9)):
            return self.run_all(*self.SONGS[:2])['text']

    def test_waiting_in_line_needs_no_room_on_the_disk(self):
        self.assertEqual(self.two_large_ones({}), '')

    def test_disk_is_checked_again_when_it_starts(self):
        self.assertEqual(self.two_large_ones({'user 1': 99}), 'The disk is almost full.')


class StayingAwake(Finding):
    def test_the_pc_does_not_sleep_while_it_looks(self):
        with mock.patch.object(soulseek._kernel, 'SetThreadExecutionState',
                               side_effect=lambda flags: awake.append((flags, threading.current_thread()))):
            awake = []
            self.run_all('Artist - Song')
        self.assertEqual([flags for flags, _ in awake], [0x80000001])
        self.assertIsNot(awake[0][1], threading.current_thread())   # it ends with that thread


class Stopping(Finding):
    def stop_at(self, phase):
        self.world.freeze = phase
        self.begin('Artist - Song', 'Artist - Other')
        self.assertTrue(self.world.frozen.wait(10))
        self.finder.stop()
        self.assertTrue(self.finder._ended.is_set())
        s = self.finder.status()
        self.assertEqual((s['state'], [t['state'] for t in s['tracks']]), ('stopped', ['waiting', 'waiting']))
        self.assertEqual(self.files(), [])
        self.assertFalse(os.path.exists(os.path.join(self.folder, soulseek.UNFINISHED)))
        self.assertEqual(self.world.what('close'), [''])

    def test_while_logging_in(self):
        self.stop_at('login')

    def test_while_searching(self):
        self.stop_at('search')

    def test_while_downloading_and_going_on_later(self):
        self.has('a')
        self.stop_at('download')
        self.world.freeze = ''
        self.world.frozen.clear()
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('search'), ['artist song'])

    def test_while_checking(self):
        self.has('a')
        self.world.bad = dict(a=('FAKE', 128))
        self.stop_at('check')

    def test_starting_twice_changes_nothing(self):
        self.world.freeze = 'search'
        self.begin('Artist - Song')
        self.assertTrue(self.world.frozen.wait(10))
        self.begin('Artist - Other')
        self.assertEqual(self.finder.status()['tracks'][0]['search'], 'Artist - Song')
        self.assertIn('another window', self.run_all('Artist - Other', finder=self.opened())['text'])
        self.finder.stop()


class OnlyItsOwnFiles(Finding):
    def test_deletes_nothing_else(self):
        self.has('fake', 'fake 2')
        self.world.bad = {'fake': ('FAKE', 128), 'fake 2': ('FAKE', 128)}
        unfinished = os.path.join(self.folder, soulseek.UNFINISHED)
        os.makedirs(unfinished)
        left = os.path.join(unfinished, f'djhelper-{"0" * 32}.mp3')     # from a crash
        for path in (left, os.path.join(unfinished, 'mine.mp3'), os.path.join(self.folder, 'Artist - Song.mp3')):
            open(path, 'w').close()
        self.run_all('Artist - Song')
        self.assertEqual(self.files(), ['Artist - Song.mp3', os.path.join(soulseek.UNFINISHED, 'mine.mp3')])

    def test_refuses_a_path_outside_its_folder(self):
        self.run_all()
        for name in ('mine.mp3', f'djhelper-{"0" * 32}.mp3'):
            path = os.path.join(os.path.dirname(self.folder), name)
            open(path, 'w').close()
            self.finder._delete(path)
            self.assertTrue(os.path.exists(path))


class StateFile(Finding):
    def test_no_password_and_nobody_elses_name(self):
        self.has('stranger')
        self.run_all('Artist - Song')
        with open(self.state, encoding='utf-8') as f:
            text = f.read()
        for word in ('secret', 'stranger', '"me"'):
            self.assertNotIn(word, text)

    def test_crash_while_saving_leaves_the_old_one(self):
        self.run_all('Artist - Song')
        before = self.saved()
        with mock.patch.object(soulseek.os, 'fsync', side_effect=OSError(28, 'No space left')):
            s = self.run_all('Artist - Other', finder=self.opened())
        self.assertEqual((s['state'], s['text']), ('problem', 'Could not save: No space left'))
        self.assertEqual(self.saved(), before)
        self.assertEqual(len(self.world.what('search')), 1, 'not saved, so not sent')

    def test_in_use_for_a_moment(self):
        self.run_all('Artist - Song')
        before = self.saved()['searches']
        with busy(self.state, 1):
            self.assertEqual(self.run_all('Artist - Other', finder=self.opened())['state'], 'done')
        self.assertEqual({**self.saved()['searches'], **before}, self.saved()['searches'], 'it still knows the first search')

    def test_nothing_is_sent_while_it_stays_in_use(self):
        self.run_all('Artist - Song')
        before, sent = self.saved(), len(self.world.what('login') + self.world.what('search'))
        with busy(self.state):
            s = self.run_all('Artist - Other', finder=self.opened())
        self.assertEqual((s['state'], s['text']), ('problem', 'Could not save: Permission denied'))
        self.assertEqual((self.saved(), len(self.world.what('login') + self.world.what('search'))), (before, sent))

    def test_unreadable_one_counts_as_just_searched(self):
        os.makedirs(os.path.dirname(self.state))
        with open(self.state, 'w') as f:
            f.write('{"sear')
        begun = self.world.time
        self.run_all('Artist - Song')
        self.assertGreaterEqual(self.world.when('login')[0] - begun, 60)
