"""python -m unittest - a new track in the list, and its Undo: the list is always what another check would show."""
import copy
import os
import unittest

from check import realquality as q
from tracks import LIBRARY, Tracks

NEW, BETTER, OLD = (os.path.normpath(f'C:/Music/{n}.mp3') for n in ('new', 'better', 'old'))


class Known:
    """In place of the results of earlier checks: all of them are good, and nothing is read."""

    def tracks(self):
        return {}

    def said(self, path):
        return ''

    def add(self, *_):
        pass

    save = tracks


class Case(unittest.TestCase):
    """OLD is in A and C, and twice in B."""

    def setUp(self):
        self.lists = dict(A=[OLD], B=[OLD, OLD], C=[OLD], D=[])
        self.now = self.check()

    def check(self, before=None, folder=LIBRARY, alone=()):
        """alone: what is in the collection and in no playlist"""
        now = Tracks(folder, before)
        inside = {t: [p for p, tracks in self.lists.items() if t in tracks] for t in [*sum(self.lists.values(), []), *alone]}
        now.check(lambda _: ({t: dict(lists=p) for t, p in inside.items()}, [dict(id=p, tracks=list(tracks)) for p, tracks in self.lists.items()]), Known())
        return now

    def result(self, path):
        return {**q.result(path, q.OK), 'level': 320, 'said': ''}

    def comes(self, playlist=None, path=NEW, added=True):
        """Like Api does it, after the same change in the library."""
        place = None
        if playlist:
            self.lists[playlist].append(path)
            place = playlist, len(self.lists[playlist])
        self.now.comes(self.result(path), place, added)
        return self.now.rows[path]

    def goes(self, path=NEW, left=True, change=-1):
        return self.now.goes(self.now.rows[path], self.now.changes[path][change], left)

    def right(self, alone=()):
        fresh = self.check(alone=alone)
        self.assertEqual({r['path']: r['lists'] for r in self.now.results}, {r['path']: r['lists'] for r in fresh.results})
        self.assertEqual({p['id']: p['tracks'] for p in self.now.playlists}, self.lists)


class Coming(Case):
    def test_into_a_playlist(self):
        r = self.comes('A')
        self.right()
        self.assertEqual((r['became'], r['was'], r['undo'], r['name'], r['bars']), ('Added', None, [['A']], 'new.mp3', '2'))
        self.assertEqual(self.now.news, [dict(old='', new=True, rows=[r])])
        self.assertIn(NEW, self.now.paths)

    def test_only_into_the_collection(self):
        r = self.comes()
        self.right(alone=[NEW])
        self.assertEqual((r['lists'], r['became'], r['undo']), ([], 'Added', [[]]))

    def test_a_track_that_is_in_the_list(self):
        self.lists['A'].remove(OLD)
        self.now = self.check()
        before = self.now.rows[OLD]
        self.assertIs(self.comes('A', OLD, added=False), before)
        self.right()
        self.assertEqual((before['undo'], self.now.can_leave(OLD), self.now.news[0]['new']), ([['A']], False, False))

    def test_while_a_folder_is_open(self):
        self.now = self.check(self.now, folder='C:/other')
        news = copy.copy(self.now.results)
        self.now.comes(self.result(NEW), ('A', 2), True)
        self.assertEqual((self.now.results, self.now.news), (news, []))
        self.lists['A'].append(NEW)
        self.now = self.check(self.now)
        self.assertEqual((self.now.rows[NEW]['became'], self.now.rows[NEW]['undo'], self.now.can_leave(NEW)), ('Added', [['A']], True))
        self.lists['A'].remove(NEW)
        self.goes()
        self.right()


class Going(Case):
    def test_out_of_the_list(self):
        self.comes('A')
        self.lists['A'].remove(NEW)
        row, = self.goes()
        self.right()
        self.assertEqual((row['path'], row['away'], row['undo'], self.now.changes[NEW], self.now.can_leave(NEW)), (NEW, True, [], [], False))

    def test_out_of_one_playlist(self):
        for playlist in 'DA':
            self.comes(playlist, added=playlist == 'D')
        self.lists['A'].remove(NEW)
        row, = self.goes(left=False)
        self.right()
        self.assertEqual((row.get('away'), row['became'], row['undo']), (None, 'Added', [['D']]))

    def test_rekordbox_knows_it_by_now(self):
        self.comes('A')
        self.lists['A'].remove(NEW)
        row, = self.goes(left=False)
        self.right(alone=[NEW])
        self.assertEqual((row['became'], row['undo']), ('', []))

    def test_the_place_nearest_to_where_it_was(self):
        """The owner put it into the playlist two more times."""
        self.comes('B')                             # as the third one
        for before, left in (([NEW, OLD, NEW, OLD, NEW], [NEW, OLD, OLD, NEW]), ([NEW, OLD, OLD, NEW, OLD, NEW], [NEW, OLD, OLD, OLD, NEW]),
                             ([NEW, OLD, OLD, NEW], [NEW, OLD, OLD])):
            with self.subTest(before):
                self.lists['B'] = before
                now = self.now = self.check(self.now)
                change = now.changes[NEW][0]
                now.goes(now.rows[NEW], change, False)
                self.lists['B'] = left
                self.right()
                now.changes[NEW].append(change)

    def test_the_owner_took_it_out_already(self):
        self.comes('A')
        self.lists['A'].remove(NEW)
        self.now = self.check(self.now, alone=[NEW])
        self.goes()
        self.right()

    def test_replaced_after_that(self):
        self.comes('A')
        self.now.now_is(NEW, self.result(BETTER), True, [('A', 2, '1', True)], 'Replaced')
        self.lists['A'][1] = BETTER
        self.right()
        self.assertFalse(self.now.can_leave(NEW), 'the Undo of the better one needs it')
        self.now.put_back(self.now.rows[BETTER], self.now.changes[BETTER][0], True)
        self.lists['A'][1] = NEW
        self.right()
        self.assertEqual((self.now.rows[NEW]['became'], self.now.can_leave(NEW)), ('Added', True))
        self.lists['A'].pop()
        self.goes()
        self.right()
