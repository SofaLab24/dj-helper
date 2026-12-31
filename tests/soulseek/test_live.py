"""python -m unittest - a search by hand shows its versions while it still listens, and late answers count."""
import json
import os
import time

from soulseek import finder
from tests.soulseek.world import ByHand, file


class Live(ByHand):
    def answers(self, *who):
        """who: name, length and after how many seconds the answer comes. All have Artist - Song."""
        self.world.answers['artist song'] = [file('Artist - Song.mp3', user, seconds=seconds) for user, seconds, _ in who]
        self.world.arrives = {user: later for user, _, later in who}

    def seen(self, seconds, act=lambda: None, begin=None):
        """act() that many seconds after the search began, and what is on the screen then and in the end."""
        now = []
        self.after(seconds, begin or (lambda: self.look('Artist - Song', wait=False)), lambda: (act(), now.append(self.new())))
        self.end()
        self.assertEqual(self.world.listening, [], 'nothing comes for it anymore')
        return now[0], self.new()

    def new(self):
        return self.finder.status()['new'][-1]

    def since(self, what, i=0):
        return self.world.when(what)[i] - self.world.when('search')[0]


class Listening(Live):
    kind = 'slow'

    def test_a_late_answer_comes_after_the_others(self):
        self.answers(('a', 60, 1), ('b', 200, 30), ('c', 200, 30), ('d', 60, 40), ('e', 300, 46))
        before, after = self.seen(29)
        self.assertEqual([(v['seconds'], v['people']) for v in before['versions']], [(60, 1)])
        self.assertEqual([(v['seconds'], v['people']) for v in after['versions']], [(60, 2), (200, 2)])
        self.assertEqual(before['versions'][0]['path'], after['versions'][0]['path'])
        self.assertEqual((before['state'], after['state'], before['files'], after['files']), ('looking', 'done', 1, 4))

    def test_first_ones_after_three_seconds_and_then_each_second(self):
        self.answers(('a', 60, 0), ('b', 200, 3.5))
        for seconds, many in ((2.5, 0), (3.5, 1), (4.5, 2)):
            with self.subTest(seconds):
                self.world.time += 2 * finder.DAY
                self.finder = self.opened()
                self.assertEqual(len(self.seen(seconds)[0]['versions']), many)

    def test_a_download_starts_while_it_listens(self):
        self.answers(('a', 60, 0), ('b', 200, 30))
        before, after = self.seen(5, lambda: self.take('Artist - Song', wait=False))
        self.assertLessEqual(self.since('download'), 5.5)
        self.assertEqual([v['state'] for v in after['versions']], ['found', ''])

    def test_stopping_one_download_leaves_the_search_alone(self):
        self.answers(('a', 60, 0), ('b', 200, 30))
        self.world.slow = dict(a=30)

        def act():
            self.take('Artist - Song', wait=False)
            while not self.world.what('download'):  # that needs no time
                time.sleep(.001)
            self.finder.stop_new([self.new()['versions'][0]['path']])
        before, after = self.seen(5, act)
        self.assertEqual((before['state'], after['state']), ('looking', 'done'))
        self.assertEqual([(v['state'], v['seconds']) for v in after['versions']], [('', 60), ('', 200)])
        self.assertEqual((self.world.what('download'), self.files()), (['a'], []))

    def test_an_answer_that_came_with_other_files_and_pictures(self):
        self.world.answers['artist song'] = [file('Artist - Song.jpg', 'a'), file('Artist - Other.mp3', 'b')]
        s, = self.look('Artist - Song')
        self.assertEqual((s['state'], s['versions'], s['worse']), ('done', [], 0))

    def test_five_thousand_answers(self):
        self.world.answers['kolm'] = [file(f'Kolm - Track {i % 700} (Name {i % 5} Remix).mp3', f'u{i % 900}', seconds=200 + i % 90) for i in range(5000)]
        self.world.arrives = {f'u{i}': i % 40 for i in range(900)}
        took, real = [], self.finder._group

        def group(s):
            begun = time.thread_time()              # not what other tests do at the same moment
            real(s)
            took.append(time.thread_time() - begun)
        self.finder._group = group
        s, = self.look('Kolm')
        self.assertEqual((s['files'], len(s['versions'])), (5000, 100))
        self.assertGreater(len(took), 30)
        self.assertLess(max(took), 2)


class NextToOthers(Live):
    def test_ends_after_twenty_seconds_when_another_text_waits(self):
        self.answers(('a', 60, 0), ('b', 200, 18), ('c', 300, 21))
        self.has('d', line='artist other', name='Artist - Other.mp3')
        self.world.arrives['d'] = 44
        _, first = self.seen(10, lambda: self.look('Artist - Other', wait=False))
        self.assertEqual([v['seconds'] for v in first['versions']], [60, 200])
        self.assertEqual(len(self.finder.status()['new'][0]['versions']), 1, 'the second one listens to the end')
        self.assertEqual((self.gaps(), self.since('close')), ([20], 20 + 45 + 300))

    def test_typed_ones_are_sent_in_the_order_they_were_typed(self):
        turns, real = [], self.finder._line.turn

        async def turn(by_hand):
            turns.append(by_hand)
            if len(turns) == 2:                     # the second one is slower than the third
                await self.world.sleep(25)
            await real(by_hand)
        self.finder._line.turn = turn
        self.seen(5, lambda: (self.look('second one', wait=False), self.look('third one', wait=False)))
        self.assertEqual(self.world.what('search'), ['artist song', 'second one', 'third one'])

    def test_two_at_the_same_time(self):
        self.answers(('a', 60, 0), ('b', 200, 44))
        self.has('c', line='artist other', name='Artist - Other.mp3')
        _, first = self.seen(30.5, lambda: self.look('Artist - Other', wait=False))
        self.assertLess(self.gaps()[0], 32)
        self.assertEqual(len(first['versions']), 2, 'nothing had to wait')

    def test_an_upgrade_is_sent_while_it_listens(self):
        self.answers(('a', 60, 0), ('b', 200, 44))
        self.has('c', line='artist track', name='Artist - Track.mp3')
        _, new = self.seen(5, lambda: self.begin('Artist - Track', 'Artist - Third'))
        self.assertEqual((self.world.what('search'), self.gaps()), (['artist song', 'artist track', 'artist third'], [20, 20]))
        self.assertEqual((len(new['versions']), self.finder.status()['tracks'][0]['state']), (2, 'found'))

    def test_the_same_text_for_an_upgrade_is_sent_once(self):
        self.answers(('a', 60, 0), ('b', 200, 44))
        _, new = self.seen(5, lambda: self.begin('Artist - Song'))
        self.assertEqual((self.world.what('search'), len(new['versions']), self.finder.status()['tracks'][0]['state']), (['artist song'], 2, 'found'))

    def test_a_download_does_not_wait_for_a_text_that_an_upgrade_sent(self):
        self.has('c', line='artist other', name='Artist - Other.mp3')
        self.look('Artist - Other')
        self.answers(('a', 60, 0))
        self.world.log.clear()

        def act():
            self.look('Artist - Song', wait=False)
            self.take('Artist - Other', wait=False)
        self.seen(5, act, lambda: self.begin('Artist - Song'))
        self.assertLess(self.since('download'), 6)


class SameVersion(Live):
    """At first 100 and 105 seconds are two versions. With many of 103 all of them are one."""

    def setUp(self):
        super().setUp()
        self.answers(('a', 100, 0), ('b', 105, 0), ('c', 103, 10), ('d', 103, 10), ('e', 103, 10))

    def test_two_rows_become_one(self):
        before, after = self.seen(5)
        self.assertEqual([v['seconds'] for v in before['versions']], [100, 105])
        self.assertEqual([(v['path'], v['seconds'], v['people']) for v in after['versions']], [(before['versions'][0]['path'], 103, 5)])

    def test_the_one_that_downloads_survives(self):
        self.world.slow = dict(b=30)
        path = []

        def act():
            path.append(self.new()['versions'][1]['path'])
            self.finder.download(path, self.folder, small=True)
        _, after = self.seen(5, act)
        self.assertEqual([(v['path'], v['seconds'], v['people'], v['state']) for v in after['versions']], [(path[0], 105, 5, 'found')])

    def test_both_survive_when_both_download(self):
        self.world.slow = dict(a=30, b=30)
        _, after = self.seen(5, lambda: self.take('Artist - Song', wait=False))
        self.assertEqual([(v['seconds'], v['state']) for v in after['versions']], [(100, 'found'), (105, 'found')])
        self.assertEqual((after['files'], after['people']), (5, 5), 'each file counts once')

    def test_a_new_row_never_gets_the_path_of_another_one(self):
        self.world.bad = dict(a=('FAKE', 128))
        self.answers(('a', 100, 0))
        self.look('Artist - Song')
        self.take('Artist - Song')
        s, = self.finder._typed.values()
        self.finder._answers['artist song'] = [file('Artist - Song.mp3', 'other', seconds=100), file('Artist - Song (Live).mp3', 'other', seconds=100)]
        self.finder._group(s)
        rows = self.new()['versions']
        self.assertEqual(([v['state'] for v in rows], len({v['path'] for v in rows})), (['only fakes', '', ''], 3))


class Ending(Live):
    def test_stopped_in_the_middle(self):
        self.answers(('a', 60, 0), ('b', 200, 5.5), ('c', 300, 30))
        stopped, after = self.seen(5.5, self.finder.stop_new)
        self.assertEqual((stopped, stopped['state'], len(stopped['versions'])), (after, 'done', 2), 'what came until then')
        for app in (self.finder, self.opened()):
            again, = self.look('Artist - Song', app)
            self.assertEqual((again['state'], again['versions']), ('done', stopped['versions']))
        self.assertEqual(len(self.world.what('search')), 1)

    def test_stopped_before_anybody_answered(self):
        self.answers(('a', 60, 30))
        _, after = self.seen(5, self.finder.stop_new)
        self.assertEqual((after['state'], after['versions']), ('stopped', []))
        self.look('Artist - Song')
        self.assertEqual((len(self.world.what('search')), self.gaps()[0] >= 20), (2, True))

    def test_only_the_search(self):
        """Its download goes on, and so does another search."""
        self.answers(('a', 60, 0), ('b', 200, 10))
        self.has('c', line='artist other', name='Artist - Other.mp3')
        self.world.slow, self.world.arrives['c'] = dict(a=30), 5

        def act():
            self.take('Artist - Song', wait=False)
            self.look('Artist - Other', wait=False)
            while not self.world.what('download'):  # that needs no time
                time.sleep(.001)
            self.finder.stop_new(text='ARTIST - Song')
            self.assertEqual([(s['state'], [v['state'] for v in s['versions']]) for s in self.finder.status()['new']], [('waiting', []), ('done', ['downloading'])])
        self.seen(5, act)
        other, song = self.finder.status()['new']
        self.assertEqual([(s['state'], [v['state'] for v in s['versions']]) for s in (song, other)], [('done', ['found']), ('done', [''])])

    def test_everything_keeps_what_is_finished(self):
        self.answers(('a', 60, 0), ('b', 200, 0))
        path, _ = [v['path'] for v in self.look('Artist - Song')[0]['versions']]
        self.finder.download([path], self.folder, small=True)
        self.end()
        self.world.slow = dict(b=30)
        self.during('download', lambda: self.take('Artist - Song', wait=False), self.finder.stop_new, 2)
        self.assertEqual([v['state'] for v in self.end()[0]['versions']], ['found', ''])

    def test_stopped_while_an_upgrade_sends_the_same(self):
        """The answers are on their way, so searching again has them."""
        self.answers(('a', 60, 10))

        def act():
            self.look('Artist - Song', wait=False)
            while 'search: artist song' not in self.finder._for_new:        # that needs no time
                time.sleep(.001)
            self.finder.stop_new()
        self.assertEqual(self.seen(5, act, lambda: self.begin('Artist - Song'))[1]['state'], 'stopped')
        self.assertEqual([len(s['versions']) for s in self.look('Artist - Song')], [1])

    def test_a_download_after_it_was_stopped_goes_on_when_it_is_shown_again(self):
        self.answers(('a', 60, 0))
        self.world.slow = dict(a=30)
        self.seen(5, self.finder.stop_new)
        self.during('download', lambda: self.take('Artist - Song', wait=False), lambda: self.look('Artist - Song', wait=False))
        s, = self.end()
        self.assertEqual((s['state'], [v['state'] for v in s['versions']], len(self.world.what('download'))), ('done', ['found'], 1))

    def test_shown_again_after_it_was_stopped_it_still_says_what_was_a_fake(self):
        self.answers(('a', 60, 0))
        self.world.bad = dict(a=('FAKE', 128))
        self.seen(5, self.finder.stop_new)
        self.take('Artist - Song')
        self.assertEqual(self.look('Artist - Song')[0]['versions'][0]['state'], 'only fakes')

    def test_a_download_goes_on_when_it_is_searched_again_a_day_later(self):
        self.answers(('a', 60, 0))
        self.world.slow = dict(a=finder.DAY + 30)      # still busy after that day
        self.look('Artist - Song')

        def act():
            self.world.time += finder.DAY
            self.look('Artist - Song', wait=False)
            self.assertEqual([v['state'] for v in self.new()['versions']], ['downloading'])
        self.during('download', lambda: self.take('Artist - Song', wait=False), act)
        s, = self.end()
        self.assertEqual(([v['state'] for v in s['versions']], len(self.world.what('search'))), (['found'], 2))

    def test_lost_connection_in_the_middle(self):
        self.answers(('a', 60, 0), ('b', 200, 8), ('c', 300, 30))
        self.world.lose = [10]
        before, after = self.seen(9)
        self.assertEqual((after['state'], after['versions'], len(after['versions'])), ('done', before['versions'], 2))
        self.assertEqual(len(self.world.what('search')), 1)

    def test_a_day_later_it_begins_with_an_empty_list(self):
        self.answers(('a', 60, 0))
        self.seen(5, self.finder.stop_new)
        self.world.time += finder.DAY
        self.assertEqual([len(s['versions']) for s in self.seen(2)], [0, 1])


class NextTime(Live):
    def test_what_was_downloaded_is_known_by_its_file(self):
        """The answers that came later gave the version another length, so its row has another path now."""
        self.answers(('a', 60, 0), ('b', 62, 10), ('c', 62, 10), ('d', 200, 20))
        _, before = self.seen(5, lambda: self.take('Artist - Song', wait=False))
        after, = self.look('Artist - Song', self.opened())
        self.assertNotEqual(after['versions'][0]['path'], before['versions'][0]['path'])
        for s in before, after:
            self.assertEqual([(v['state'], v['text'], v['people']) for v in s['versions']], [('found', 'MP3 320', 3), ('', '', 1)])
        self.assertEqual(after['versions'][0]['new'], before['versions'][0]['new'])
        self.assertEqual(len(self.world.what('search')), 1)
        os.remove(after['versions'][0]['new'])
        self.assertEqual(self.look('Artist - Song', self.opened())[0]['versions'][0]['state'], '', 'it is gone')

    def test_what_an_older_app_downloaded_is_known_by_its_path(self):
        self.answers(('a', 60, 0))
        self.look('Artist - Song')
        before = self.take('Artist - Song')
        del before[0]['versions'][0]['into']        # only while the app is open
        saved = self.saved()
        for t in saved['tracks'].values():
            del t['file']
        with open(self.state, 'w', encoding='utf-8') as f:
            json.dump(saved, f)
        self.assertEqual(self.look('Artist - Song', self.opened()), self.later(before))

    def test_a_better_version_of_a_track_is_no_new_one(self):
        self.answers(('a', 60, 0))
        self.run_all('Artist - Song')
        self.assertEqual(self.look('Artist - Song')[0]['versions'][0]['state'], '')
