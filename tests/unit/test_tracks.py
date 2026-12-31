"""python -m unittest - what the list shows after a check, and after a track was replaced or put back."""
import copy
import os
import tempfile
import unittest
from unittest import mock

import files
import settings
from check import realquality as q
from tracks import LIBRARY, Tracks


class Remembered:
    """In place of check/checked.py."""

    def __init__(self, **known):
        self.known, self.added, self.saved, self.answers = known, [], 0, {}

    def tracks(self):
        return self.known

    def add(self, stamp, result):
        self.added.append((stamp, dict(result)))

    def save(self):
        self.saved += 1

    def said(self, path):
        return self.answers.get(path, '')


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        patch = mock.patch.object(settings, 'SETTINGS', os.path.join(tmp.name, 'app', 'settings.json'))
        patch.start()
        self.addCleanup(patch.stop)
        self.one, self.two, self.old, self.new, self.newer = (self.file(n) for n in ('one.mp3', 'two.mp3', 'old.mp3', 'new.wav', 'newer.wav'))
        self.remembered = Remembered()

    def file(self, name):
        path = os.path.join(self.folder, name)
        with open(path, 'w') as f:
            f.write('music')
        return path

    def result(self, path, verdict=q.OK, level=320):
        return {**q.result(path, verdict), 'claims': 'MP3 320', 'level': level}

    def check(self, found, playlists=(), folder=LIBRARY, before=None, heard=None):
        """heard: only the first results, when the check is stopped after that"""
        def scan(paths, stop):
            self.asked = list(paths)
            yield from (self.result(p, q.FAKE if p == self.old else q.OK) for p in self.asked[:heard])
        now = Tracks(folder, before)
        with mock.patch.object(q, 'scan', scan):
            now.check(lambda _: (found, list(playlists)), self.remembered)
        self.assertEqual((now.error, now.state), ('', 'done'))
        return now

    def library(self, a, b, c, **more):
        """Three playlists with these tracks. Their IDs aren't in the order of the window."""
        playlists = [dict(id=i, name=n, tracks=list(tracks)) for i, n, tracks in (('30', 'A', a), ('10', 'B', b), ('20', 'C', c))]
        paths = dict.fromkeys(p for one in playlists for p in one['tracks'])
        return self.check({p: dict(lists=[one['id'] for one in playlists if p in one['tracks']]) for p in paths}, playlists, **more)

    def replace(self, now, places, old=None, new=None, added=True, how='Replaced'):
        now.now_is(old or self.old, self.result(new or self.new), added, places, how)

    def undo(self, now, new=None, left=True, change=-1):
        new = new or self.new
        return now.put_back(now.rows[new], now.changes[new][change], left)

    def lists(self, now):
        """-> which playlists each track in the list is in"""
        found = {os.path.basename(r['path']): r['lists'] for r in now.results}
        self.assertEqual(len(found), len(now.results), 'one track has two rows')
        return found

    def playlists(self, now):
        return [[os.path.basename(t) for t in p['tracks']] for p in now.playlists]

    def picture(self, now):
        """Everything that an Undo has to bring back."""
        return copy.deepcopy(({r['path']: r for r in now.results}, now.playlists, now.added))


class Checking(Case):
    def test_what_is_in_the_list(self):
        now = self.library([self.one, self.old], [self.old], [])
        self.assertEqual((now.total, len(now.found), self.lists(now)), (2, 2, {'one.mp3': ['30'], 'old.mp3': ['30', '10']}))
        row = now.rows[self.old]
        self.assertEqual((row['name'], row['size'], row['state'], row['bars'], row['undo'], row['became'], row['was']), ('old.mp3', 5, 'fake', '2', [], '', None))
        self.assertEqual([r['path'] for _, r in self.remembered.added], [self.one, self.old])
        self.assertEqual((self.remembered.added[0][0], self.remembered.saved), (files.stamp(self.one), 1))

    def test_stopped_before_the_first_result(self):
        now = self.library([self.one, self.old], [self.two], [], heard=0)
        self.assertEqual((now.results, now.paths), ([], {self.one, self.old, self.two}), 'all of them can be played')

    def test_a_track_that_is_gone(self):
        os.remove(self.one)
        now = self.library([self.one, self.two], [], [])
        self.assertEqual((now.rows[self.one]['state'], now.rows[self.one]['reason']), ('broken', f'This file is gone. It was at {self.one}'))
        self.assertEqual((self.asked, [r['path'] for _, r in self.remembered.added]), ([self.two], [self.two]), 'it is neither read nor remembered')

    def test_one_that_can_not_be_read_is_not_remembered(self):
        with mock.patch.object(self, 'result', lambda path, verdict: q.result(path, q.ERROR)):
            now = self.library([self.one], [], [])
        self.assertEqual((now.rows[self.one]['state'], self.remembered.added), ('broken', []))

    def test_only_reads_what_is_new_or_changed(self):
        self.remembered.known = {self.one: [files.stamp(self.one), self.result(self.one, level=192)], self.two: [[1, 1], self.result(self.two, level=192)]}
        now = self.library([self.one, self.two, self.old], [], [])
        self.assertEqual(self.asked, [self.two, self.old])
        self.assertEqual([now.rows[p]['level'] for p in (self.one, self.two)], [192, 320])
        self.assertEqual([r['path'] for _, r in self.remembered.added], [self.two, self.old])
        self.assertNotIn('lists', self.remembered.known[self.one][1], 'what is remembered stays as it was')

    def test_what_the_owner_said(self):
        os.remove(self.two)
        self.remembered.answers = {self.old: 'good', self.one: 'fake', self.two: 'good'}
        self.remembered.known = {self.one: [files.stamp(self.one), self.result(self.one)]}
        now = self.library([self.one, self.old, self.two], [], [])
        self.assertEqual([(now.rows[p]['said'], now.rows[p]['state'], now.rows[p]['bars']) for p in (self.old, self.one, self.two)],
                         [('good', 'good', '2'), ('fake', 'fake', '2'), ('', 'broken', '')])
        self.assertEqual([r['said'] for _, r in self.remembered.added] + [self.remembered.known[self.one][1]['said']], ['', ''], 'the results are remembered without it')

    def test_an_answer(self):
        now = self.library([self.one, self.old, self.old.upper()], [], [])
        self.assertEqual(now.say(self.old, 'good'), [dict(path=p, said='good', state='good', bars='2') for p in (self.old, self.old.upper())], 'rekordbox can have it twice')
        self.assertEqual([(r['said'], r['state']) for r in (now.rows[self.old], now.rows[self.one])], [('good', 'good'), ('', 'good')])
        self.assertEqual(now.say(self.old, '')[0], dict(path=self.old, said='', state='fake', bars='2'))
        self.assertEqual(now.say(self.new, 'good'), [], 'not in the list')

    def test_a_track_that_can_not_be_marked(self):
        now = self.library([self.one, self.two, self.old], [], [])
        for path, more in ((self.one, dict(stops=9)), (self.two, dict(verdict=q.MISSING)), (self.old, dict(verdict=q.ERROR))):
            now.rows[path].update(more)
            self.assertEqual((now.say(path, 'good'), now.rows[path]['said']), ([], ''), more)

    def test_a_folder_has_no_undo(self):
        now = self.check({self.one: dict(folder='Sets')}, folder=self.folder)
        self.assertEqual((now.rows[self.one]['folder'], 'undo' in now.rows[self.one]), ('Sets', False))

    def test_when_it_can_not_be_read_at_all(self):
        now = Tracks(self.folder)
        self.assertEqual((now.state, now.total), ('scanning', 0), 'nobody knows yet how many there are')
        now.check(mock.Mock(side_effect=OSError('no such folder')), self.remembered)
        self.assertEqual((now.state, now.error, self.remembered.saved), ('done', 'no such folder', 1))
        self.assertEqual(Tracks().state, 'idle')


class Changing(Case):
    """places: playlist, number, the ID of the old track, and whether the new one took its place there. From the highest number."""
    ALL = [('10', 3, '7', True), ('30', 2, '7', True), ('20', 1, '7', True)]

    def three(self, **more):
        return self.library([self.one, self.old, self.two], [self.two, self.one, self.old], [self.old, self.one], **more)

    def there_already(self):
        now = self.library([self.one, self.old, self.new], [self.old], [self.two])
        before = self.picture(now)
        self.replace(now, [('30', 2, '7', False), ('10', 1, '7', True)], added=False)
        return now, before


class Replacing(Changing):
    def test_in_all_playlists(self):
        now = self.three()
        self.replace(now, self.ALL)
        self.assertEqual(self.lists(now), {'one.mp3': ['30', '10', '20'], 'two.mp3': ['30', '10'], 'new.wav': ['30', '10', '20']})
        self.assertEqual(self.playlists(now), [['one.mp3', 'new.wav', 'two.mp3'], ['two.mp3', 'one.mp3', 'new.wav'], ['new.wav', 'one.mp3']])
        self.assertEqual((now.added, self.new in now.paths, now.rows[self.new] in now.results), ({self.new}, True, True))
        row = now.rows[self.new]
        self.assertEqual((row['name'], row['became'], row['was'], row['undo']), ('new.wav', 'Replaced', dict(name='old.mp3', state='fake', path=self.old), [['10', '20', '30']]))
        (change,) = now.news
        self.assertEqual((change['old'], [(r['path'], r.get('away', False)) for r in change['rows']]), (self.old, [(self.old, True), (self.new, False)]))

    def test_in_one_playlist(self):
        now = self.three()
        self.replace(now, [('30', 2, '7', True)])
        self.assertEqual({n: of for n, of in self.lists(now).items() if n in ('old.mp3', 'new.wav')}, {'old.mp3': ['10', '20'], 'new.wav': ['30']})
        self.assertEqual(self.playlists(now), [['one.mp3', 'new.wav', 'two.mp3'], ['two.mp3', 'one.mp3', 'old.mp3'], ['old.mp3', 'one.mp3']])
        self.assertEqual([(r['path'], r.get('away', False)) for r in now.news[0]['rows']], [(self.old, False), (self.new, False)])

    def test_the_new_one_was_in_the_playlist_already(self):
        now, _ = self.there_already()
        self.assertEqual(self.playlists(now), [['one.mp3', 'new.wav'], ['new.wav'], ['two.mp3']])
        self.assertEqual(self.lists(now), {'one.mp3': ['30'], 'new.wav': ['30', '10'], 'two.mp3': ['20']})
        self.assertEqual(now.added, set(), 'it was in the collection before')

    def test_the_library_has_the_file_in_two_ways(self):
        """As old.mp3 and as OLD.mp3, which is the same file."""
        loud = os.path.join(self.folder, 'OLD.mp3')
        now = self.library([self.old], [loud], [])
        self.replace(now, [('30', 1, '7', True), ('10', 1, '8', True)])
        self.assertEqual((self.lists(now), self.playlists(now)), ({'new.wav': ['30', '10']}, [['new.wav'], ['new.wav'], []]))
        self.undo(now)
        self.assertEqual(self.lists(now), {'old.mp3': ['30'], 'OLD.mp3': ['10']})

    def test_in_a_folder_that_was_opened_in_the_meantime(self):
        now = self.check({self.old: dict(folder='Sets'), self.one: dict(folder='')}, folder=self.folder)
        self.replace(now, self.ALL)
        self.assertEqual([(r['path'], r['folder'], 'lists' in r) for r in now.results], [(self.one, '', False), (self.new, 'Sets', False)])
        self.undo(now, left=False)
        self.assertEqual({r['path']: r['folder'] for r in now.results}, {self.one: '', self.old: 'Sets'})

    def test_the_check_was_stopped_before_it_came_to_the_old_one(self):
        now = self.three(heard=1)
        results, playlists, _ = self.picture(now)
        self.replace(now, self.ALL)
        self.assertEqual(self.picture(now), (results, playlists, {self.new}))
        self.assertEqual((self.new in now.paths, self.new in now.rows, now.news), (True, False, []))
        self.assertEqual([(c['old'], c['lost']) for c in now.changes[self.new]], [(self.old, [[self.old, ['10', '20', '30']]])], 'the next check has its Undo')


class PuttingBack(Changing):
    def is_as_before(self, now, before):
        results, playlists, added = self.picture(now)
        self.assertIs(results[self.old].pop('back'), True, 'the button for all of them leaves it alone')
        self.assertEqual((results, playlists, added), before)
        self.assertEqual([c for changes in now.changes.values() for c in changes], [])
        self.assertLessEqual({self.one, self.two, self.old}, now.paths)
        self.assertEqual((now.rows[self.new]['undo'], now.rows[self.new]['became'], now.rows[self.new]['was']), ([], '', None))

    def test_in_all_playlists(self):
        now = self.three()
        before = self.picture(now)
        self.replace(now, self.ALL)
        rows = self.undo(now)
        self.assertEqual([(r['path'], r.get('away', False)) for r in rows], [(self.new, True), (self.old, False)])
        self.is_as_before(now, before)

    def test_in_one_playlist(self):
        now = self.three()
        before = self.picture(now)
        self.replace(now, [('30', 2, '7', True)])
        self.undo(now)
        self.is_as_before(now, before)

    def test_the_new_one_was_in_the_playlist_already(self):
        now, before = self.there_already()
        rows = self.undo(now, left=False)
        self.assertEqual([(r['path'], r.get('away', False)) for r in rows], [(self.new, False), (self.old, False)])
        self.assertEqual(self.playlists(now)[0], ['one.mp3', 'old.mp3', 'new.wav'])
        self.is_as_before(now, before)

    def test_twice_in_a_playlist_that_has_the_new_one(self):
        now = self.library([self.old, self.one, self.old, self.new], [], [])
        self.replace(now, [('30', 3, '7', False), ('30', 1, '7', False)], added=False)
        self.assertEqual(self.playlists(now)[0], ['one.mp3', 'new.wav'])
        self.undo(now, left=False)
        self.assertEqual(self.playlists(now)[0], ['old.mp3', 'one.mp3', 'old.mp3', 'new.wav'])

    def test_a_new_one_that_rekordbox_knows_by_now_stays(self):
        now = self.three()
        self.replace(now, self.ALL)
        self.undo(now, left=False)
        self.assertEqual((self.lists(now)['new.wav'], now.added), ([], {self.new}))

    def test_after_another_check(self):
        before = self.three()
        self.replace(before, self.ALL)
        now = self.library([self.one, self.new, self.two], [self.two, self.one, self.new], [self.new, self.one], before=before)
        self.assertEqual((now.rows[self.new]['became'], now.rows[self.new]['undo']), ('Replaced', [['10', '20', '30']]))
        self.undo(now)
        self.assertEqual((self.lists(now)['old.mp3'], 'new.wav' in self.lists(now)), (['30', '10', '20'], False))
        self.assertEqual(self.playlists(now), [['one.mp3', 'old.mp3', 'two.mp3'], ['two.mp3', 'one.mp3', 'old.mp3'], ['old.mp3', 'one.mp3']])
        self.assertIn(self.old, now.paths)

    def test_the_library_stays_the_same_one_after_another_check(self):
        before = Tracks()
        self.assertIsNone(before.library)
        before.library = 'master.db'
        self.assertEqual(Tracks(LIBRARY, before).library, 'master.db')

    def test_an_upgrade_after_an_undo(self):
        now = self.three()
        self.replace(now, self.ALL)
        self.undo(now)
        self.replace(now, [('30', 2, '7', True)])
        self.assertIs(now.rows[self.old]['back'], False)

    def test_two_changes_with_one_new_file(self):
        now = self.three()
        self.replace(now, [('30', 2, '7', True)])
        self.replace(now, [('10', 3, '7', True), ('20', 1, '7', True)], how='Converted')
        self.assertEqual((now.rows[self.new]['undo'], now.rows[self.new]['became']), ([['30'], ['10', '20']], 'Converted'))
        self.undo(now, left=False)
        self.assertEqual((now.rows[self.new]['undo'], now.rows[self.new]['became']), ([['30']], 'Replaced'))
        self.assertEqual((self.lists(now)['new.wav'], self.lists(now)['old.mp3']), (['30'], ['10', '20']))


class Leaving(Case):
    def test_only_what_we_added_and_no_other_undo_needs(self):
        now = self.library([self.old], [self.one], [])
        self.replace(now, [('30', 1, '7', True)])
        self.assertTrue(now.can_leave(self.new))
        self.assertFalse(now.can_leave(self.one), 'the owner had it before')
        self.replace(now, [('30', 1, '9', True)], old=self.new, new=self.newer)
        self.assertFalse(now.can_leave(self.new), 'the Undo of the newer one brings it back')
        self.assertTrue(now.can_leave(self.newer))
        self.undo(now, self.newer)
        self.assertTrue(now.can_leave(self.new))


if __name__ == '__main__':
    unittest.main()
