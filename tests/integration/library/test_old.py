"""python -m unittest - the old versions go to the Recycle Bin, and nothing else ever does. The bin is a folder here."""
import json
import os
import shutil
import unittest
from unittest import mock

import files
import settings
from check import realquality as q
from library import bin, rekordbox
from tests.pretend import library
from tests.pretend.gig import DULL, NEW, NOISE, Gig, write
from tests.sounds import content
from tests.sounds import write as encode

MISSING = 'To take it out of rekordbox too, plug in your drives and choose File > Display All Missing Files there.'
THROW = bin.throw                                   # the real one


class World(Gig):
    """Fake.flac became Better.flac in two playlists."""

    def setUp(self):
        super().setUp()
        settings.save(player=NEW)
        self.bin, self.held = os.path.join(self.tmp, 'bin'), True
        os.mkdir(self.bin)
        for name, value in (('throw', self.throw), ('holds', lambda path: self.held)):
            patch = mock.patch.object(bin, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.there, self.second = os.path.join(self.music, 'Better.flac'), os.path.join(self.tmp, 'second.db')

    def throw(self, path):
        shutil.move(path, self.bin)

    def upgrade(self, path=''):
        self.assertEqual(self.api.upgrade([path or self.fake], None), '')
        if self.waits():                            # it has cues
            self.api.answer(path, 'use')
        self.assertEqual(self.api.getting_ready()['state'], 'done')

    def another(self, name, better, cues=0, sound=DULL):
        """One more fake, which was upgraded too."""
        path = self.add(name, 'flac', '3', sound=sound, cues=cues)
        self.somebody(name, better, 'flac')
        self.api.library()
        self.upgrade(path)
        return path

    def small(self, name='Small.mp3', **more):
        """One that is honest and below 320, which was upgraded too."""
        path = self.add(name, 'mp3', '3', kbps=192, **more)
        self.somebody(name, f'Better {name[:-4]}.flac', 'flac')
        self.api.library()
        self.assertEqual(self.api._list.rows[path]['state'], 'low')
        self.upgrade(path)
        return path

    def whys(self):
        return {os.path.basename(f['old']): f['why'] for f in self.api.old_versions()}

    def stays(self, why, path=''):
        """Whoever looks sees why, and pressing the button does nothing."""
        path, before = path or self.fake, content(path or self.fake)
        self.assertEqual(self.api.delete_old([path], True), dict(rows=[], text=f'1 stays: {why}.'))
        self.assertEqual((content(path), os.listdir(self.bin)), (before, []))
        if why not in ('Another program uses it', "It isn't an old version anymore", "Windows couldn't put it into the Recycle Bin"):
            self.assertEqual(self.whys()[os.path.basename(path)], why)


class Deleting(World):
    def test_one(self):
        self.upgrade()
        size, orders = os.path.getsize(self.fake), self.orders()
        self.assertEqual(self.api.old_versions(), [dict(stay=self.there, track=[self.there, self.fake], old=self.fake, size=size, cues=0, more=False, doubt='', why='')])
        done = self.api.delete_old([self.fake])
        self.assertEqual(done['text'], f'The old version is in the Recycle Bin. {MISSING}')
        r, = done['rows']
        self.assertEqual((r['path'], r['undo'], r['was'], r['became'], r['lists']), (self.there, [], None, '', ['1', '2']))
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.fake), os.path.isfile(self.there), self.orders()), (['Fake.flac'], False, True, orders))
        self.assertEqual((self.api.old_versions(), self.api.delete_old([self.fake])['text']), ([], "1 stays: It isn't an old version anymore."))
        json.dumps(done)                            # it goes to the page

    def test_after_the_app_was_closed(self):
        self.upgrade()
        self.reopened()
        self.api.delete_old([self.fake.upper()])
        self.assertEqual(os.listdir(self.bin), ['Fake.flac'])
        self.reopened()
        self.assertEqual((self.api._list.rows[self.there]['undo'], self.api.old_versions()), ([], []))

    def test_restored_from_the_bin(self):
        self.upgrade()
        self.api.delete_old([self.fake])
        shutil.move(os.path.join(self.bin, 'Fake.flac'), self.fake)
        self.reopened()
        self.assertEqual((self.api._list.rows[self.there]['undo'], self.whys()), ([['1', '2']], {'Fake.flac': ''}))
        self.assertIsInstance(self.api.undo(self.there, None), list)
        self.assertEqual(self.order('2'), ['Song.wav', 'Fake.flac'])

    def test_one_below_320(self):
        path = self.small()
        self.assertEqual(self.whys(), {'Small.mp3': ''})
        self.assertEqual(self.api.delete_old([path])['text'], f'The old version is in the Recycle Bin. {MISSING}')
        self.assertEqual((os.listdir(self.bin), os.path.exists(path), self.whys()), (['Small.mp3'], False, {}))

    def test_one_below_320_restored_from_the_bin(self):
        path, new = self.small(), os.path.join(self.music, 'Better Small.flac')
        self.api.delete_old([path])
        shutil.move(os.path.join(self.bin, 'Small.mp3'), path)
        self.reopened()
        self.assertEqual((self.api._list.rows[new]['undo'], self.whys()), ([['3']], {'Small.mp3': ''}))
        self.assertIsInstance(self.api.undo(new, None), list)
        self.assertIn('Small.mp3', self.order('3'))
        self.assertNotIn('Better Small.flac', self.order('3'))

    def test_one_below_320_together_with_a_fake(self):
        path = self.small()
        self.upgrade()
        self.assertEqual(self.whys(), {'Small.mp3': '', 'Fake.flac': ''})
        self.assertIn('2 old versions are in the Recycle Bin.', self.api.delete_old([path, self.fake])['text'])
        self.assertEqual((sorted(os.listdir(self.bin)), self.whys()), (['Fake.flac', 'Small.mp3'], {}))

    def test_one_below_320_that_the_owner_called_good(self):
        """That doesn't make it any better."""
        path = self.add('Called good.mp3', 'mp3', '3', sound=DULL, kbps=192)
        self.somebody('Called good.mp3', 'Sure.flac', 'flac')
        self.api.library()
        self.api.answer(path, 'good')
        r = self.api._list.rows[path]
        self.assertEqual((r['said'], r['state']), ('good', 'low'))
        self.upgrade(path)
        self.assertEqual(self.whys(), {'Called good.mp3': ''})
        self.api.delete_old([path])
        self.assertEqual(os.listdir(self.bin), ['Called good.mp3'])

    def test_several_and_one_stays(self):
        odd = self.another('Žąsis \N{OWL}.flac', 'Goose.flac')
        cues, kept = self.another('Cues.flac', 'No cues.flac', cues=3), self.another('Kept.flac', 'New.flac')
        self.upgrade()
        self.change("UPDATE djmdSongPlaylist SET ContentID = 'Kept.flac' WHERE ID = '1-1'")
        self.assertEqual({os.path.basename(f['old']): f['cues'] for f in self.api.old_versions() if f['cues']}, {'Cues.flac': 3})
        done = self.api.delete_old([kept, odd, cues, self.fake])
        self.assertEqual(done['text'], '2 old versions are in the Recycle Bin. To take them out of rekordbox too, plug in your drives and choose File > Display All Missing Files there. '
                                       "2 stay: It's in a playlist.")
        self.assertEqual((sorted(os.listdir(self.bin)), os.path.isfile(kept), os.path.isfile(cues), len(done['rows'])), (['Fake.flac', os.path.basename(odd)], True, True, 2))

    def test_only_those_that_were_asked_for(self):
        other = self.another('Other.flac', 'New.flac')
        self.upgrade()
        self.assertEqual(self.api.delete_old([]), dict(rows=[], text=''))
        self.api.delete_old([self.fake])
        self.assertEqual((os.listdir(self.bin), os.path.isfile(other)), (['Fake.flac'], True))

    def test_cues(self):
        """They only go when the button said so."""
        cues = self.another('Cues.flac', 'No cues.flac', cues=1)
        self.assertEqual(self.api.old_versions()[0]['cues'], 1)
        self.assertEqual(self.api.delete_old([cues])['text'], '1 stays: It has more cues.')
        self.assertTrue(os.path.isfile(cues))
        self.assertIn('The old version is in', self.api.delete_old([cues], cues=True)['text'])
        self.assertEqual(os.listdir(self.bin), ['Cues.flac'])

    def test_one_whose_new_one_may_be_another_version(self):
        """Nobody listened and nothing is the same for sure, so the button for all leaves it alone."""
        other = self.another('Other.flac', 'New.flac')
        self.upgrade()
        self.api._list.changes[self.there][0]['doubt'] = 'May be another version'
        self.assertEqual({os.path.basename(f['old']): f['doubt'] for f in self.api.old_versions()}, {'Fake.flac': 'The better one may be another version', 'Other.flac': ''})
        done = self.api.delete_old([other, self.fake], cues=True)
        self.assertIn('1 stays: The better one may be another version.', done['text'])
        self.assertEqual((os.listdir(self.bin), os.path.isfile(self.fake)), (['Other.flac'], True))
        self.assertIn('The old version is in', self.api.delete_old([self.fake], doubt=True)['text'])
        self.assertFalse(os.path.isfile(self.fake))

    def test_cues_since_the_owner_looked(self):
        self.upgrade()
        self.assertEqual(self.api.old_versions()[0]['cues'], 0)
        self.cues('Fake.flac', 2)
        self.assertEqual(self.api.delete_old([self.fake])['text'], '1 stays: It has more cues.')
        self.assertTrue(os.path.isfile(self.fake))

    def test_one_that_stops_in_the_middle(self):
        """The owner can't say that it's good either."""
        with mock.patch.object(q, 'analyze', wraps=q.analyze) as analyze:
            analyze.side_effect = lambda path: {**analyze._mock_wraps(path), **(dict(stops=2) if 'Half' in path else {})}
            path = self.another('Half.flac', 'Whole.flac', sound=NOISE)
            self.assertEqual(self.whys(), {'Half.flac': ''})
            self.api.delete_old([path])
        self.assertEqual(os.listdir(self.bin), ['Half.flac'])

    def test_one_that_the_owner_called_fake(self):
        path = self.unsure()
        self.somebody('Unsure.wav', 'Sure.flac', 'flac')
        self.api.answer(path, 'fake')
        self.upgrade(path)
        self.assertEqual(self.whys(), {'Unsure.wav': ''})

    def test_replaced_in_two_steps(self):
        """It's one file, so it's there once."""
        first = self.api._checked.result(self.better)
        for playlist in '12':
            with self.only(playlist):
                self.api._swap(self.fake, {**first, 'path': self.there if playlist == '2' else self.better}, 'Replaced')
        self.assertEqual([f['old'] for f in self.api.old_versions()], [self.fake])

    def test_lossless_after_the_upgrade(self):
        """Fake.flac became an MP3 320, and that one became lossless. The fake can go, and the good MP3 stays."""
        self.finder.files.clear()
        self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320)
        self.upgrade()
        mp3 = os.path.join(self.music, 'Honest.mp3')
        self.somebody('Honest.mp3', 'Large.flac', 'flac')
        self.upgrade(mp3)
        for _ in range(2):                          # also after the app was closed
            self.assertEqual([(os.path.basename(f['stay']), f['old'], f['why']) for f in self.api.old_versions()], [('Large.flac', self.fake, '')])
            self.reopened()
        self.api.delete_old([self.fake, mp3])
        self.assertEqual((os.listdir(self.bin), os.path.isfile(mp3)), (['Fake.flac'], True))

    def test_a_doubt_after_the_upgrade(self):
        """The one that stays is Large.flac, and that may be another version than the fake too."""
        self.finder.files.clear()
        self.somebody('Fake.flac', 'Honest.mp3', 'libmp3lame', kbps=320)
        self.upgrade()
        mp3 = os.path.join(self.music, 'Honest.mp3')
        self.somebody('Honest.mp3', 'Large.flac', 'flac')
        self.upgrade(mp3)
        self.api._list.changes[os.path.join(self.music, 'Large.flac')][0]['doubt'] = 'May be another version'
        self.assertEqual(self.api.delete_old([self.fake])['text'], '1 stays: The better one may be another version.')
        self.assertTrue(os.path.isfile(self.fake))

    def test_converted_after_the_upgrade(self):
        """Fake.flac became Better.flac, and a gig made Better.aiff from that. Both can go, and the AIFF stays."""
        self.upgrade()
        aiff = os.path.join(self.home, 'Better.aiff')
        os.makedirs(self.home, exist_ok=True)
        self.api._swap(self.there, self.api._checked.result(encode(aiff, 'pcm_s16be', NOISE)), 'Converted')
        for _ in range(2):                          # also after the app was closed
            r, = (r for r in self.api._list.results if r['name'] == 'Better.aiff')
            self.assertEqual((r['became'], r['upgraded'], r['was']['name']), ('Converted', True, 'Better.flac'))
            self.assertEqual([(f['stay'], f['old'], f['why']) for f in self.api.old_versions()], [(r['path'], self.there, ''), (r['path'], self.fake, '')])
            self.reopened()
        done = self.api.delete_old([self.fake, self.there, r['path']])
        self.assertEqual((sorted(os.listdir(self.bin)), os.path.isfile(r['path'])), (['Better.flac', 'Fake.flac'], True))
        self.assertEqual([(r['name'], r['became'], r['upgraded'], len(r['undo'])) for r in done['rows']], [('Better.aiff', '', False, 0)])
        self.assertIn("1 stays: It isn't an old version anymore", done['text'])

    def test_converted_in_one_of_two_playlists(self):
        """Both tracks took the place of the fake, and it's still one file."""
        self.upgrade()
        with self.only('1'):
            self.api._swap(self.there, self.api._checked.result(encode(os.path.join(self.home, 'Better.aiff'), 'pcm_s16be', NOISE)), 'Converted')
        fake, flac = sorted(self.api.old_versions(), key=lambda f: f['why'])
        self.assertEqual((flac['old'], flac['why']), (self.there, "It's in a playlist"))
        f = fake
        self.assertEqual((f['old'], os.path.basename(f['stay']), sorted(map(os.path.basename, f['track']))), (self.fake, 'Better.aiff', ['Better.aiff', 'Better.flac', 'Fake.flac']))
        self.assertEqual(sorted((r['name'], r['upgraded']) for r in self.api.delete_old([self.fake])['rows']), [('Better.aiff', False), ('Better.flac', False)])

    def test_back_and_forth(self):
        """Two files that were made from each other. Nobody waits forever."""
        self.upgrade()
        c = {**self.api._list.changes[self.there][0], 'how': 'Converted'}
        self.api._list.changes.update({self.there: [{**c, 'old': self.song}], self.song: [{**c, 'old': self.there}]})
        self.assertEqual(self.api.old_versions(), [])


class Staying(World):
    """Each reason, when it only became true after the button was there."""

    def setUp(self):
        super().setUp()
        self.before()
        self.upgrade()
        self.assertEqual(self.whys(), {'Fake.flac': ''})

    def before(self):
        self.assertEqual(self.api._list.rows[self.fake]['state'], 'fake')

    def test_the_new_one_is_gone(self):
        os.remove(self.there)
        self.stays("It isn't an old version anymore")

    def test_both_are_the_same_file(self):
        os.remove(self.there)
        os.link(self.fake, self.there)
        self.stays("It isn't an old version anymore")

    def test_nobody_can_tell_if_they_are_the_same(self):
        with mock.patch.object(os.path, 'samefile', side_effect=OSError('no')):
            self.stays('The better one is gone')

    def test_the_new_one_is_a_fake_too(self):
        encode(self.there, 'flac', DULL)
        self.stays("It isn't an old version anymore")

    def test_the_owner_calls_the_new_one_a_fake(self):
        self.api.answer(self.there, 'fake')
        self.stays("It isn't an old version anymore")

    def test_a_playlist_has_it_again(self):
        self.change("INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, created_at, updated_at) VALUES ('again', '3', 'Fake.flac', 9, 'x', 'x')",
                    f"UPDATE djmdContent SET FolderPath = '{self.fake.upper().replace(chr(92), '/')}' WHERE ID = 'Fake.flac'")
        self.stays("It's in a playlist")

    def test_it_is_in_an_imported_copy(self):
        """Which the list doesn't show."""
        self.change("INSERT INTO djmdPlaylist (ID, Name, ParentID, Attribute, Seq, created_at, updated_at) VALUES ('7', 'Sunday (CDJ-2000)', 'root', 0, 9, 'x', 'x')",
                    "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, created_at, updated_at) VALUES ('copy', '7', 'Fake.flac', 1, 'x', 'x')")
        self.stays("It's in a playlist")

    def test_it_changed(self):
        os.utime(self.fake, (1, 1))
        self.stays('It changed since DJ Helper compared it')

    def test_nobody_knows_how_it_was(self):
        self.api._list.changes[self.there][0]['stamp'] = None
        self.stays('It changed since DJ Helper compared it')

    def copy(self, **more):
        copy = dict(playlist='1', name='Friday', kind='CDJ-2000', folder='Friday (CDJ-2000)', when=1, deleted=False, asks=False, music=True, files={}, plan={})
        files.write(settings.beside('copies.json'), json.dumps(dict(copies=[{**copy, **more}])))

    def test_a_copy_was_made_from_it(self):
        was = {'Fake.aiff': [self.fake.upper(), *files.stamp(self.fake)]}
        for more in (dict(files=was), dict(plan=was)):
            with self.subTest(more):
                self.copy(**more)
                self.assertEqual(self.api.delete_old([self.fake])['text'], '1 stays: A copy of a playlist was made from it.')
        self.stays('A copy of a playlist was made from it')

    def test_a_copy_has_it_as_it_is(self):
        self.copy()
        folder = os.path.join(self.home, 'Friday (CDJ-2000)')
        os.makedirs(folder)
        with open(os.path.join(folder, 'Friday (CDJ-2000).m3u8'), 'w', encoding='utf-8', newline='') as f:
            f.write(f'#EXTM3U\r\n{self.fake}\r\n')
        self.stays('A copy of a playlist was made from it')

    def test_the_playlist_file_of_a_copy_can_not_be_read(self):
        self.copy()
        path = os.path.join(self.home, 'Friday (CDJ-2000)', 'Friday (CDJ-2000).m3u8')
        for what, why in ((b'\xff\xfe damaged', 'Friday (CDJ-2000).m3u8 is damaged'), (None, 'Permission denied')):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if what:
                with open(path, 'wb') as f:
                    f.write(what)
            else:
                os.remove(path)
                os.mkdir(path)                      # nobody can open that
            self.assertEqual(self.api.delete_old([self.fake]), dict(rows=[], text=f"DJ Helper can't read which copies it made: {why}"))
            self.assertTrue(os.path.isfile(self.fake), why)

    def test_nobody_knows_the_copies(self):
        real = files.read
        with mock.patch.object(files, 'read', lambda path: real(path) if 'copies' not in path else (_ for _ in ()).throw(OSError(13, 'Permission denied'))):
            said = self.api.old_versions()
            self.assertEqual(self.api.delete_old([self.fake]), dict(rows=[], text=said))
        self.assertEqual((said, os.path.isfile(self.fake)), ("DJ Helper can't read which copies it made: Permission denied", True))

    def test_a_drive_without_a_bin(self):
        self.held = False
        self.stays('Its drive has no Recycle Bin')

    def test_the_first_reason_counts(self):
        self.held = False
        os.utime(self.fake, (1, 1))
        self.stays('It changed since DJ Helper compared it')
        with mock.patch.object(os.path, 'samefile', side_effect=OSError('no')):
            self.stays('The better one is gone')

    def test_another_program_uses_it(self):
        kernel = files._kernel
        handle = kernel.CreateFileW(self.fake, 0x80000000, 0, None, 3, 0, None)
        try:
            self.assertEqual(self.api.delete_old([self.fake])['text'], '1 stays: Another program uses it.')
        finally:
            kernel.CloseHandle(handle)
        with open(self.fake, 'rb'):
            self.stays('Another program uses it')
        self.assertIn('The old version is in', self.api.delete_old([self.fake])['text'])

    def test_windows_fails(self):
        other = self.another('Other.flac', 'New.flac')

        def throw(path):
            if path == self.fake:
                raise OSError('no')
            self.throw(path)
        with mock.patch.object(bin, 'throw', throw):
            done = self.api.delete_old([self.fake, other])
        self.assertEqual((done['text'], [r['name'] for r in done['rows']]),
                         (f"The old version is in the Recycle Bin. {MISSING} 1 stays: Windows couldn't put it into the Recycle Bin.", ['New.flac']))
        self.assertEqual((os.listdir(self.bin), self.api._list.rows[self.there]['undo']), (['Other.flac'], [['1', '2']]))

    def test_windows_says_it_worked_but_it_is_still_there(self):
        real, bin.throw = bin.throw, THROW
        self.addCleanup(setattr, bin, 'throw', real)
        with mock.patch.object(bin, '_shell', mock.Mock(**{'SHFileOperationW.return_value': 0})) as shell:
            self.stays("Windows couldn't put it into the Recycle Bin")
        self.assertEqual(shell.SHFileOperationW.call_count, 1)

    def test_it_was_taken_back(self):
        self.api.undo(self.there, None)
        self.stays("It isn't an old version anymore")

    def test_the_owner_says_that_the_old_one_is_good(self):
        self.api._checked.say(self.fake, 'good')
        self.stays("It isn't an old version anymore")

    def test_it_became_a_good_file(self):
        shutil.copyfile(self.there, self.fake)
        self.stays("It isn't an old version anymore")

    def test_the_library_can_not_be_read(self):
        with mock.patch.object(rekordbox, 'read', side_effect=RuntimeError("can't read it")):
            self.assertEqual((self.api.old_versions(), self.api.delete_old([self.fake])), ("can't read it", dict(rows=[], text="can't read it")))
        with mock.patch.object(rekordbox, 'cues', side_effect=RuntimeError("no cues")):
            self.assertEqual(self.api.delete_old([self.fake]), dict(rows=[], text='no cues'))
        self.api._list.library = self.second
        self.assertIn("Your rekordbox library isn't there anymore", self.api.delete_old([self.fake])['text'])
        self.assertTrue(os.path.isfile(self.fake))

    def test_not_while_something_works(self):
        with mock.patch.object(self.api, '_getting', lambda: 'DJ Helper is busy'):
            self.assertEqual(self.api.delete_old([self.fake]), dict(rows=[], text='DJ Helper is busy'))
        self.assertTrue(os.path.isfile(self.fake))

    def test_nothing_else_happens_meanwhile(self):
        held = []
        with mock.patch.object(bin, 'throw', lambda path: held.append(self.api._replacing.locked()) or self.throw(path)):
            self.api.delete_old([self.fake])
        self.assertEqual((held, self.api._replacing.locked()), ([True], False))

    def test_a_list_that_does_not_show_it(self):
        self.api.scan(self.music)
        self.stays("It isn't an old version anymore")

    def test_it_works_while_rekordbox_is_open(self):
        self.running.add('rekordbox.exe')
        self.assertIn('The old version is in', self.api.delete_old([self.fake])['text'])

    def test_another_library(self):
        """What was upgraded in the first one isn't in its list."""
        db = library.connect(self.library)
        db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        db.close()
        shutil.copyfile(self.library, self.second)
        settings.save(library=self.second)
        self.api.library()
        self.stays("It isn't an old version anymore")
        settings.save(library=None)
        self.api.library()
        self.assertEqual(self.whys(), {'Fake.flac': ''})


class WhatTheOwnerHas(World):
    """Next to a WAV only a fake or one below 320 can go, whatever is asked for."""

    def swap(self, old):
        new = os.path.join(self.home, f'New {os.path.splitext(os.path.basename(old))[0]}.wav')
        self.api._swap(old, self.api._checked.result(write(new, 16)), 'Replaced')

    def test_everything_else_stays(self):
        table = {'Fine.flac': ('flac', {}), 'Fine.mp3': ('mp3', dict(kbps=320)), 'Small.mp3': ('mp3', dict(kbps=128)), 'Maybe.wav': ('pcm_s16le', dict(sr=22050)), 'Called good.flac': ('flac', dict(sound=DULL)),
                 'A fake.flac': ('flac', dict(sound=DULL)), 'Damaged.mp3': ('mp3', {})}
        paths = {name: self.add(name, codec, '3', **more) for name, (codec, more) in table.items()}
        with open(paths['Damaged.mp3'], 'wb') as f:
            f.write(b'nothing that anybody can hear')
        self.api.library()
        self.api.answer(paths['Called good.flac'], 'good')
        states = {name: self.api._list.rows[p]['state'] for name, p in paths.items()}
        self.assertEqual(states, {'Fine.flac': 'good', 'Fine.mp3': 'good', 'Small.mp3': 'low', 'Maybe.wav': 'unsure', 'Called good.flac': 'good', 'A fake.flac': 'fake', 'Damaged.mp3': 'broken'})
        for path in paths.values():
            self.swap(path)
        self.upgrade()
        olds = {name: paths[name] for name in ('Small.mp3', 'A fake.flac')}
        before = {p: content(p) for p in (*(p for p in paths.values() if p not in olds.values()), self.good, self.song, self.there)}
        self.assertEqual(self.whys(), dict.fromkeys(['Fake.flac', *olds], ''))
        done = self.api.delete_old([*before, *olds.values(), self.fake], cues=True)
        self.assertIn(f"{len(before)} stay: It isn't an old version anymore", done['text'])
        self.assertEqual((sorted(os.listdir(self.bin)), {p: content(p) for p in before}), (['A fake.flac', 'Fake.flac', 'Small.mp3'], before))


if __name__ == '__main__':
    unittest.main()
