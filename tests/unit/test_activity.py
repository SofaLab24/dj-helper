"""python -m unittest - activity.json, which remembers what the app did."""
import json
import os
import tempfile
import threading
import unittest
from unittest import mock

import activity
import files
import settings
from activity import WEEK, Activity

HERE, OTHER, NEW = r'C:\rekordbox\master.db', r'D:\other\master.db', r'C:\Music\New.aiff'
CHANGES = {NEW: [dict(old='x')]}


class Remembering(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 1_800_000_000
        for target, name, value in ((settings, 'SETTINGS', os.path.join(tmp.name, 'app', 'settings.json')), (activity.time, 'time', lambda: self.now)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.file, self.it = settings.beside('activity.json'), Activity()

    def add(self, name, library=HERE, changes=(), it=None, **more):
        (it or self.it).add(library, dict(changes), dict(what='upgrade', name=name, **more))

    def names(self, library=HERE, it=None):
        return [e['name'] for e in (it or self.it).shown(library)]

    def test_what_the_page_gets(self):
        self.add('Kolm', path=NEW, puts=[[NEW, ['1']]], was='1', now='3', place='1')
        e, = Activity().shown(HERE)
        self.assertEqual(e, dict(id=e['id'], when=self.now, what='upgrade', state='done', name='Kolm', place='1', was='1', now='3', path=NEW, paths=[], text='', into=''))
        self.assertIsInstance(e['id'], str)
        self.assertEqual(self.it.shown(HERE), [e], 'the id stays the same')

    def test_the_newest_first(self):
        self.it.add(HERE, {}, dict(what='new', name='a'), dict(what='new', name='b'))
        self.now += 5
        self.add('c')
        self.now -= 10
        self.add('the clock was wrong')
        self.assertEqual(self.names(), ['c', 'b', 'a', 'the clock was wrong'])

    def test_nothing_to_add(self):
        self.it.add(HERE, {})
        self.assertFalse(os.path.exists(self.file))

    def test_a_week_later(self):
        self.add('old')
        self.add('can be undone', puts=[[NEW, ['1']]])
        self.it.add(HERE, {}, dict(what='gig', name='gig', puts=[['C:/x.aiff', ['1']], [NEW.upper(), ['1']]]))
        self.add('undone', puts=[['C:/gone.aiff', ['1']]])
        self.add('of another library', OTHER)
        self.now += WEEK
        self.add('new', changes={**CHANGES, 'C:/gone.aiff': []})
        self.assertEqual(self.names(), ['new', 'undone', 'gig', 'can be undone', 'old'], 'just a week')
        self.now += 1
        self.add('newer', changes={**CHANGES, 'C:/gone.aiff': []})
        self.assertEqual((self.names(), self.names(OTHER)), (['newer', 'new', 'gig', 'can be undone'], ['of another library']))
        self.assertEqual(len(files.load(self.file)), 5)

    def test_before_the_library_was_read(self):
        """Nobody knows what can be undone then."""
        self.add('old', puts=[[NEW, ['1']]])
        self.now += 2 * WEEK
        self.it.add(HERE, None, dict(what='upgrade', name='new'))
        self.assertEqual(self.names(), ['new', 'old'])

    def test_not_more_than_a_thousand(self):
        with mock.patch.object(activity, 'MOST', 3):
            for name in 'abcd':
                self.now += 1
                self.add(name, puts=[[NEW, ['1']]], changes=CHANGES)
            self.assertEqual(self.names(), ['d', 'c', 'b'])
            self.it.add(HERE, {}, dict(what='new', name='e'), dict(what='new', name='f'))
            self.assertEqual(self.names(), ['f', 'e', 'd'])
        self.assertEqual((activity.MOST, WEEK), (1000, 604800))

    def test_two_files_of_a_playlist_that_became_the_same_one(self):
        """One Undo takes one change back. An entry from before there were groups has two parts for each."""
        twice = [[NEW, ['1']], [NEW, ['1']]]
        self.it.add(HERE, {}, dict(what='gig', name='old', puts=twice))
        self.assertEqual(Activity().shown(HERE)[0]['paths'], [NEW, NEW])
        self.it.gone(HERE, NEW, ['1'])
        self.assertEqual([e['paths'] for e in Activity().shown(HERE)], [[NEW]])
        self.it.gone(HERE, NEW, ['1'])
        self.it.add(HERE, {}, dict(what='gig', name='new', puts=[*([*p, 'a'] for p in twice), ['C:/x.aiff', ['1'], 'b']]))
        self.assertEqual([(e['name'], e['paths']) for e in Activity().shown(HERE)], [('new', ['C:/x.aiff', NEW])], 'one Undo for each group')

    def test_undo_takes_the_newest_one_for_these_playlists(self):
        for name, lists in (('first', ['1']), ('second', ['1']), ('elsewhere', ['2'])):
            self.add(name, puts=[[NEW, lists]])
        self.it.gone(OTHER, NEW, ['1'])
        self.it.gone(HERE, 'C:/else.aiff', ['1'])
        self.assertEqual(len(self.names()), 3)
        self.it.gone(HERE, NEW.lower(), ['1'])
        self.assertEqual(self.names(), ['elsewhere', 'first'])

    def test_another_library(self):
        self.add('here')
        self.add('there', OTHER)
        self.assertEqual((self.names(HERE.upper()), self.names(OTHER), self.names('')), (['here'], ['there'], []))

    def test_two_windows(self):
        second = Activity()
        self.add('a', puts=[[NEW, ['1']]])
        self.add('b', it=second)
        self.assertEqual((self.names(), self.names(it=second)), (['b', 'a'],) * 2)
        second.gone(HERE, NEW, ['1'])
        self.assertEqual(self.names(), ['b'])

    def test_two_windows_at_once(self):
        windows = [Activity(), Activity()]
        threads = [threading.Thread(target=lambda it=it, w=w: [self.add(f'{w}{n}', it=it) for n in range(10)]) for w, it in enumerate(windows)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(set(self.names())), 20)

    def test_a_full_disk(self):
        """It still counts until the app is closed, and is written down as soon as there is space."""
        self.add('a', puts=[[NEW, ['1']]])
        with mock.patch.object(files, 'write', side_effect=OSError('full')):
            self.add('b')
            self.it.gone(HERE, NEW, ['1'])
            self.assertEqual((self.names(), self.names(it=Activity())), (['b'], ['a']))
        self.add('c')
        self.assertEqual(self.names(it=Activity()), ['c', 'b'])
        Activity().add(HERE, {}, dict(what='new', name='d'))
        os.remove(self.file)
        self.assertEqual(self.names(), [], 'what was written down is not kept anywhere else')

    def test_a_damaged_file(self):
        self.add('good', puts=[[NEW, ['1']]])
        (key, good), = files.load(self.file).items()
        wrong = [None, 5, 'x', [], {}, *({k: v for k, v in good.items() if k != left} for left in good),
                 *({**good, k: v} for k, v in (('what', 'else'), ('what', []), ('state', 'x'), ('when', '1'), ('when', True), ('when', -1), ('when', 1e300), ('when', float('nan')), ('place', 5), ('name', None),
                                               ('library', 5), ('was', 1), ('now', 1), ('path', 1), ('text', 1), ('into', 1), ('puts', 5), ('puts', [5]), ('puts', [['a']]), ('puts', [[5, []]]), ('puts', [['a', 'b']])))]
        for text in ('', 'half {', '[]', '5', *(json.dumps({key: w}) for w in wrong)):
            with self.subTest(text):
                files.write(self.file, text)
                self.assertEqual(self.names(), [])
                self.it.gone(HERE, NEW, ['1'])
                self.add('next')
                self.assertEqual(self.names(), ['next'])
        files.write(self.file, json.dumps({**{str(n): w for n, w in enumerate(wrong)}, key: good}))
        self.assertEqual(self.names(), ['good'])


if __name__ == '__main__':
    unittest.main()
