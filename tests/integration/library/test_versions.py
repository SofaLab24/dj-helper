"""python -m unittest - all files of a track: the ones that sound the same, and what the app made or found. The sound itself is in test_replace.py."""
import contextlib
import json
import os
import shutil
import threading
import unittest
from unittest import mock

import settings
from library import replace, versions
from tests.pretend.gig import CDJ, DULL, NEW, NOISE, Gig, goal, write
from tests.sounds import write as encode


class Versions(Gig):
    """Floor.mp3 with 2 cues is in Friday, and Floor (Original Mix).flac in Sunday."""

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(versions, 'threading', mock.Mock(wraps=threading, Thread=lambda target, args, daemon: mock.Mock(start=lambda: target(*args))))
        patch.start()
        self.addCleanup(patch.stop)
        settings.save(player=NEW)
        self.mp3, self.flac = self.add('Kolm - Floor.mp3', 'mp3', '1', kbps=320, cues=2), self.add('Kolm - Floor (Original Mix).flac', 'flac', '3')
        self.api.library()

    def together(self):
        """-> the names of the files of each track that has several, after everything was compared"""
        if self.api.versions()['working']:
            self.assertFalse(self.api.versions()['working'])
        return sorted(sorted(map(os.path.basename, t)) for t in self.api.versions()['tracks'])

    def file(self, path):
        return next((f for f in self.api.versions()['files'] if f['path'] == path), None)

    both = [['Kolm - Floor (Original Mix).flac', 'Kolm - Floor.mp3']]

    def test_the_sound_is_compared_once(self):
        first = self.api.versions()
        self.assertEqual((first['tracks'], first['working']), ([], True))
        self.assertEqual((self.together(), len(self.compared)), (self.both, 1))
        self.reopened()
        self.assertEqual((self.together(), len(self.compared)), (self.both, 1), 'the app was closed')
        encode(self.mp3, 'mp3', DULL, 320)
        self.api.library()
        self.assertEqual((self.together(), len(self.compared)), (self.both, 2), 'the file changed')

    def test_another_sound(self):
        self.other = True
        self.assertEqual((self.together(), len(self.compared)), ([], 1))
        self.reopened()
        self.assertEqual((self.together(), len(self.compared)), ([], 1))

    def asked(self):
        self.together()
        return [([os.path.basename(p) for p in a['paths']], a['same']) for a in self.api.versions()['asks']]

    def says(self, what):
        """-> the files of the tracks after this answer, and what is still asked. Both are the same after the app was closed"""
        said = self.api.same_track(self.pair, what), self.together(), self.asked()
        self.reopened()
        self.assertEqual((self.together(), self.asked()), said[1:])
        return said

    def test_the_same_name_and_another_sound_is_a_question(self):
        self.other = True
        question = [(self.both[0], False)]
        self.assertEqual(self.asked(), question)
        self.pair = self.api.versions()['asks'][0]['pair']
        self.assertEqual([self.says(what) for what in ('same', 'other', '')], [('', self.both, []), ('', [], []), ('', [], question)])
        self.assertEqual(len(self.compared), 1)
        self.says('same')
        encode(self.mp3, 'mp3', DULL, 320)
        self.api.same_track(self.pair, 'same')
        self.api.library()
        self.assertEqual((self.asked(), len(self.compared)), (question, 2), 'the file changed')

    def test_another_name_and_the_same_sound_is_a_question(self):
        clean = self.add('Kolm - Floor (Clean).mp3', 'mp3', '1', kbps=320)
        self.api.library()
        self.assertEqual(self.asked(), [(['Kolm - Floor (Clean).mp3', self.both[0][0]], True)])
        self.pair = self.api.versions()['asks'][0]['pair']
        self.assertEqual(self.says('other'), ('', self.both, []))
        self.assertEqual(self.says('same'), ('', [sorted([os.path.basename(clean), *self.both[0]])], []))

    def test_another_name_and_another_sound_is_no_question(self):
        self.other = True
        os.remove(self.flac)
        self.add('Kolm - Floor (Clean).mp3', 'mp3', '1', kbps=320)
        self.api.library()
        self.assertEqual((self.asked(), len(self.compared)), ([], 1))

    def test_an_answer_that_can_not_be_written_down(self):
        self.other = True
        self.asked()
        with mock.patch.object(versions.files, 'write', side_effect=OSError(28, 'full')):
            self.assertIn('full', self.api.same_track(self.api.versions()['asks'][0]['pair'], 'same'))
        self.assertEqual(len(self.asked()), 1)

    def test_an_answer_moves_with_the_file(self):
        self.other = True
        self.asked()
        self.api.same_track(self.api.versions()['asks'][0]['pair'], 'same')
        now = os.path.join(self.tmp, 'Kolm - Floor.flac')
        os.rename(self.flac, now)
        self.api._follow(self.flac, now)
        self.change(f"UPDATE djmdContent SET FolderPath = '{now}' WHERE ID = 'Kolm - Floor (Original Mix).flac'")
        self.api.library()
        self.assertEqual((self.together(), self.asked()), ([['Kolm - Floor.flac', 'Kolm - Floor.mp3']], []))

    def test_an_upgrade_belongs_to_its_track_before_it_was_compared(self):
        """Nothing is compared while it works, and the list would have two rows meanwhile."""
        self.api.upgrade([self.fake], None)
        with mock.patch.object(self.api, '_getting', lambda: 'upgrading'):
            self.assertIn(['Better.flac', 'Fake.flac'], sorted(sorted(map(os.path.basename, t)) for t in self.api.versions()['tracks']))
            for changes in self.api._list.changes.values():
                changes[-1]['doubt'] = 'May be another version'
            self.assertEqual(self.api.versions()['tracks'], [])

    def test_nobody_has_to_wait_for_the_files(self):
        """It listens to copies, so an upgrade can move the files meanwhile."""
        self.together()
        self.assertFalse({self.mp3, self.flac} & {*self.compared[0]})
        self.assertFalse(any(map(os.path.exists, self.compared[0])), 'the copies are gone again')

    def test_not_while_an_upgrade_or_a_gig_needs_the_files(self):
        """It goes on by itself after that."""
        self.add('Kolm - Floor.wav', 'pcm_s16le', '2')
        self.api.library()
        with mock.patch.object(self.api, '_getting', lambda: 'upgrading'):
            self.assertTrue(self.api.versions()['working'])
            self.assertEqual(self.compared, [])
        with mock.patch.object(self.api, '_getting', side_effect=['', '', 'upgrading']):
            self.api.versions()
        self.assertEqual(len(self.compared), 1)
        self.assertEqual((self.together(), len(self.compared)), ([sorted([*self.both[0], 'Kolm - Floor.wav'])], 3))

    def test_a_file_is_only_held_while_it_is_copied(self):
        copy, same, held = shutil.copyfile, self.api._same, []
        with mock.patch.object(shutil, 'copyfile', lambda a, b: a.startswith(self.music) and held.append(self.api._replacing.locked()) or copy(a, b)), \
                mock.patch.object(self.api, '_same', lambda *a: held.append(self.api._replacing.locked()) or same(*a)):
            self.together()
        self.assertEqual((held, self.api._replacing.locked()), ([True, True, False], False))

    def test_a_gig_waits_for_a_copy(self):
        """It doesn't say that the app is busy, and both come to an end."""
        copy, said, gigs = shutil.copyfile, [], []

        def slow(*a):
            if not gigs:
                gigs.append(threading.Thread(target=lambda: said.append(self.api.get_ready('3', goal())), daemon=True))
                gigs[0].start()
                gigs[0].join(.1)
                self.assertEqual(said, [])
            return copy(*a)
        with mock.patch.object(shutil, 'copyfile', slow):
            self.api.versions()
        gigs[0].join(20)
        self.assertEqual((said, set(self.both[0]) <= set(self.together()[0])), ([''], True))

    def test_when_it_can_not_be_compared_now(self):
        with mock.patch.object(shutil, 'copyfile', side_effect=OSError(28, 'full')):
            self.assertEqual(self.together(), [])
        self.assertEqual(self.reopened() or self.together(), self.both, 'the next start tries again')

    def test_closing_the_app_says_nothing_about_the_sound(self):
        with mock.patch.object(self.api, '_same', lambda *_: self.api.cancel()):
            self.api.versions()
        self.assertFalse(os.path.exists(settings.beside('versions.json')))

    def test_a_damaged_memory(self):
        self.together()
        path = settings.beside('versions.json')
        with open(path, encoding='utf-8') as f:
            pair, = json.load(f)
        for e in ([], 'x', [None, None, 'same', 'sound'], [[1], [2], 'same', 'sound'], [1, 2, 3, 4]):
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({pair: e, 'x': e}, f)
            self.api._follow(self.mp3, self.mp3 + 'x')
            self.assertEqual(self.together(), self.both, e)

    def test_the_cues(self):
        self.assertEqual(self.api.versions()['cues'], {os.path.normcase(self.mp3): 2})
        self.together()
        self.cues('Kolm - Floor (Original Mix).flac', 3)
        self.assertEqual(self.api.versions()['cues'][os.path.normcase(self.flac)], 3)

    def test_a_file_that_was_moved(self):
        self.together()
        now = os.path.join(self.tmp, 'A.flac')
        os.rename(self.flac, now)
        self.api._follow(self.flac, now)
        self.change(f"UPDATE djmdContent SET FolderPath = '{now}' WHERE ID = 'Kolm - Floor (Original Mix).flac'")
        self.compared.clear()
        self.api._list.changes[now] = [dict(old=self.mp3, how='Replaced', stamp=None, lists=[], places=[], lost=[], added=False)]     # its name says nothing now
        self.api.library()
        self.assertEqual((self.together(), self.compared), ([['A.flac', 'Kolm - Floor.mp3']], []))

    def test_an_old_version_that_is_in_no_playlist(self):
        self.api.upgrade([self.fake], None)
        new = os.path.join(self.music, 'Better.flac')
        for when in ('right away', 'after another check'):
            self.assertIn(['Better.flac', 'Fake.flac'], self.together(), when)
            self.assertEqual((self.file(self.fake)['state'], self.file(new)), ('fake', None), when)
            self.assertTrue(self.api._known(self.fake), when)
            self.api._list.changes.clear()
            with contextlib.suppress(FileNotFoundError):
                os.remove(settings.beside('undo.json'))
            self.api.library()
        os.remove(self.fake)
        self.assertNotIn(['Better.flac', 'Fake.flac'], self.together(), 'it is gone')

    def test_an_upgrade_that_only_the_owner_wanted(self):
        self.api.upgrade([self.fake], None)
        self.other = True
        self.assertEqual(self.together(), [])

    def test_a_file_for_a_gig(self):
        self.other = True
        self.ready('3', player=CDJ)
        name = f'Sunday ({CDJ})'
        song = next(f for f in self.api.versions()['files'] if f['name'] == 'Song.aiff')
        self.assertEqual((song['copy'], song['state']), (name, 'good'))
        self.assertIn(['Song.aiff', 'Song.wav'], self.together(), 'nobody has to compare what was converted')
        self.api.delete_copy(name)
        self.assertNotIn(['Song.aiff', 'Song.wav'], self.together())

    def test_a_file_that_was_found_and_then_converted(self):
        """The fake isn't what the AIFF was made from."""
        self.ready(player=CDJ)
        self.assertIn(['Better.aiff', 'Better.flac', 'Fake.flac'], self.together())

    def test_a_file_that_was_found_and_never_used(self):
        """And that was converted after that. Only the gig knows them."""
        found, made = (encode(os.path.join(self.home, n), c, NOISE) for n, c in (('X.flac', 'flac'), ('Y.aiff', 'pcm_s16be')))
        self.api._memory().keep(self.mp3, 'found', found)
        self.api._memory().keep(found, '.aiff', made)
        self.assertEqual(self.together(), [[*self.both[0], 'X.flac', 'Y.aiff']])
        self.assertEqual({f['name']: f['state'] for f in self.api.versions()['files']}, {'X.flac': 'good', 'Y.aiff': 'good'})

    def test_a_file_that_nobody_has_read(self):
        """Like after an update of the app. One that can't be read has no line."""
        self.api.upgrade([self.fake], None)
        for name in ('undo.json', 'checked.json'):
            os.remove(settings.beside(name))
        self.reopened()
        damaged = self.add('Damaged.mp3', 'mp3', kbps=320)
        with open(damaged, 'wb') as f:
            f.write(b'x')
        self.api._list.left_out.append(damaged)
        self.together()
        self.assertEqual((self.file(self.fake)['state'], self.file(damaged)), ('fake', None))

    def test_the_original_changed_after_it_was_converted(self):
        self.convert('1')
        self.other = True
        write(self.song, seed=9)
        self.api.library()
        self.assertNotIn(['Song.aiff', 'Song.wav'], self.together())

    def test_what_a_gig_converted_in_the_playlist(self):
        self.other = True
        self.convert('1')
        self.assertIn(['Song.aiff', 'Song.wav'], self.together())

    def test_a_folder(self):
        self.api.scan(self.music)
        self.assertEqual(self.api.versions(), dict(tracks=[], asks=[], said=[], files=[], better=[], cues={}, working=False))


if __name__ == '__main__':
    unittest.main()
