"""python -m unittest - of several files of a track, one good one always stays. The bin is a folder here."""
import json
import os
import shutil
import threading
import unittest
from unittest import mock

import files
import settings
from check import realquality as q
from gig import run
from library import bin, rekordbox, versions
from library.replace import NotThere
from tests.pretend import library
from tests.pretend.gig import DULL, NOISE, Gig
from tests.sounds import content
from tests.sounds import write as encode

AGAIN, OTHER, CHANGED = "It isn't an old version anymore", 'The better one may be another version', 'It changed since DJ Helper compared it'


class Track(Gig):
    """Floor.aiff is in Friday. What else there is of it is in no playlist, and the sound of all of them was compared."""
    there = 'Kolm - Floor.aiff', 'pcm_s16be'

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(versions, 'threading', mock.Mock(wraps=threading, Thread=lambda target, args, daemon: mock.Mock(start=lambda: target(*args))))
        patch.start()
        self.addCleanup(patch.stop)
        self.bin, self.held, self.meanwhile = os.path.join(self.tmp, 'bin'), True, {}
        os.mkdir(self.bin)
        for name, value in (('throw', self.throw), ('holds', lambda path: self.held)):
            patch = mock.patch.object(bin, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.aiff = self.add(*self.there, '1')

    def throw(self, path):
        """And then something happens, before the next one."""
        shutil.move(path, self.bin)
        self.meanwhile.pop(os.path.basename(path), lambda: None)()

    def more(self, name, codec='libmp3lame', *playlists, **more):
        return self.add(f'Kolm - Floor{name}', codec, *playlists, **{**(dict(kbps=320) if codec == 'libmp3lame' else {}), **more})

    def look(self):
        self.api.library()
        while self.api.versions()['working']:
            pass

    def olds(self):
        """-> name without the track: why it stays, or '' """
        return {os.path.basename(f['old']).removeprefix('Kolm - Floor'): f['why'] for f in self.api.old_versions()}

    def delete(self, *paths, **more):
        """-> the names in the Recycle Bin, and what the app says about the others"""
        text = self.api.delete_old(list(paths), **more)['text']
        return sorted(n.removeprefix('Kolm - Floor') for n in os.listdir(self.bin)), text[text.index(' stay') + 1:].split(': ', 1)[1].rstrip('.') if ': ' in text else ''

    def into(self, path, playlist='2'):
        name = os.path.basename(path)
        self.change("INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, updated_at) "
                    f"VALUES ('more {name}', '{playlist}', '{name}', 99, 0, 'x', 'x')")

    def out(self, path):
        self.change(f"DELETE FROM djmdSongPlaylist WHERE ContentID = '{os.path.basename(path)}'")


class WhatCanGo(Track):
    def test_next_to_an_aiff_everything_can_go(self):
        paths = [self.more('.mp3'), self.more('.flac', 'flac'), self.more('.wav', 'pcm_s16le'), self.more(' (Original Mix).mp3', sound=DULL), self.more(' (Original Mix).aiff', 'pcm_s16be')]
        self.look()
        sizes = {p: os.path.getsize(p) for p in paths}
        found = self.api.old_versions()
        self.assertEqual({f['old']: (f['stay'], f['size'], f['why'], f['track']) for f in found}, {p: (self.aiff, sizes[p], '', sorted([*paths, self.aiff])) for p in paths})
        self.assertEqual(self.delete(*paths, self.aiff), (sorted(os.path.basename(p).removeprefix('Kolm - Floor') for p in paths), AGAIN))
        self.assertTrue(os.path.isfile(self.aiff))

    def test_only_the_best_mp3_stays_without_a_lossless_one(self):
        os.remove(self.aiff)
        best, *others = self.more('.mp3', 'libmp3lame', '1'), self.more(' (Original Mix).mp3', cues=0), self.more('.m4a', 'aac', kbps=256)
        self.look()
        self.assertEqual({f['stay'] for f in self.api.old_versions()}, {best})
        self.delete(best, *others)
        self.assertEqual([os.path.isfile(p) for p in (best, *others)], [True, False, False])

    def test_next_to_a_flac_only_a_fake_can_go(self):
        os.remove(self.aiff)
        flac = self.more('.flac', 'flac', '1')
        rest = [self.more('.mp3'), self.more('.wav', 'pcm_s16le'), self.more(' (Original Mix).flac', 'flac')]
        fake, low = self.more(' (Original Mix).mp3', sound=DULL), self.more(' (Original).mp3', kbps=192)
        self.look()
        self.assertEqual(self.olds(), {os.path.basename(p).removeprefix('Kolm - Floor'): '' for p in (fake, low)})
        self.delete(flac, *rest, fake, low)
        self.assertEqual([os.path.isfile(p) for p in (flac, *rest, fake, low)], [True] * 4 + [False] * 2)

    def test_a_flac_in_no_playlist_is_still_better_than_an_mp3(self):
        os.remove(self.aiff)
        mp3, flac, second = self.more('.mp3', 'libmp3lame', '1'), self.more('.flac', 'flac'), self.more(' (Original Mix).mp3')
        self.look()
        self.assertEqual((self.olds(), self.delete(mp3, flac, second)), ({}, ([], AGAIN)))

    def test_nothing_goes_without_a_good_one(self):
        os.remove(self.aiff)
        paths = [self.more('.mp3', 'libmp3lame', '1', sound=DULL), self.more('.flac', 'flac', sound=DULL), self.more(' (Original Mix).mp3', kbps=192)]
        self.look()
        self.assertEqual((self.olds(), self.delete(*paths)), ({}, ([], AGAIN)))

    def test_one_that_can_not_be_read_stays(self):
        """Nobody can tell what it was."""
        mp3 = self.more('.mp3')
        self.look()
        with open(mp3, 'wb') as f:
            f.write(b'nothing that anybody can hear')
        self.assertEqual((self.olds(), self.delete(mp3)), ({}, ([], AGAIN)))

    def test_one_that_the_app_made_and_nobody_has_read_yet(self):
        """It's shown right away, as what it should be. But it only goes after it was read."""
        made = encode(os.path.join(self.music, 'Made.mp3'), 'libmp3lame', NOISE, 320)
        self.api._memory().keep(self.aiff, '.mp3', made)
        self.look()
        read, real = [], q.analyze
        with mock.patch.object(q, 'analyze', lambda path: read.append(path) or real(path)):
            self.assertEqual(([(f['old'], f['why']) for f in self.api.old_versions()], read), ([(made, '')], []))
            self.assertEqual(self.delete(made)[0], ['Made.mp3'])
        self.assertIn(made, read)

    def test_an_aiff_with_less_in_it(self):
        """Each of them has more of one thing than the AIFF. Also a fake, because the check can be wrong."""
        for name, more, why in (('rate', dict(sr=96000), 'It has 96 kHz, and the AIFF only 44.1'), ('bits', dict(flac='s32'), 'It has 24 bits, and the AIFF only 16')):
            with self.subTest(name):
                flac = self.more(f' ({name}) (Original Mix).flac', 'flac', **more)
                os.replace(flac, flac := os.path.join(self.music, 'Kolm - Floor.flac'))
                self.change(f"DELETE FROM djmdContent WHERE ID LIKE '%({name})%'")
                db = library.connect(self.library)
                library.track(db, name, flac)
                db.commit()
                db.close()
                self.look()
                self.assertEqual((self.olds(), self.delete(flac, cues=True, doubt=True)), ({'.flac': why}, ([], why)))
                self.change(f"DELETE FROM djmdContent WHERE ID = '{name}'")
                os.remove(flac)
        fake = self.more('.flac', 'flac', sound=DULL, flac='s32')
        self.look()
        self.assertEqual((self.olds(), self.delete(fake, cues=True, doubt=True)), ({'.flac': why}, ([], why)))

    def test_a_fake_flac_with_as_much_as_the_aiff(self):
        fake = self.more('.flac', 'flac', sound=DULL)
        self.look()
        self.assertEqual(self.delete(fake), (['.flac'], ''))

    def test_an_aiff_with_fewer_channels(self):
        encode(self.aiff, 'pcm_s16be', NOISE, layout='mono')
        flac = self.more('.flac', 'flac')
        self.look()
        self.assertEqual((self.olds(), self.delete(flac)[0]), ({'.flac': 'It has more channels than the AIFF'}, []))


class OneStays(Track):
    def test_two_good_ones_in_no_playlist(self):
        """Each would be a reason to delete the other, and none of them is the one that stays."""
        self.out(self.aiff)
        twin = self.more(' (Original Mix).aiff', 'pcm_s16be')
        self.look()
        self.assertEqual((list(self.olds().values()), self.delete(self.aiff, twin)[0]), (['The better one is in no playlist'], []))

    def test_twice_and_with_both_buttons(self):
        twin, mp3 = self.more(' (Original Mix).aiff', 'pcm_s16be'), self.more('.mp3')
        self.look()
        every = [self.aiff, twin, mp3]
        for more in ({}, {}, dict(cues=True, doubt=True), {}):
            self.delete(*every, *reversed(every), **more)
            self.assertEqual([os.path.isfile(p) for p in every], [True, False, False])
        self.look()
        self.assertEqual((self.olds(), self.order('1')[-1]), ({}, 'Kolm - Floor.aiff'))

    def test_what_stays_is_chosen_before_anything_goes(self):
        """The playlist has the other one by now, so the first button stays with its choice, and the second chooses again."""
        twin, mp3 = self.more(' (Original Mix).aiff', 'pcm_s16be'), self.more('.mp3')
        self.look()

        def swap():
            self.out(self.aiff)
            self.into(twin)
        self.meanwhile['Kolm - Floor.mp3'] = swap
        self.assertEqual(self.delete(mp3, twin), (['.mp3'], "It's in a playlist"))
        self.assertEqual(self.delete(twin, self.aiff), (['.aiff', '.mp3'], AGAIN))
        self.assertTrue(os.path.isfile(twin))

    def after_the_first(self, what, why):
        """Two can go, and this happens to the one that stays between them."""
        first, second = self.more('.mp3'), self.more(' (Original Mix).mp3')
        self.look()
        self.assertEqual(self.olds(), {'.mp3': '', ' (Original Mix).mp3': ''})
        self.meanwhile['Kolm - Floor.mp3'] = what
        self.assertEqual(self.delete(first, second), (['.mp3'], why))
        self.assertTrue(os.path.isfile(second))

    def test_it_is_gone_after_the_first(self):
        self.after_the_first(lambda: os.remove(self.aiff), 'The better one is gone')

    def test_it_is_damaged_after_the_first(self):
        self.after_the_first(lambda: os.truncate(self.aiff, 1000), 'The better one changed just now')

    def test_it_is_another_one_after_the_first(self):
        self.after_the_first(lambda: encode(self.aiff, 'pcm_s16be', NOISE[:, ::-1].copy()), 'The better one changed just now')

    def test_it_left_its_playlist_after_the_first(self):
        self.after_the_first(lambda: self.out(self.aiff), 'The better one is in no playlist')

    def test_it_is_a_link_to_the_old_one_after_the_first(self):
        def link():
            os.remove(self.aiff)
            os.link(os.path.join(self.music, 'Kolm - Floor (Original Mix).mp3'), self.aiff)
        self.after_the_first(link, "It's the same file as the better one")

    def while_it_reads(self, what, why):
        """The last look is right before the file goes, after everything that takes long."""
        mp3 = self.more('.mp3')
        self.look()
        handed = self.api._files.handed
        with mock.patch.object(self.api._files, 'handed', lambda *more: (handed(*more), what(mp3))[0]):
            self.assertEqual(self.delete(mp3), ([], why))

    def test_it_is_gone_while_it_reads(self):
        self.while_it_reads(lambda _: os.remove(self.aiff), 'The better one is gone')

    def test_a_playlist_gets_the_old_one_while_it_reads(self):
        self.while_it_reads(self.into, "It's in a playlist")

    def test_the_old_one_changes_while_it_reads(self):
        self.while_it_reads(lambda mp3: os.utime(mp3, (1, 1)), 'It changed since DJ Helper compared it')

    def test_cues_come_while_it_reads(self):
        self.while_it_reads(lambda _: self.cues('Kolm - Floor.mp3', 1), 'It has more cues')

    def test_the_library_can_not_be_read_anymore(self):
        real = rekordbox.read
        with mock.patch.object(rekordbox, 'read', side_effect=[real(self.library), RuntimeError("can't read it")]):
            mp3 = self.more('.mp3')
            with mock.patch.object(rekordbox, 'read', real):
                self.look()
            self.assertEqual(self.delete(mp3), ([], "can't read it"))


class WhatStaysIsRead(Track):
    """Before each one that goes, whatever the app remembers about it."""

    def setUp(self):
        super().setUp()
        self.mp3 = self.more('.mp3')
        self.look()
        self.assertEqual(self.olds(), {'.mp3': ''})

    def test_it_is_gone(self):
        os.remove(self.aiff)
        self.assertEqual(self.delete(self.mp3), ([], AGAIN))

    def test_it_left_its_playlist(self):
        self.out(self.aiff)
        self.assertEqual(self.delete(self.mp3), ([], 'The better one is in no playlist'))

    def test_it_is_only_in_an_imported_copy(self):
        """Which goes away after the gig."""
        self.out(self.aiff)
        copy = dict(playlist='1', name='Friday', kind='CDJ-2000', folder='Friday (CDJ-2000)', when=1, deleted=False, asks=False, music=True, files={}, plan={})
        files.write(settings.beside('copies.json'), json.dumps(dict(copies=[copy])))
        folder = os.path.join(self.home, 'Friday (CDJ-2000)')
        os.makedirs(folder)
        with open(os.path.join(folder, 'Friday (CDJ-2000).m3u8'), 'w', encoding='utf-8', newline='') as f:
            f.write(f'#EXTM3U\r\n{self.aiff}\r\n')
        self.change("INSERT INTO djmdPlaylist (ID, Name, ParentID, Attribute, Seq, created_at, updated_at) VALUES ('7', 'Friday (CDJ-2000)', 'root', 0, 9, 'x', 'x')")
        self.into(self.aiff, '7')
        self.assertEqual(self.delete(self.mp3), ([], 'The better one is in no playlist'))

    def test_it_is_another_recording_now(self):
        encode(self.aiff, 'pcm_s16be', NOISE[:, ::-1].copy())
        self.other = True
        self.assertEqual(self.delete(self.mp3), ([], AGAIN))

    def test_it_is_a_fake_now(self):
        encode(self.aiff, 'pcm_s16be', DULL)
        self.assertEqual(self.delete(self.mp3), ([], AGAIN))

    def reads(self, **more):
        """Something is wrong with it that nobody saw, and its size and date are the same. checked.json doesn't know that."""
        real = q.analyze
        return mock.patch.object(q, 'analyze', lambda path: {**real(path), **(more if path == self.aiff else {})})

    def test_it_is_not_good_when_it_is_read_again(self):
        for more in (dict(verdict=q.FAKE), dict(verdict=q.ERROR), dict(stops=3), dict(claims='WAV lossless')):
            with self.subTest(more), self.reads(**more):
                self.assertEqual(self.delete(self.mp3), ([], "The better one isn't good enough"))

    def test_it_has_less_in_it_when_it_is_read_again(self):
        flac = self.more('.flac', 'flac')
        self.look()
        with self.reads(rate=22050):
            self.assertEqual(self.delete(flac), ([], 'It has 44.1 kHz, and the AIFF only 22.05'))

    def test_not_all_of_it_can_be_heard(self):
        for seconds in (0, 3.9, 6.1):
            with self.subTest(seconds), mock.patch.object(self.api, '_hears', lambda path: seconds):
                self.assertEqual(self.delete(self.mp3), ([], "The better one can't be read to the end"))
        with self.reads(seconds=0):
            self.assertEqual(self.delete(self.mp3), ([], "The better one can't be read to the end"))
        self.assertEqual((round(self.api._hears(self.aiff)), self.api._hears(os.path.join(self.tmp, 'no.aiff'))), (5, 0))

    def test_it_has_another_length(self):
        """Five places can sound the same in a shorter edit."""
        for seconds in (1.9, 8.1):
            with self.subTest(seconds), self.reads(seconds=seconds), mock.patch.object(self.api, '_hears', lambda path: seconds):
                self.assertEqual(self.delete(self.mp3), ([], OTHER))


class NotRead(Track):
    """Floor.mp3 is in Friday, and took the place of a second MP3 320 in Saturday. Whether that one can go depends on a file that nobody has read yet."""

    def setUp(self):
        super().setUp()
        os.remove(self.aiff)
        self.mp3, self.second = self.more('.mp3', 'libmp3lame', '1'), self.more(' (Original Mix).mp3', 'libmp3lame', '2')
        self.api.library()
        self.api._swap(self.second, self.api._checked.result(self.mp3), 'Same')

    def forget(self):
        """Like after an update of the app. Only the list is read again."""
        os.remove(settings.beside('checked.json'))
        self.reopened()

    def small(self, name, sound=NOISE):
        """The MP3 was made from this one in an older version."""
        flac = self.more(name, 'flac', sound=sound)
        self.api._memory().keep(flac, '.mp3', self.mp3)
        self.api._remember(flac, self.mp3)
        self.look()
        self.api._checked.save()
        self.forget()
        return flac

    def test_a_good_flac(self):
        fake = self.more(' (Original).mp3', 'libmp3lame', '2', sound=DULL)
        self.api.library()
        self.api._swap(fake, self.api._checked.result(self.mp3), 'Replaced')
        self.small('.flac')
        self.assertEqual(self.olds(), {}, 'nothing at all before it was read')
        self.assertEqual(self.delete(self.second), ([], AGAIN))
        self.look()
        self.assertEqual((self.olds(), self.delete(self.second)), ({' (Original).mp3': 'The better one is in no playlist'}, ([], AGAIN)))

    def test_a_fake_flac(self):
        """The button reads it, and it isn't better than the MP3."""
        self.small('.flac', DULL)
        self.assertEqual(self.olds(), {})
        self.assertEqual(self.delete(self.second)[0], [' (Original Mix).mp3'])

    def test_one_that_was_damaged_all_along(self):
        """It was tried, so nobody waits for it."""
        fake, flac = self.more(' (Original).mp3', sound=DULL), self.more('.flac', 'flac')
        with open(flac, 'wb') as f:
            f.write(b'nothing that anybody can hear')
        self.api._memory().keep(flac, '.mp3', self.mp3)
        self.api._remember(flac, self.mp3)
        self.look()
        self.assertEqual(self.olds(), {' (Original).mp3': ''})
        self.assertEqual(self.delete(self.second, fake), ([' (Original).mp3'], AGAIN))

    def test_one_that_nobody_can_read(self):
        """It may be a good one, so the second MP3 320 stays. A fake can go all the same."""
        flac, fake = self.more('.flac', 'flac'), self.more(' (Original).mp3', sound=DULL)
        self.api.library()
        self.api._swap(flac, self.api._checked.result(self.mp3), 'Same')
        self.look()
        with open(flac, 'wb') as f:
            f.write(b'nothing that anybody can hear')
        self.forget()
        self.look()
        self.assertEqual(self.olds(), {' (Original).mp3': ''})
        self.assertEqual(self.delete(self.second, fake, flac), ([' (Original).mp3'], AGAIN))

    def test_one_that_nobody_has_compared(self):
        self.look()
        self.assertEqual(self.olds(), {' (Original Mix).mp3': ''})
        self.more(' (Extended Mix).flac', 'flac')
        self.api.library()
        self.assertEqual((self.olds(), self.delete(self.second)), ({}, ([], AGAIN)))
        self.other = True
        self.look()
        self.assertEqual(self.olds(), {' (Original Mix).mp3': ''}, 'it is another track')

    def test_one_in_a_copy(self):
        """It can't be the one that stays, but there is a lossless one."""
        name = 'Friday (CDJ-2000 lossless)'
        folder = os.path.join(self.home, name)
        os.makedirs(folder)
        encode(os.path.join(folder, 'Floor.aiff'), 'pcm_s16be', NOISE)
        copy = dict(playlist='1', name='Friday', kind='CDJ-2000 lossless', folder=name, when=1, deleted=False, asks=False, music=True, files={'Floor.aiff': [self.mp3, *files.stamp(self.mp3)]}, plan={})
        files.write(settings.beside('copies.json'), json.dumps(dict(copies=[copy])))
        with open(os.path.join(folder, name + '.m3u8'), 'w', encoding='utf-8') as f:
            f.write('#EXTM3U\n')
        self.look()
        with mock.patch.object(self.api._copies(), 'originals', lambda: set()):
            self.assertEqual((self.olds(), self.delete(self.second)), ({}, ([], AGAIN)))


class Changed(Track):
    """Dusk.mp3 is a fake that became Dusk.aiff. Then one of the two is overwritten with another recording, and the library is looked at again."""
    swapped = 'The better one changed since DJ Helper compared it'

    def setUp(self):
        super().setUp()
        self.fake = self.add('Wren - Dusk.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.found = encode(os.path.join(self.home, 'Wren - Dusk.aiff'), 'pcm_s16be', NOISE)
        self.api.library()

    def upgrade(self, doubt=''):
        self.new = self.api._swap(self.fake, self.api._checked.result(self.found), 'Replaced', doubt)

    def stays(self, why):
        self.assertEqual([(f['old'], f['why']) for f in self.api.old_versions()], [(self.fake, why)])
        was = content(self.fake)
        for more in ({}, dict(cues=True, doubt=True)):
            self.assertEqual(self.delete(self.fake, **more), ([], why))
        self.assertEqual(content(self.fake), was)

    def test_the_old_one(self):
        for doubt in ('', 'May be another version'):
            with self.subTest(doubt):
                self.upgrade(doubt)
                self.look()
                encode(self.fake, 'libmp3lame', DULL[:, ::-1].copy(), 320)
                self.other = True
                self.look()
                self.look()
                self.assertIn(('other', 'sound'), self.api._files._heard().values())
                self.stays(CHANGED)
                self.api.undo(self.new, None)
                self.found, self.other = os.path.join(self.home, os.path.basename(self.new)), False

    def test_the_old_one_was_compared_with_another_track(self):
        self.upgrade()
        self.look()
        encode(self.fake, 'libmp3lame', DULL[:, ::-1].copy(), 320)
        another = self.add('Wren - Dawn.mp3', 'libmp3lame', '2', kbps=320)
        a, b = sorted((self.fake, another), key=os.path.normcase)
        files.write(settings.beside('versions.json'), json.dumps({'|'.join(map(os.path.normcase, (a, b))): [files.stamp(a), files.stamp(b), 'same', 'other']}))
        self.api.library()
        self.stays(CHANGED)

    def test_only_the_old_one_of_several(self):
        self.upgrade()
        self.look()
        third = self.add('Wren - Dusk (Original Mix).mp3', 'libmp3lame', kbps=320)
        self.look()
        encode(self.fake, 'libmp3lame', DULL[:, ::-1].copy(), 320)
        self.api.library()
        self.assertEqual({f['old']: f['why'] for f in self.api.old_versions()}, {self.fake: CHANGED, third: ''})
        self.assertEqual(self.delete(self.fake, third, doubt=True), (['Wren - Dusk (Original Mix).mp3'], CHANGED))

    def test_the_new_one(self):
        """The upgrade is the only reason why the two belong together, and nobody compares them again."""
        self.upgrade('May be another version')
        encode(self.new, 'pcm_s16be', NOISE[:, ::-1].copy())
        self.other = True
        self.look()
        self.stays(self.swapped)

    def test_an_upgrade_from_an_older_version(self):
        """It didn't write down what the new file was like, but the memory of what was found may know it."""
        self.upgrade('May be another version')
        del self.api._list.changes[self.new][0]['now']
        self.other = True
        self.look()
        self.stays(self.swapped)
        self.api._memory().keep(self.fake, 'found', self.new)
        self.assertEqual(self.delete(self.fake, doubt=True), (['Wren - Dusk.mp3'], ''))

    def test_a_converted_one(self):
        """Only one that was overwritten is compared again. An older version didn't write down what the new file was like, but the memory knows it."""
        for name, older in (('Dawn', False), ('Noon', True)):
            with self.subTest(older=older):
                flac = self.add(f'Wren - {name}.flac', 'flac', '1')
                self.api.library()
                aiff = encode(os.path.join(self.home, f'Wren - {name}.aiff'), 'pcm_s16be', NOISE)
                self.api._memory().keep(flac, '.aiff', aiff)
                new = self.api._swap(flac, self.api._checked.result(aiff), 'Converted')
                if older:
                    del self.api._list.changes[new][0]['now']
                self.other = False
                with mock.patch.object(self.api, '_same', side_effect=AssertionError('compared for nothing')):
                    self.look()
                why = lambda: {f['old']: f['why'] for f in self.api.old_versions()}[flac]
                self.assertEqual(why(), '')
                encode(new, 'pcm_s16be', NOISE[:, ::-1].copy())
                self.other = True
                self.look()
                self.assertEqual(why(), self.swapped)
                self.assertFalse([t for t in self.api.versions()['tracks'] if flac in t], 'an upgrade would take it for the same track')
                self.assertEqual(self.delete(flac, cues=True, doubt=True), ([], self.swapped))

    def test_until_it_was_compared(self):
        """An upgrade that works keeps the app from comparing, and a full disk makes it skip the two. Only when nobody changed a file, they are the same track all the same."""
        busy = lambda: mock.patch.object(self.api, '_getting', lambda: 'upgrading')
        full = lambda: mock.patch.object(versions, 'shutil', mock.Mock(copyfile=mock.Mock(side_effect=OSError)))
        for i, (how, changed, waits) in enumerate((how, changed, waits) for how in ('Converted', 'Replaced', 'Same') for changed in ('', 'older', 'new', 'old') for waits in (busy, full)):
            with self.subTest(how=how, changed=changed, skipped=waits is full):
                flac = self.add(f'Wren - Dawn{i}.flac', 'flac', '1')
                self.api.library()
                new = self.api._swap(flac, self.api._checked.result(encode(os.path.join(self.home, f'Wren - Dawn{i}.aiff'), 'pcm_s16be', NOISE)), how)
                if changed == 'older':
                    del self.api._list.changes[new][0]['now']
                elif changed:
                    encode(*((new, 'pcm_s16be') if changed == 'new' else (flac, 'flac')), NOISE[:, ::-1].copy())
                self.api._files.skip.clear()
                with waits():
                    self.api.library()
                    self.api.versions()
                    shown = self.api.versions()     # Same file everywhere and the rows come from its tracks
                    self.assertEqual(shown['working'], waits is busy and (how != 'Converted' or bool(changed)))
                    self.assertEqual([sorted(t) for t in shown['tracks'] if flac in t], [] if changed in ('new', 'old') else [sorted((flac, new))])
                    why = {f['old']: f['why'] for f in self.api.old_versions()}[flac]
                self.assertEqual(why, dict(new=self.swapped, old=CHANGED).get(changed, ''))
                self.assertNotIn(frozenset(map(os.path.normcase, (flac, new))), self.api._files._heard())
                os.remove(flac)                 # or the next one would wait for it too

    def test_overwritten_after_an_older_version(self):
        """It wrote no now. What was found, converted or compared tells all the same that the file is another one. Without any of that, nobody can tell."""
        for i, (how, known) in enumerate((('Converted', '.aiff'), ('Replaced', 'found'), ('Same', 'sound'), ('Replaced', ''))):
            for changed in (True, False):
                with self.subTest(how=how, known=known, changed=changed):
                    flac = self.add(f'Wren - Noon{i}{changed}.flac', 'flac', '1')
                    self.api.library()
                    new = self.api._swap(flac, self.api._checked.result(encode(os.path.join(self.home, f'Wren - Noon{i}{changed}.aiff'), 'pcm_s16be', NOISE)), how)
                    del self.api._list.changes[new][0]['now']
                    if known == 'sound':
                        self.look()
                    elif known:
                        self.api._memory().keep(flac, known, new)
                    if changed:
                        encode(new, 'pcm_s16be', NOISE[:, ::-1].copy())
                    with mock.patch.object(self.api, '_getting', lambda: 'upgrading'):      # so nothing is compared
                        self.api.library()
                        tracks = [t for t in self.api.versions()['tracks'] if flac in t]
                    self.assertEqual(tracks != [], not changed or not known)
                    os.remove(flac)

    def test_nobody_changed_anything(self):
        self.upgrade('May be another version')
        self.other = True
        self.look()
        self.assertEqual(self.delete(self.fake), ([], OTHER))
        self.assertEqual(self.delete(self.fake, doubt=True), (['Wren - Dusk.mp3'], ''))


class Restored(Track):
    """The owner said by mistake that a FLAC is the same track as the AIFF. It was deleted, and is back."""

    def setUp(self):
        super().setUp()
        self.other = True
        self.out(self.fake)                     # it would ask something
        self.flac = self.more('.flac', 'flac', sound=NOISE[:, ::-1].copy())
        self.look()
        self.pair = self.api.versions()['asks'][0]['pair']
        self.api.same_track(self.pair, 'same')

    def back(self, undo):
        self.assertEqual(self.delete(self.flac, cues=True, doubt=True)[0], ['.flac'])
        self.reopened()
        self.assertNotIn(self.flac, [r['path'] for r in self.api._list.results])
        shutil.move(os.path.join(self.bin, 'Kolm - Floor.flac'), self.flac)
        self.look()
        self.assertIn(self.flac, [r['path'] for r in self.api._list.results], 'like any other, although it is in no playlist')
        if undo:
            self.api.same_track(self.pair, '')
        self.into(self.flac)
        self.look()

    def own_aiff(self):
        """Saturday has an AIFF with the sound of the FLAC, and Friday still has its own."""
        new = self.order('2')[-1]
        self.assertNotEqual(new, 'Kolm - Floor.aiff')
        self.assertTrue(new.endswith('.aiff'), new)
        self.assertEqual(self.order('1')[-1], 'Kolm - Floor.aiff')
        self.assertEqual([c['old'] for c in self.api._list.changes[os.path.join(self.music, new)]], [self.flac])

    def test_convert(self):
        for undo in (False, True):
            with self.subTest(undo):
                self.back(undo)
                self.assertEqual(self.api.same_everywhere([[self.flac, []]], '2'), '')
                self.own_aiff()
                self.undone()

    def undone(self):
        """As it was, for the next one."""
        self.api.undo(os.path.join(self.music, self.order('2')[-1]), None)
        self.out(self.flac)
        self.look()
        self.api.same_track(self.pair, 'same')

    def test_a_gig(self):
        for undo in (False, True):
            with self.subTest(undo):
                self.back(undo)
                self.assertEqual(self.ready('2', into='here')['state'], 'done')
                self.own_aiff()
                self.undone()

    def test_after_aiff_everywhere(self):
        """The AIFF took its place in Saturday then, but wasn't made from it. Undo only takes back Same track."""
        self.into(self.flac)
        self.api.library()
        self.assertEqual(self.api.same_everywhere([[self.aiff, [self.flac]]], '2'), '')
        self.assertEqual(self.order('2')[-1], 'Kolm - Floor.aiff')
        self.assertIsNone(self.api._converted_before(self.flac, '', '.aiff'))
        self.assertEqual(self.api._made_from(self.flac, '.aiff'), [])
        self.out(self.aiff)
        self.into(self.aiff, '1')
        self.look()
        self.back(True)
        self.assertEqual(self.api.same_everywhere([[self.flac, []]], '2'), '')
        self.own_aiff()

    def test_it_is_gone_another_time(self):
        """That it was deleted once says nothing about it anymore."""
        self.back(True)
        self.out(self.flac)
        os.remove(self.flac)
        self.reopened()
        self.assertEqual(self.api._list.rows[self.flac]['verdict'], q.MISSING)


class TheOldOne(Track):
    """Each reason for a file that was never upgraded, on the right and when the button is pressed."""

    def setUp(self):
        super().setUp()
        self.mp3 = self.more('.mp3')
        self.look()

    def stays(self, why):
        was = content(self.mp3)
        self.assertEqual((self.olds(), self.delete(self.mp3, cues=True, doubt=True)), ({'.mp3': why}, ([], why)))
        self.assertEqual(content(self.mp3), was)

    def test_a_playlist_has_it(self):
        self.into(self.mp3)
        self.stays("It's in a playlist")

    def test_a_playlist_has_it_by_another_way(self):
        """Another path leads to the same file, like a drive letter for a folder."""
        os.link(self.mp3, other := os.path.join(self.tmp, 'Other way.mp3'))
        db = library.connect(self.library)
        library.track(db, 'way', other, '2')
        db.commit()
        db.close()
        self.stays("It's in a playlist")

    def test_both_paths_lead_to_the_same_file(self):
        """Two spellings that Windows takes for one, and a link."""
        os.remove(self.mp3)
        os.link(self.aiff, twin := os.path.join(self.music, 'Kolm - Floor (Original Mix).aiff'))
        db = library.connect(self.library)
        library.track(db, 'twin', twin)
        db.commit()
        db.close()
        self.look()
        self.assertEqual(self.delete(twin, self.aiff, twin.upper(), cues=True, doubt=True)[0], [])
        self.assertTrue(os.path.isfile(twin) and os.path.isfile(self.aiff))

    def test_what_the_owner_kept_is_not_offered_while_a_playlist_has_it(self):
        self.into(self.mp3)
        for why in (run.KEPT, run.KEPT_BOTH, run.SET):
            with self.subTest(why):
                self.api._rest(self.mp3, why)
                self.assertEqual((self.olds(), self.delete(self.mp3, cues=True, doubt=True)), ({}, ([], AGAIN)))
        self.out(self.mp3)
        self.assertEqual((self.olds(), self.delete(self.mp3)[0]), ({'.mp3': ''}, ['.mp3']))

    def test_it_waits_to_go_into_a_playlist(self):
        entry = dict(path='x', playlist='2', have=self.mp3, old='', into='', library=self.library, folder=None, file=self.mp3, stamp=files.stamp(self.mp3), version=dict(path='x', name='Floor'))
        files.save(settings.beside('waiting.json'), one=entry)
        self.stays('It waits to go into a playlist')
        files.save(settings.beside('waiting.json'), one=None)
        self.api._adding._all = {('x', '2'): {**entry, 'state': 'waiting'}}
        self.stays('It waits to go into a playlist')
        self.api._adding._all['x', '2']['state'] = 'failed'
        self.assertEqual(self.olds(), {'.mp3': ''})

    def test_nobody_knows_what_waits(self):
        real = files.read
        with mock.patch.object(files, 'read', lambda path: real(path) if 'waiting' not in path else (_ for _ in ()).throw(OSError(13, 'Permission denied'))):
            said = self.api.old_versions()
            self.assertEqual(self.api.delete_old([self.mp3]), dict(rows=[], text=said))
        self.assertEqual(said, "DJ Helper can't read which tracks are waiting: Permission denied")

    def test_a_question_is_about_it(self):
        gig = run.Run(self.api, dict(id='1', name=''), [], dict(sound='upgrade', player='', into='here'))
        for where in ('path', 'r', 'new', 'olds', 'mine'):
            r = {'path': self.mp3}
            t = mock.Mock(ask='new', path='x', r={'path': 'x'}, new=None, olds=[], mine=None)
            setattr(t, where, {'path': self.mp3, 'olds': [r], 'mine': [self.mp3]}.get(where, r))
            gig._tracks, gig.state, self.api._gig = {'x': t}, 'almost', gig
            with self.subTest(where):
                self.stays('You still have to answer a question about it')
        t.ask = ''
        self.assertEqual(self.olds(), {'.mp3': ''})

    def test_it_changed(self):
        os.utime(self.mp3, (1, 1))
        self.assertEqual((self.olds(), self.delete(self.mp3, cues=True, doubt=True)), ({}, ([], AGAIN)))
        self.look()
        self.assertEqual(self.olds(), {'.mp3': ''}, 'it was compared again')

    def test_another_program_uses_it(self):
        with open(self.mp3, 'rb'):
            self.stays('Another program uses it')

    def test_a_drive_without_a_bin(self):
        self.held = False
        self.stays('Its drive has no Recycle Bin')

    def test_not_while_the_library_is_checked(self):
        self.api._list.state = 'scanning'
        self.assertEqual((self.api.old_versions(), self.api.delete_old([self.mp3])['rows'], os.path.isfile(self.mp3)), ([], [], True))

    def test_one_of_a_copy_goes_with_the_copy(self):
        folder = os.path.join(self.home, 'Friday (CDJ-2000)')
        os.makedirs(folder)
        small = encode(os.path.join(folder, 'Small.mp3'), 'libmp3lame', NOISE, 320)
        copy = dict(playlist='1', name='Friday', kind='CDJ-2000', folder='Friday (CDJ-2000)', when=1, deleted=False, asks=False, music=True, files={'Small.mp3': [self.aiff, *files.stamp(self.aiff)]}, plan={})
        files.write(settings.beside('copies.json'), json.dumps(dict(copies=[copy])))
        with open(os.path.join(folder, 'Friday (CDJ-2000).m3u8'), 'w', encoding='utf-8') as f:
            f.write('#EXTM3U\n')
        self.look()
        self.assertIn(small, [p for t in self.api.versions()['tracks'] for p in t])
        self.assertEqual((self.olds(), self.delete(small)), ({'.mp3': ''}, ([], AGAIN)))
        self.assertTrue(os.path.isfile(small))


class OnlyItsOwnButton(Track):
    def test_more_cues_than_the_one_that_stays(self):
        self.cues('Kolm - Floor.aiff', 2)
        two, three = self.more('.mp3', cues=2), self.more(' (Original Mix).mp3', cues=3)
        self.look()
        self.assertEqual({f['old']: (f['cues'], f['more']) for f in self.api.old_versions()}, {two: (2, False), three: (3, True)})
        self.assertEqual(self.delete(two, three), (['.mp3'], 'It has more cues'))
        self.assertEqual(self.delete(three, cues=True)[0], [' (Original Mix).mp3', '.mp3'])

    def test_that_button_only_counts_for_one_track(self):
        three = self.more('.mp3', cues=3)
        another, fake = self.add('Wren - Dusk.aiff', 'pcm_s16be', '1'), self.add('Wren - Dusk.mp3', 'libmp3lame', sound=DULL, kbps=320)
        self.look()
        self.assertEqual(self.delete(three, fake, cues=True, doubt=True), (['Wren - Dusk.mp3'], 'It has more cues'))
        self.assertTrue(os.path.isfile(another))

    def test_only_the_owner_said_that_it_is_the_same_track(self):
        self.other = True
        mp3 = self.more('.mp3')
        self.look()
        self.assertEqual(self.olds(), {})
        self.api.same_track(self.api.versions()['asks'][0]['pair'], 'same')
        said = "Only you said that it's the same track"
        self.assertEqual([(f['old'], f['doubt'], f['why']) for f in self.api.old_versions()], [(mp3, said, '')])
        self.assertEqual(self.delete(mp3, cues=True), ([], said))
        self.assertEqual(self.delete(mp3, doubt=True), (['.mp3'], ''))

    def test_the_sound_was_another_one_all_along(self):
        """In older versions an upgrade didn't always write down that only the owner wanted it."""
        fake = self.add('Wren - Dusk.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.api.library()
        self.api._swap(fake, self.api._checked.result(encode(os.path.join(self.home, 'Something else.aiff'), 'pcm_s16be', NOISE)), 'Replaced')
        self.assertEqual([f['doubt'] for f in self.api.old_versions()], [''])
        self.other = True
        self.assertEqual(self.delete(fake), ([], OTHER))
        self.assertEqual([f['doubt'] for f in self.api.old_versions()], [OTHER])
        self.assertEqual(self.delete(fake, doubt=True), (['Wren - Dusk.mp3'], ''))

    def test_the_upgrade_had_a_doubt_and_the_sound_is_the_same(self):
        """The two don't agree, so it isn't sure."""
        fake = self.add('Wren - Dusk.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.api.library()
        self.api._swap(fake, self.api._checked.result(encode(os.path.join(self.home, 'Dusk.aiff'), 'pcm_s16be', NOISE)), 'Replaced')
        new = next(f['stay'] for f in self.api.old_versions())
        self.assertTrue(self.api._files.same(fake, new))
        self.assertEqual([f['doubt'] for f in self.api.old_versions()], [''])
        self.api._list.changes[new][0]['doubt'] = 'May be another version'
        self.assertEqual([f['doubt'] for f in self.api.old_versions()], [OTHER])
        self.assertEqual(self.delete(fake), ([], OTHER))


class Afterwards(Track):
    def test_the_list(self):
        """The file had a row of its own, and the next check doesn't say that it's gone."""
        mp3 = self.more('.mp3')
        self.look()
        rows = self.api.delete_old([mp3])['rows']
        self.assertEqual([(r['path'], r['away']) for r in rows], [(mp3, True)])
        for _ in range(2):
            self.assertNotIn(mp3, [r['path'] for r in self.api._list.results])
            self.reopened()
        shutil.move(os.path.join(self.bin, 'Kolm - Floor.mp3'), mp3)
        self.look()
        self.assertEqual(self.olds(), {'.mp3': ''}, 'restored, so it belongs to the track again')

    def heard(self):
        """-> which pairs have an answer: names, sound and who said it"""
        return {tuple(sorted(os.path.basename(p).removeprefix('kolm - floor') for p in two)): e for two, e in self.api._files._heard().items()}

    def test_an_answer_counts_for_the_file_that_took_its_place(self):
        """Clean has the same sound as the MP3, so the app asked about the two, and never about Clean and the AIFF."""
        mp3, clean = self.more('.mp3'), self.more(' (Clean).mp3', 'libmp3lame', '2')
        self.look()
        for what in ('other', 'same'):
            with self.subTest(what):
                self.look()
                files.write(settings.beside('versions.json'), '{}')
                pair = lambda a, b, who: {'|'.join(sorted(map(os.path.normcase, (a, b)))): [*(files.stamp(p) for p in sorted((a, b), key=os.path.normcase)), 'same', who]}
                files.save(settings.beside('versions.json'), **pair(self.aiff, mp3, 'sound'), **pair(mp3, clean, what))
                self.assertEqual(self.delete(mp3)[0], ['.mp3'])
                self.assertEqual(self.heard(), {(' (clean).mp3', '.aiff'): ('same', what)})
                tracks, asks = (self.api.versions()[k] for k in ('tracks', 'asks'))
                self.assertEqual((asks, [sorted(t) for t in tracks]), ([], [sorted([clean, self.aiff])] if what == 'same' else []))
                shutil.move(os.path.join(self.bin, 'Kolm - Floor.mp3'), mp3)

    def test_which_answers_go_along(self):
        """a goes and b stays. An answer about b itself counts more, and without the same sound only the owner's word goes along."""
        a, b, c = self.more('.mp3'), self.aiff, self.more(' (Clean).mp3')
        pair = lambda x, y, *said: {'|'.join(sorted(map(os.path.normcase, (x, y)))): [*(files.stamp(p) for p in sorted((x, y), key=os.path.normcase)), *said]}
        for about, there, sure, now in ((('same', 'sound'), None, True, ('same', 'sound')), (('same', 'sound'), None, False, None), (('other', 'sound'), ('same', 'sound'), True, None),
                                        (('same', 'other'), None, False, ('other', 'other')), (('same', 'other'), ('other', 'sound'), True, ('other', 'other')), (('same', 'other'), ('same', 'same'), True, None)):
            with self.subTest(about=about, there=there, sure=sure):
                files.write(settings.beside('versions.json'), json.dumps({**pair(a, c, *about), **pair(a, b, 'same', 'sound'), **(pair(b, c, *there) if there else {})}))
                self.assertEqual(self.api._files.handed(a, b, sure), pair(b, c, *now) if now else {})

    def test_what_was_replaced_before_it_still_belongs_to_the_track(self):
        """A fake became a FLAC, and that one an AIFF. The FLAC goes first, and the fake only after that."""
        fake = self.add('Wren - Dusk.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        flac = self.add('Wren - Dusk (Extended).flac', 'flac')
        self.api.library()
        self.api._swap(fake, self.api._checked.result(flac), 'Replaced')
        self.api._swap(flac, self.api._checked.result(encode(os.path.join(self.home, 'Dusk.aiff'), 'pcm_s16be', NOISE)), 'Converted')
        aiff = next(p for p in self.order('1') if p == 'Dusk.aiff')
        self.assertEqual(self.delete(flac)[0], ['Wren - Dusk (Extended).flac'])
        self.look()
        self.assertEqual([(os.path.basename(f['stay']), f['old'], f['why']) for f in self.api.old_versions()], [(aiff, fake, '')])
        self.assertEqual(len(self.delete(fake)[0]), 2)

    def test_undo_of_what_is_still_there(self):
        self.assertRaises(NotThere, self.api._cue_count, 'nothing')
        fake = self.add('Wren - Dusk.mp3', 'libmp3lame', '1', sound=DULL, kbps=320)
        self.api.library()
        new = self.api._swap(fake, self.api._checked.result(encode(os.path.join(self.home, 'Dusk.aiff'), 'pcm_s16be', NOISE)), 'Replaced')
        row, = self.api.delete_old([fake])['rows']
        self.assertEqual((row['path'], row['undo']), (new, []))


if __name__ == '__main__':
    unittest.main()
