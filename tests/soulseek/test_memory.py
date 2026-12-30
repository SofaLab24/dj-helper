"""python -m unittest - what it still knows after the app was closed."""
import json
import os
import time
from unittest import mock

import files
from soulseek import memory
from tests.sounds import busy
from tests.soulseek.world import ByHand, Finding, file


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
        with mock.patch.object(os, 'fsync', side_effect=OSError(28, 'No space left')):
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
        self.world.time += memory.DAY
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
        kept = memory.Answers(self.kept, self.world.time)
        for i in range(25):
            kept.keep(f'text {i}', self.world.time, [file('x.mp3')])
        self.assertEqual(list(memory.Answers(self.kept, self.world.time)), [f'text {i}' for i in range(5, 25)])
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
