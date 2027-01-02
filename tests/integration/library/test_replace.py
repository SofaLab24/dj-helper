"""python -m unittest - a new track in the playlists of an old one: is it the same recording, and is the library always whole."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import av
import numpy as np

from check import realquality as q
from library import rekordbox, replace
from tests import sounds
from tests.pretend import library

SR = 44100
PROGRAMS = replace._programs


def music(seconds=45, seed=1):
    """Notes that change all the time, over a little noise."""
    rnd = np.random.default_rng(seed)
    t = np.arange(SR // 4) / SR
    notes = [np.sin(2 * np.pi * f * t) * np.exp(-t * 8) for f in rnd.uniform(80, 2000, seconds * 4)]
    return (np.concatenate(notes) * .4 + rnd.standard_normal(SR * seconds) * .02).astype('f4')


def write(path, sound, kbps=320):
    with av.open(path, 'w') as c:
        s = c.add_stream('mp3', rate=SR, layout='mono', bit_rate=kbps * 1000)
        for i in range(0, len(sound), 1152):
            frame = av.AudioFrame.from_ndarray(sound[None, i:i + 1152], 'fltp', 'mono')
            frame.sample_rate = SR
            c.mux(s.encode(frame))
        c.mux(s.encode(None))


class SameRecording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.old, cls.new, cls.sound = os.path.join(tmp.name, 'old.mp3'), os.path.join(tmp.name, 'new.mp3'), music()
        write(cls.old, cls.sound, 128)

    def shift(self, sound):
        write(self.new, sound)
        return replace.compare(self.old, self.new)

    def test_the_same(self):
        self.assertAlmostEqual(self.shift(self.sound), 0, delta=1)

    def test_quieter_and_upside_down(self):
        self.assertAlmostEqual(self.shift(self.sound * -.3), 0, delta=1)

    def test_starts_later(self):
        self.assertAlmostEqual(self.shift(np.concatenate([np.zeros(int(.35 * SR), 'f4'), self.sound])), 350, delta=1)

    def test_starts_earlier(self):
        self.assertAlmostEqual(self.shift(self.sound[2 * SR:]), -2000, delta=1)

    def test_the_old_one_stops_in_the_middle(self):
        write(self.new, self.sound)
        cut = os.path.join(os.path.dirname(self.old), 'cut.mp3')
        with open(self.old, 'rb') as f, open(cut, 'wb') as g:
            g.write(f.read(int(os.path.getsize(self.old) * .6)))
        self.assertAlmostEqual(q.analyze(cut)['stops'], 27, delta=.5)
        self.assertAlmostEqual(replace.compare(cut, self.new), 0, delta=1)

    def test_a_little_faster(self):
        at = np.arange(0, len(self.sound) - 1, 1.002)
        self.assertIsNone(self.shift(np.interp(at, np.arange(len(self.sound)), self.sound).astype('f4')))

    def test_another_track(self):
        self.assertIsNone(self.shift(music(seed=2)))

    def test_an_edit_that_only_begins_the_same(self):
        self.assertIsNone(self.shift(np.concatenate([self.sound[:25 * SR], self.sound[26 * SR:]])))

    def test_silence_in_the_middle_proves_nothing(self):
        gap = self.sound.copy()
        gap[13 * SR:24 * SR] = 0
        write(self.new, gap)
        self.assertAlmostEqual(replace.compare(self.new, self.new), 0, delta=1)
        gap[13 * SR:] = 0
        write(self.new, gap)
        self.assertIsNone(replace.compare(self.new, self.new), 'almost only silence')

    def test_a_few_mono_frames_in_a_stereo_mp3(self):
        mixed = os.path.join(os.path.dirname(self.old), 'mixed.mp3')
        whole = sounds.with_mono_bits(mixed, np.stack([self.sound, self.sound]))
        for old, new in ((whole, mixed), (mixed, whole)):
            self.assertAlmostEqual(replace.compare(old, new), 0, delta=1)
        write(self.new, music(seed=2))
        self.assertIsNone(replace.compare(mixed, self.new))
        self.assertIsNone(replace.compare(self.new, mixed))

    def test_too_short_to_be_sure(self):
        write(self.new, self.sound[:12 * SR])
        self.assertIsNone(replace.compare(self.new, self.new))

    def test_a_long_mix_is_only_compared_at_the_beginning(self):
        with mock.patch.object(replace, 'LONGEST', 40 * replace.RATE):
            self.assertLess(len(replace._sound(self.old)), 41 * replace.RATE)
            self.assertAlmostEqual(self.shift(self.sound), 0, delta=1)

    def test_not_audio(self):
        with open(self.new, 'wb') as f:
            f.write(b'nothing to hear' * 1000)
        with self.assertRaises((av.error.FFmpegError, ValueError, IndexError)):
            replace.compare(self.old, self.new)


class HowSure(unittest.TestCase):
    """The limits of the comparison, with sound that doesn't go through a file. In 110 seconds it compares five places, 10 seconds each."""
    PLACES = 11, 33, 55, 77, 99

    def setUp(self):
        self.sound, self.other = np.random.default_rng(1).uniform(-.5, .5, (2, 110 * replace.RATE)).astype('f4')

    def compare(self, old, new):
        with mock.patch.object(replace, '_sound', dict(old=old, new=new).get):
            return replace.compare('old', 'new')

    def part(self, start, seconds=10):
        return slice(int(start * replace.RATE), int((start + seconds) * replace.RATE))

    def test_something_else_mixed_in(self):
        self.assertEqual(self.compare(self.sound, self.sound + self.other * .8), 0)     # fits .77
        self.assertIsNone(self.compare(self.sound, self.sound + self.other * 1.05))     # fits .68

    def test_each_place_has_to_fit(self):
        for start in self.PLACES:
            new = self.sound.copy()
            new[self.part(start)] = self.other[self.part(start)]
            self.assertIsNone(self.compare(self.sound, new), start)

    def test_a_part_that_comes_a_little_later(self):
        for ms, result in ((4, 0), (6, None)):
            gap = np.zeros(replace.RATE * ms // 1000, 'f4')
            for new in (np.concatenate([self.sound[self.part(0, 70)], gap, self.sound[self.part(70, 40)]]),
                        np.concatenate([self.sound[self.part(0, 70)], self.sound[self.part(70, 40)][len(gap):]])):
                self.assertEqual(self.compare(self.sound, new), result, ms)

    def test_three_places_are_enough_and_two_are_not(self):
        for silent, result in ((self.PLACES[:2], 0), (self.PLACES[2:4], 0), (self.PLACES[:3], None), (self.PLACES[2:], None)):
            sound = self.sound.copy()
            for start in silent:
                sound[self.part(start)] = 0
            self.assertEqual(self.compare(sound, sound), result, silent)

    def test_what_counts_as_silence(self):
        for loud, result in ((.0028, 0), (.0032, None)):
            old, new = self.sound.copy(), self.sound.copy()
            old[self.part(33)], new[self.part(33)] = self.sound[self.part(33)] * loud * 2, self.other[self.part(33)] * loud * 2
            self.assertEqual(self.compare(old, new), result, loud)

    def test_a_place_that_the_new_one_does_not_have(self):
        """The third place is from 55 to 65, and it needs .2 seconds more on both sides."""
        self.assertEqual(self.compare(self.sound, self.sound[self.part(0, 65.3)]), 0, 'it ends earlier, and three places fit')
        self.assertIsNone(self.compare(self.sound, self.sound[self.part(0, 65.1)]), 'only two places')
        self.assertAlmostEqual(self.compare(self.sound, self.sound[self.part(54.7, 55.3)]), -54700, delta=1, msg='it begins later, and three places fit')
        self.assertIsNone(self.compare(self.sound, self.sound[self.part(54.9, 55.1)]), 'only two places')


class Changing(unittest.TestCase):
    """A library with two playlists. "New" is better than "Old", and rekordbox is closed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.music, self.home, self.copies = (os.path.join(tmp.name, n) for n in ('Mūsic', 'DJ Helper', 'Library copies'))
        self.library = os.path.join(tmp.name, 'master.db')
        self.old = library.sound(os.path.join(self.music, 'ŠOKIAI.wav'))
        self.new = library.sound(os.path.join(self.home, 'New Žąsis.wav'), 3, 3, 48000)
        self.running = {'explorer.exe'}
        for target, name, value in ((replace, '_programs', lambda: self.running), (replace, '_covered', {}), (replace, 'WAIT', .1),
                                    (replace, 'KEY', library.QUICK), (rekordbox, 'KEY', library.QUICK)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        db = library.make(self.library)
        library.track(db, '1', 'C:/first.mp3', 'A', 'B')
        library.track(db, '2', self.old.replace('\\', '/').replace('ŠOKIAI', 'Šokiai'), 'A', 'B', Title='Šokiai', ArtistID='7', Commnt='from a friend',
                      Rating=4, ColorID='3', KeyID='9', Analysed=105, AnalysisDataPath='/x.DAT', DJPlayCount=8, MasterDBID='55')
        library.track(db, '3', 'C:/last.mp3', 'B', 'A', 'C')
        db.commit()
        db.close()

    def change(self, *sql):
        """As if rekordbox did it."""
        db = library.connect(self.library)
        for s in sql:
            db.execute(s)
        db.commit()
        db.close()
        s = os.stat(self.library)
        os.utime(self.library, ns=(s.st_atime_ns, s.st_mtime_ns + 10 ** 9))      # rekordbox needs seconds. The clock of Windows can say the same time twice here

    def ask(self, sql):
        db = library.connect(self.library)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def everything(self):
        return {t: sorted(self.ask(f'SELECT * FROM {t}'), key=repr) for t in ('djmdContent', 'djmdSongPlaylist', 'djmdCue', 'djmdPlaylist', 'agentRegistry')}

    def order(self, playlist):
        return [(n, os.path.basename(p)) for n, p in self.ask(
            f"SELECT s.TrackNo, FolderPath FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID = ContentID WHERE PlaylistID = '{playlist}' ORDER BY s.TrackNo")]

    def put(self):
        where, added, self.places = replace.put(self.library, self.old, self.new, self.copies)
        return where, added

    def undo(self, where, added=True):
        return replace.take_back(self.library, where, self.places, added, self.home, self.copies)[0]

    def in_a_already(self):
        """The new track is the fourth one of A."""
        self.change(f"""INSERT INTO djmdContent (ID, FolderPath, created_at, updated_at) VALUES ('9', '{self.new.replace(chr(92), '/')}', 'x', 'x')""")
        db = library.connect(self.library)
        library.add(db, 'djmdSongPlaylist', ID='x', PlaylistID='A', ContentID='9', TrackNo=4)
        db.commit()
        db.close()

    def refused(self, error, text='', do=None):
        """Nothing is different after it."""
        before = self.everything()
        with self.assertRaisesRegex(error, text) as e:
            (do or self.put)()
        self.assertEqual(self.everything(), before)
        self.assertEqual((os.listdir(self.music), os.listdir(self.home)), (['ŠOKIAI.wav'], ['New Žąsis.wav']))
        return e.exception


class Playlists(Changing):
    def test_same_places_in_every_playlist(self):
        where, added = self.put()
        self.assertEqual((where, added), (os.path.join(self.music, 'New Žąsis.wav'), True))
        self.assertEqual(self.order('A'), [(1, 'first.mp3'), (2, 'New Žąsis.wav'), (3, 'last.mp3')])
        self.assertEqual(self.order('B'), [(1, 'first.mp3'), (2, 'New Žąsis.wav'), (3, 'last.mp3')])
        self.assertEqual(self.order('C'), [(1, 'last.mp3')])
        tracks = rekordbox.read(self.library)[0]
        self.assertIn(where, tracks)
        self.assertEqual((os.path.isfile(self.old), os.path.exists(self.new)), (True, False))

    def test_the_new_track(self):
        where, _ = self.put()
        got = self.ask("""SELECT Title, ArtistID, Commnt, Rating, ColorID, MasterDBID, KeyID, Analysed, AnalysisDataPath, DJPlayCount,
            FileNameL, FileType, BitDepth, SampleRate, BitRate, Length, FileSize, rb_file_id, FolderPath FROM djmdContent WHERE Title = 'Šokiai' AND ID != '2'""")
        self.assertEqual(got, [('Šokiai', '7', 'from a friend', 4, '3', '55', '0', 0, '', 0, 'New Žąsis.wav', 11, 24, 48000, 1152, 3,
                                os.path.getsize(where), str(os.stat(where).st_ino), where.replace('\\', '/'))])

    def test_nothing_else_changes(self):
        before = self.everything()
        self.put()
        after = self.everything()
        self.assertEqual({t: (len(set(before[t]) - set(after[t])), len(set(after[t]) - set(before[t]))) for t in before},
                         dict(djmdContent=(0, 1), djmdSongPlaylist=(2, 2), djmdCue=(0, 0), djmdPlaylist=(0, 0), agentRegistry=(1, 1)))
        self.assertEqual(self.ask("SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount'"), [(103,)])
        self.assertEqual(self.ask('SELECT rb_local_usn FROM djmdSongPlaylist WHERE rb_local_usn NOT NULL UNION SELECT rb_local_usn FROM djmdContent'
                                  ' WHERE rb_local_usn NOT NULL'), [(101,), (102,), (103,)])

    def test_another_playlist_changes_by_mistake(self):
        """Every place is compared before it counts, also those of other tracks."""
        insert = replace._insert

        def wrong(db, table, row):
            insert(db, table, row)
            if table == 'djmdSongPlaylist':
                db.execute("DELETE FROM djmdSongPlaylist WHERE ID = 'B-1'")
        with mock.patch.object(replace, '_insert', wrong):
            self.refused(replace.Stop, 'looks different', self.put)

    def test_mp3_and_an_old_file_that_is_gone(self):
        os.remove(self.old)
        self.new = os.path.join(self.home, 'new.mp3')
        write(self.new, music(3))
        self.put()
        self.assertEqual(self.ask("SELECT FileType, BitRate, BitDepth, SampleRate FROM djmdContent WHERE FileNameL = 'new.mp3'"), [(1, 320, 16, 44100)])
        self.assertEqual(self.order('A')[1], (2, 'new.mp3'))

    def test_a_flac_with_24_bits(self):
        self.new = os.path.join(self.home, 'new.flac')
        for samples, bits in (('s32', 24), ('s16', 16)):
            sounds.write(self.new, 'flac', sounds.NOISE, sr=48000, flac=samples)
            where, _ = self.put()
            self.assertEqual(self.ask("SELECT FileType, BitDepth, BitRate, SampleRate, Length FROM djmdContent WHERE FileNameL = 'new.flac'"),
                             [(5, bits, 0, 48000, 1)])
            self.undo(where)

    def test_the_id_of_a_new_track(self):
        self.change("UPDATE djmdContent SET ID = '105' WHERE ID = '1'")
        for what, random, new in (('the smallest', lambda n: 0, '100'), ('the largest', lambda n: n - 1, '268435455'),
                                  ('the first one is taken', [5, 6], '106')):
            with self.subTest(what), mock.patch.object(replace.secrets, 'randbelow', side_effect=random):
                where, _ = self.put()
                self.assertEqual(self.ask("SELECT ID FROM djmdContent WHERE FileNameL LIKE 'New%'"), [(new,)])
                self.undo(where)

    def test_the_new_track_is_in_one_of_them_already(self):
        self.in_a_already()
        self.assertEqual(self.put(), (self.new, False), 'rekordbox knows where it is, so it stays there')
        self.assertEqual(self.order('A'), [(1, 'first.mp3'), (2, 'last.mp3'), (3, 'New Žąsis.wav')])
        self.assertEqual(self.order('B')[1], (2, 'New Žąsis.wav'))
        self.assertEqual(self.undo(self.new, False), self.new)
        self.assertEqual(len(self.ask("SELECT 1 FROM djmdContent WHERE ID = '9'")), 1, "we didn't add it")

    def test_twice_in_one_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = '2' WHERE ID = 'A-3'")
        self.put()
        self.assertEqual(self.order('A'), [(1, 'first.mp3'), (2, 'New Žąsis.wav'), (3, 'New Žąsis.wav')])

    def test_not_in_the_library(self):
        self.old = os.path.join(self.music, 'other.wav')
        for do in (self.put, lambda: replace.cues(self.library, self.old)):
            self.refused(replace.NotThere, do=do)
        for nothing in (None, self.library + 'x'):
            with self.assertRaises(replace.NotThere):
                replace.cues(nothing, self.old)
        self.assertFalse(os.path.exists(self.library + 'x'))

    def test_cues(self):
        self.assertEqual(replace.cues(self.library, self.old), 0)
        db = library.connect(self.library)
        for i, track, deleted in (('1', '2', 0), ('2', '2', 0), ('3', '2', 1), ('4', '1', 0)):
            library.add(db, 'djmdCue', ID=i, ContentID=track, rb_local_deleted=deleted)
        db.commit()
        db.close()
        self.assertEqual(replace.cues(self.library, self.old), 2)


class Below(Changing):
    """put_below() for Keep both, and take_out() takes it back."""

    def below(self, playlist='B'):
        return replace.put_below(self.library, self.old, self.new, playlist, self.copies)

    def test_right_below_and_back(self):
        tracks = "SELECT ID, FolderPath, Title FROM djmdContent"
        before = self.ask(tracks)
        where, added, place = self.below()
        self.assertEqual((where, added, place), (os.path.join(self.music, 'New Žąsis.wav'), True, ('B', 3)))
        self.assertEqual([self.order(p) for p in 'ABC'], [[(1, 'first.mp3'), (2, 'Šokiai.wav'), (3, 'last.mp3')], [(1, 'first.mp3'), (2, 'Šokiai.wav'), (3, 'New Žąsis.wav'), (4, 'last.mp3')], [(1, 'last.mp3')]])
        self.assertEqual(self.ask("SELECT Title, Commnt, Rating, Analysed FROM djmdContent WHERE FileNameL = 'New Žąsis.wav'"), [('Šokiai', 'from a friend', 4, 0)])
        self.assertEqual(replace.take_out(self.library, where, place, True, self.home, self.copies), (self.new, True))
        self.assertEqual((self.ask(tracks), self.order('B')), (before, [(1, 'first.mp3'), (2, 'Šokiai.wav'), (3, 'last.mp3')]))

    def test_the_first_place_when_the_old_one_is_there_twice(self):
        db = library.connect(self.library)
        library.add(db, 'djmdSongPlaylist', ID='x', PlaylistID='B', ContentID='2', TrackNo=4)
        db.commit()
        db.close()
        self.below()
        self.assertEqual([n for _, n in self.order('B')], ['first.mp3', 'Šokiai.wav', 'New Žąsis.wav', 'last.mp3', 'Šokiai.wav'])

    def test_the_new_one_is_in_the_playlist_already(self):
        self.in_a_already()
        before = self.everything()
        self.assertEqual(self.below('A'), (self.new, False, None))
        self.assertEqual(self.everything(), before)

    def test_the_new_one_is_in_the_collection_already(self):
        """Then its file stays where it is."""
        self.in_a_already()
        self.assertEqual(self.below(), (self.new, False, ('B', 3)))
        self.assertEqual([n for _, n in self.order('B')], ['first.mp3', 'Šokiai.wav', 'New Žąsis.wav', 'last.mp3'])

    def test_refused(self):
        self.refused(replace.NotThere, 'not in this playlist', lambda: self.below('C'))
        self.running.add('rekordbox.exe')
        self.refused(replace.Stop, 'Close rekordbox', self.below)


class Undo(Changing):
    def test_everything_is_back(self):
        before = self.everything()['djmdContent'], [self.order(p) for p in 'ABC']
        self.assertEqual(self.undo(self.put()[0]), self.new)
        self.assertEqual((self.everything()['djmdContent'], [self.order(p) for p in 'ABC']), before)
        self.assertEqual((os.listdir(self.music), os.listdir(self.home)), (['ŠOKIAI.wav'], ['New Žąsis.wav']))

    def test_a_track_that_rekordbox_knows_stays(self):
        for touched in ("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL LIKE 'New%'",
                        "UPDATE djmdContent SET AnalysisDataPath = '/y.DAT' WHERE FileNameL LIKE 'New%'",
                        """INSERT INTO djmdSongHistory (ID, ContentID, created_at, updated_at)
                           SELECT 'h', ID, 'x', 'x' FROM djmdContent WHERE FileNameL LIKE 'New%'"""):
            with self.subTest(touched):
                where, _ = self.put()
                self.change(touched)
                self.assertEqual(self.undo(where), where)
                self.assertTrue(os.path.isfile(where))
                self.assertEqual(self.order('A')[1], (2, 'Šokiai.wav'))
                self.assertEqual(len(self.ask("SELECT 1 FROM djmdContent WHERE FileNameL LIKE 'New%'")), 1)
                self.change("DELETE FROM djmdContent WHERE FileNameL LIKE 'New%'", 'DELETE FROM djmdSongHistory')
                os.rename(where, self.new)

    def test_where_the_new_one_was_taken_out_nothing_comes_back(self):
        where, _ = self.put()
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID = 'A' AND TrackNo = 2")
        self.undo(where)
        self.assertEqual((self.order('A'), self.order('B')[1]), ([(1, 'first.mp3'), (3, 'last.mp3')], (2, 'Šokiai.wav')))

    def test_the_new_track_was_in_the_playlist_already(self):
        self.in_a_already()
        self.put()
        self.undo(self.new, False)
        self.assertEqual(self.order('A'), [(1, 'first.mp3'), (2, 'Šokiai.wav'), (3, 'last.mp3'), (4, 'New Žąsis.wav')])
        self.assertEqual(self.order('B'), [(1, 'first.mp3'), (2, 'Šokiai.wav'), (3, 'last.mp3')])

    def test_the_playlist_got_shorter_in_the_meantime(self):
        self.in_a_already()
        self.change("UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE ID = 'A-2'", "UPDATE djmdSongPlaylist SET TrackNo = 2 WHERE ID = 'A-3'")
        self.put()
        self.assertEqual(self.order('A'), [(1, 'first.mp3'), (2, 'last.mp3'), (3, 'New Žąsis.wav')])
        self.change("DELETE FROM djmdSongPlaylist WHERE ID IN ('A-1', 'A-3')", "UPDATE djmdSongPlaylist SET TrackNo = 1 WHERE ID = 'x'")
        self.undo(self.new, False)
        self.assertEqual(self.order('A'), [(1, 'New Žąsis.wav'), (2, 'Šokiai.wav')], 'no hole in the numbers')

    def test_another_playlist_changes_by_mistake(self):
        where, _ = self.put()
        before = self.everything(), os.listdir(self.music), os.listdir(self.home)
        insert = replace._insert

        def wrong(db, table, row):
            insert(db, table, row)
            db.execute("DELETE FROM djmdSongPlaylist WHERE ID = 'C-1'")
        with mock.patch.object(replace, '_insert', wrong), self.assertRaisesRegex(replace.Stop, 'looks different'):
            self.undo(where)
        self.assertEqual((self.everything(), os.listdir(self.music), os.listdir(self.home)), before)

    def test_the_folder_for_new_files_is_gone(self):
        where, _ = self.put()
        os.rmdir(self.home)
        self.assertEqual(self.undo(where), self.new)
        self.assertTrue(os.path.isfile(self.new))

    def test_the_old_track_left_the_collection(self):
        where, _ = self.put()
        self.change("DELETE FROM djmdContent WHERE ID = '2'")
        with self.assertRaisesRegex(replace.NotThere, 'not in your rekordbox library anymore'):
            self.undo(where)
        self.assertEqual(self.order('A')[1], (2, 'New Žąsis.wav'))

    def test_not_while_rekordbox_is_open(self):
        where, _ = self.put()
        self.running.add('rekordbox.exe')
        with self.assertRaisesRegex(replace.Stop, 'Close rekordbox first'):
            self.undo(where)
        self.assertEqual(self.order('A')[1], (2, 'New Žąsis.wav'))

    def test_a_new_file_that_is_playing(self):
        where, _ = self.put()
        with open(where, 'rb'), self.assertRaises(PermissionError):
            self.undo(where)
        self.assertEqual(self.order('A')[1], (2, 'New Žąsis.wav'))


class Refusing(Changing):
    def test_rekordbox_is_open(self):
        self.running.add('rekordbox.exe')
        self.refused(replace.Stop, 'Close rekordbox first')
        self.refused(replace.Stop, 'Close rekordbox first', lambda: replace.cues(self.library, self.old))
        self.assertFalse(os.path.exists(self.copies))

    def test_rekordbox_is_opened_in_the_middle(self):
        with mock.patch.object(replace, '_programs', side_effect=[{'x'}, {'rekordbox.exe'}]):
            self.refused(replace.Stop, 'Close rekordbox first')

    def test_windows_does_not_say_what_runs(self):
        self.running.clear()
        self.refused(replace.Stop, 'Close rekordbox first')

    def test_what_really_runs(self):
        with mock.patch.object(replace, '_programs', PROGRAMS):
            self.assertIn('python.exe', replace._programs())

    def test_rekordbox_did_not_close_properly(self):
        db = library.connect(self.library)
        self.addCleanup(db.close)
        db.execute("UPDATE djmdContent SET Rating = 1 WHERE ID = '1'")
        db.commit()                                 # stays open, so this is only in the -wal file
        self.refused(replace.Stop, "didn't close properly")

    def test_locked(self):
        db = library.connect(self.library)
        self.addCleanup(db.close)
        db.execute('BEGIN IMMEDIATE')
        self.refused(replace.Stop, 'Another program uses')

    def test_looks_different(self):
        for changed in ('ALTER TABLE djmdContent ADD COLUMN Mood VARCHAR(255)', 'ALTER TABLE djmdContent DROP COLUMN Mood',
                        'ALTER TABLE djmdSongPlaylist ADD COLUMN Mood NOT NULL DEFAULT 1', 'ALTER TABLE djmdSongPlaylist DROP COLUMN Mood',
                        "UPDATE agentRegistry SET registry_id = 'other'", "UPDATE agentRegistry SET registry_id = 'localUpdateCount'",
                        'ALTER TABLE djmdContent RENAME COLUMN Commnt TO Comment', 'DROP TABLE djmdSongPlaylist'):
            self.change(changed)
            if 'DROP COLUMN' in changed or 'localUpdateCount' in changed:
                continue                            # as it should be again
            with self.subTest(changed), self.assertRaisesRegex(replace.Stop, 'looks different than expected'):
                self.put()
            self.assertEqual((os.listdir(self.music), os.listdir(self.home)), (['ŠOKIAI.wav'], ['New Žąsis.wav']))
            self.assertEqual(self.ask('SELECT count(*) FROM djmdContent'), [(3,)])

    def test_the_result_is_checked_before_it_counts(self):
        insert = replace._insert

        def wrong(db, table, row):
            insert(db, table, {**row, **({'PlaylistID': 'C'} if row.get('PlaylistID') == 'A' else {})})
        with mock.patch.object(replace, '_insert', wrong):
            self.refused(replace.Stop, 'looks different')

    def test_another_key(self):
        os.remove(self.library)
        library.make(self.library, 'something else').close()
        with self.assertRaisesRegex(replace.Stop, 'looks different than expected'):
            self.put()

    def test_killed_in_the_middle(self):
        before = self.everything()
        code = f"""import time
from library import replace
insert, replace._programs = replace._insert, lambda: {{'x'}}
replace.KEY = {library.QUICK!r}
def slow(db, table, row):
    insert(db, table, row)
    if table == 'djmdSongPlaylist': print('now', flush=True); time.sleep(60)
replace._insert = slow
replace.put({self.library!r}, {self.old!r}, {self.new!r}, {self.copies!r})"""
        p = subprocess.Popen([getattr(sys, '_base_executable', sys.executable), '-c', code], stdout=subprocess.PIPE,
                             env={**os.environ, 'PYTHONPATH': os.pathsep.join(p for p in sys.path if p)})
        with p.stdout:
            self.assertEqual(p.stdout.readline().strip(), b'now')
            p.kill()
            p.wait()
        self.assertEqual(self.everything(), before)
        self.assertEqual(self.ask('PRAGMA integrity_check'), [('ok',)])


class Files(Changing):
    def test_a_taken_name(self):
        for name in ('New Žąsis.wav', 'New Žąsis (2).wav'):
            with open(os.path.join(self.music, name), 'w') as f:
                f.write('mine')
        self.assertEqual(os.path.basename(self.put()[0]), 'New Žąsis (3).wav')
        with open(os.path.join(self.music, 'New Žąsis.wav')) as f:
            self.assertEqual(f.read(), 'mine')

    def test_the_old_folder_is_gone(self):
        os.remove(self.old)
        os.rmdir(self.music)
        self.assertEqual(self.put(), (self.new, True))
        self.assertEqual(self.order('A')[1], (2, 'New Žąsis.wav'))
        self.assertEqual(self.undo(self.new), self.new)

    def test_a_move_that_fails(self):
        with open(self.new, 'rb'):
            self.assertEqual(self.refused(PermissionError).winerror, 32)

    def test_an_error_that_is_not_another_drive_makes_no_copy(self):
        self.put_copy_first()
        rename = os.rename

        def denied(a, b):
            if a == self.new:
                raise OSError(0, 'Access is denied', a, 5, b)
            rename(a, b)
        with mock.patch.object(replace.os, 'rename', denied), mock.patch.object(replace.shutil, 'copyfile') as copy:
            self.refused(PermissionError)
        copy.assert_not_called()

    def test_a_very_long_name_in_a_long_folder(self):
        name = 'long name ' * 15           # more, and Windows can't make the file in a longer temporary folder
        for long, left in ((150, 90), (230, 20)):
            with self.subTest(long):
                folder = os.path.join(self.music, 'x' * (long - len(self.music) - 1))
                os.mkdir(folder)
                where = replace._move(library.sound(os.path.join(os.path.dirname(self.music), name + '.wav')), folder)
                self.assertEqual(where, os.path.join(folder, name[:left] + '.wav'))
                self.assertLess(len(where), 260, 'too long for Windows')
                self.assertEqual(os.listdir(folder), [os.path.basename(where)])

    def test_the_old_file_may_be_playing(self):
        with open(self.old, 'rb'):
            self.put()

    def elsewhere(self):
        """The other folder is on another drive."""
        rename = os.rename

        def only_here(a, b):
            if os.path.dirname(a) != os.path.dirname(b):
                raise OSError(0, 'not the same drive', a, 17, b)
            rename(a, b)
        return mock.patch.object(replace.os, 'rename', only_here)

    def test_another_drive(self):
        with open(self.new, 'rb') as f:
            content = f.read()
        os.utime(self.new, ns=(10 ** 18, 10 ** 18))
        with self.elsewhere():
            where, _ = self.put()
            self.assertAlmostEqual(os.stat(where).st_mtime_ns, 10 ** 18, delta=2e9, msg='its date says that nobody changed it')
            with open(where, 'rb') as f:
                self.assertEqual(f.read(), content)
            self.assertFalse(os.path.exists(self.new))
            self.assertEqual(self.ask("SELECT rb_file_id FROM djmdContent WHERE FileNameL LIKE 'New%'"), [(str(os.stat(where).st_ino),)])
            self.undo(where)
        self.assertEqual((os.listdir(self.music), os.listdir(self.home)), (['ŠOKIAI.wav'], ['New Žąsis.wav']))

    def test_another_drive_and_the_library_fails(self):
        self.change('ALTER TABLE djmdSongPlaylist ADD COLUMN Mood')
        with self.elsewhere():
            self.refused(replace.Stop, 'looks different')

    def test_another_drive_and_the_copy_is_wrong(self):
        self.put_copy_first()
        with self.elsewhere(), mock.patch.object(replace.filecmp, 'cmp', return_value=False):
            self.refused(OSError, 'not the same')
        with self.elsewhere(), open(self.new, 'rb'):
            self.refused(PermissionError)

    def put_copy_first(self):
        replace._keep_copy(self.library, self.copies)


class LibraryCopies(Changing):
    def copied(self):
        return sorted(os.listdir(self.copies))

    def again(self):
        self.new = library.sound(os.path.join(self.home, 'another.wav'))
        self.undo(self.put()[0])

    def test_the_same_as_before_the_change(self):
        with open(self.library, 'rb') as f:
            before = f.read()
        self.put()
        name, = self.copied()
        self.assertRegex(name, r'^master \d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d\.db$')
        with open(os.path.join(self.copies, name), 'rb') as f:
            self.assertEqual(f.read(), before)

    def test_one_is_enough_until_something_else_changes_it(self):
        self.again()
        self.again()
        self.assertEqual(len(self.copied()), 1)
        self.change("UPDATE djmdContent SET Rating = 1 WHERE ID = '1'")
        self.again()
        self.assertEqual(len(self.copied()), 2)
        replace._covered.clear()                    # the app was opened again
        self.again()
        self.assertEqual(len(self.copied()), 3)

    def test_the_newest_five_and_foreign_files_stay(self):
        os.makedirs(self.copies)
        mine = ['master.db', 'master 2026-01-01.db', 'notes.txt', 'master 2026-01-01 10.00.00.db.part']
        ours = [f'master 2026-01-0{n} 10.00.00.db' for n in range(1, 8)]
        for n, name in enumerate(mine + ours):
            path = os.path.join(self.copies, name)
            open(path, 'w').close()
            os.utime(path, (n, n))
        self.put()
        left = [n for n in self.copied() if n not in mine]
        self.assertEqual((left[:4], len(left)), (ours[3:], 5))
        self.assertTrue(set(mine) <= set(self.copied()))

    def test_no_change_without_a_copy(self):
        with mock.patch.object(replace.filecmp, 'cmp', return_value=False):
            self.refused(replace.Stop, "couldn't copy")
        self.assertEqual(self.copied(), [])
        with mock.patch.object(replace.shutil, 'copyfile', side_effect=OSError(28, 'No space left on device')):
            self.refused(replace.Stop, "couldn't copy")

    def test_the_disk_is_full_when_the_copy_is_really_written(self):
        with mock.patch.object(replace.os, 'fsync', side_effect=OSError(28, 'No space left on device')):
            self.refused(replace.Stop, "couldn't copy")
        self.assertEqual(self.copied(), [], 'half a copy is left')


TAGS = dict(title='Šokis ', artist='Kolm', album='Naktis', album_artist='Many', genre='Techno', track='3/12', date='2019-05-01')


class NewTracks(Changing):
    """A has a gap in its numbers, F is a folder, G was deleted and E is empty. The newest track came from another PC."""

    def setUp(self):
        super().setUp()
        db = library.connect(self.library)
        for i, kind, deleted in (('A', 0, 0), ('B', 0, 0), ('C', 0, 0), ('E', 0, 0), ('F', 1, 0), ('S', 4, 0), ('G', 0, 1)):
            library.add(db, 'djmdPlaylist', ID=i, Name=i, Attribute=kind, rb_local_deleted=deleted)
        db.execute("UPDATE djmdSongPlaylist SET TrackNo = 7 WHERE ID = 'A-3'")
        db.execute("UPDATE djmdContent SET created_at = '2026-01-01', MasterDBID = '55', DeviceID = 'pc', ContentLink = 13 WHERE ID = '1'")
        db.execute("UPDATE djmdContent SET created_at = '2026-01-02', MasterDBID = '66', DeviceID = 'laptop', ContentLink = 17 WHERE ID = '3'")
        db.execute("UPDATE djmdContent SET created_at = '2025-01-02', MasterDBID = '77' WHERE ID = '2'")
        library.track(db, '4', 'C:/deleted.mp3', deleted=1, MasterDBID='88')
        db.commit()
        db.close()
        self.before = self.whole()

    def whole(self):
        """The library and the files, byte for byte."""
        return sounds.content(self.library), os.listdir(self.music), os.listdir(self.home)

    def tagged(self, name='new.mp3', codec='libmp3lame', **tags):
        path = os.path.join(self.home, name)
        sounds.write(path, codec, sounds.NOISE, 320 if codec == 'libmp3lame' else 0, how={'write_id3v2': '1'} if name.endswith('.aiff') else None, **tags)
        return path

    def add(self, path=None, playlist='A', folder=None):
        return replace.add(self.library, path or self.new, playlist, self.music if folder is None else folder, self.copies)

    def out(self, path, place, added=True):
        return replace.take_out(self.library, path, place, added, self.home, self.copies)

    def refused(self, error, text='', do=None):
        before = self.whole()
        with self.assertRaisesRegex(error, text) as e:
            (do or self.add)()
        self.assertEqual(self.whole(), before)
        return e.exception

    def row(self, path):
        db = library.connect(self.library)
        try:
            db.row_factory = replace.sqlite.Row
            row, = db.execute('SELECT * FROM djmdContent WHERE FolderPath = ?', (path.replace('\\', '/'),)).fetchall()
            return dict(row)
        finally:
            db.close()

    def names(self):
        """-> artists, albums with the names of their artists, and genres"""
        return ([n for n, in self.ask('SELECT Name FROM djmdArtist ORDER BY Name')],
                self.ask('SELECT a.Name, b.Name FROM djmdAlbum a LEFT JOIN djmdArtist b ON b.ID = AlbumArtistID ORDER BY a.Name, b.Name'),
                [n for n, in self.ask('SELECT Name FROM djmdGenre ORDER BY Name')])


class AddingOne(NewTracks):
    def test_every_column_of_the_row(self):
        where, added, place = self.add(self.tagged(**TAGS))
        self.assertEqual((where, added, place), (os.path.join(self.music, 'new.mp3'), True, ('A', 8)))
        row = self.row(where)
        ids = {t: dict(self.ask(f'SELECT Name, ID FROM {t}')) for t in ('djmdArtist', 'djmdAlbum', 'djmdGenre')}
        today = replace.datetime.date.today().isoformat()
        for name in ('created_at', 'updated_at'):
            self.assertRegex(row.pop(name), r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3} \+00:00$')
        self.assertRegex(row.pop('UUID'), r'^[0-9a-f-]{36}$')
        self.assertEqual(row.pop('ID'), row['MasterSongID'])
        self.assertTrue(100 <= int(row.pop('MasterSongID')) < 2 ** 28)
        self.assertEqual({k: v for k, v in row.items() if v is not None}, dict(
            Title='Šokis ', ArtistID=ids['djmdArtist']['Kolm'], AlbumID=ids['djmdAlbum']['Naktis'], GenreID=ids['djmdGenre']['Techno'], TrackNo=3, ReleaseYear=2019,
            Commnt='', Subtitle='', ReleaseDate='', Lyricist='', ISRC='', Rating=0, DiscNo=0, ColorID='0', HotCueAutoLoad='on', DeliveryControl='on',
            MasterDBID='66', DeviceID='laptop', ContentLink=17, FolderPath=where.replace('\\', '/'), FileNameL='new.mp3', FileType=1, FileSize=os.path.getsize(where),
            Length=2, SampleRate=44100, BitDepth=16, BitRate=320, rb_file_id=str(os.stat(where).st_ino), StockDate=today, DateCreated=today, FileNameS='',
            OrgFolderPath='', ImagePath='', ModifiedByRBM='', DeliveryComment='', Reserved1='', AnalysisDataPath='', VideoAssociate='0', ExtInfo='null', KeyID='0',
            BPM=0, Analysed=0, DJPlayCount=0, LyricStatus=0, SamplerTrackInfo=0, SamplerPlayOffset=0, ServiceID=0, SamplerGain=0.0, rb_data_status=0,
            rb_local_data_status=0, rb_local_deleted=0, rb_local_synced=0, rb_local_usn=105))

    def test_the_rows_of_the_names(self):
        self.add(self.tagged(**TAGS))
        self.assertEqual(self.names(), (['Kolm', 'Many'], [('Naktis', 'Many')], ['Techno']))
        self.assertEqual(self.ask('SELECT SearchStr, ImagePath, Compilation FROM djmdAlbum'), [(None, None, 0)])
        for table in ('djmdArtist', 'djmdAlbum', 'djmdGenre'):
            for i, uuid, usn, synced, deleted, created in self.ask(f'SELECT ID, UUID, rb_local_usn, rb_local_synced, rb_local_deleted, created_at FROM {table}'):
                self.assertTrue(100 <= int(i) < 2 ** 32)
                self.assertEqual((len(uuid), usn > 100, synced, deleted, created[:2]), (36, True, 0, 0, '20'))
        with mock.patch.object(replace.secrets, 'randbelow', lambda n: n - 1):
            self.add(self.tagged('other.mp3', artist='Other'))
        self.assertEqual(self.ask("SELECT ID FROM djmdArtist WHERE Name = 'Other'"), [(str(2 ** 32 - 1),)])

    def test_every_kind_of_file(self):
        more = dict(title='T', artist='Kolm', album='Naktis', genre='Techno', date='2019', track='3')
        for name, codec, kind, bits, rate in (('a.wav', 'pcm_s24le', 11, 24, 2116), ('a.aiff', 'pcm_s16be', 12, 16, 1411), ('a.mp3', 'libmp3lame', 1, 16, 320),
                                              ('a.flac', 'flac', 5, 16, 0)):
            with self.subTest(name):
                r = self.row(self.add(self.tagged(name, codec, **more), None)[0])
                self.assertEqual((r['Title'], r['TrackNo'], r['ReleaseYear'], r['FileType'], r['BitDepth'], r['BitRate']), ('T', 3, 2019, kind, bits, rate))
                self.assertEqual(self.names(), (['Kolm'], [('Naktis', None)], ['Techno']))
                self.assertNotIn(None, (r['ArtistID'], r['AlbumID'], r['GenreID']))

    def test_without_tags(self):
        r = self.row(self.add()[0])
        self.assertEqual((r['Title'], r['ArtistID'], r['AlbumID'], r['GenreID'], r['TrackNo'], r['ReleaseYear']), ('New Žąsis', None, None, None, 0, 0))
        self.assertEqual(self.names(), ([], [], []))

    def test_odd_numbers(self):
        for track, date, result in (('A1', 'May', (0, 0)), ('99999999999999999999', '01.05.2019', (0, 2019)), ('07', '19', (7, 0))):
            r = self.row(self.add(self.tagged(f'{result[0]}{result[1]}.mp3', track=track, date=date), None)[0])
            self.assertEqual((r['TrackNo'], r['ReleaseYear']), result, (track, date))

    def test_an_album_artist_without_an_album(self):
        self.add(self.tagged(album_artist='Many'))
        self.assertEqual(self.names(), ([], [], []), 'nothing would use it')

    def test_names_are_there_once_and_compared_exactly(self):
        for n, more in enumerate((dict(artist='Kolm', genre='Techno'), dict(artist='Kolm', genre='Techno'), dict(artist='KOLM', genre='techno'), dict(artist='Kolm '))):
            self.add(self.tagged(f'{n}.mp3', **more), None)
        self.assertEqual(self.names(), (['KOLM', 'Kolm', 'Kolm '], [], ['Techno', 'techno']))

    def test_an_album_with_another_album_artist_is_another_one(self):
        for n, by in enumerate(('Many', 'Many', 'Kolm', '', '')):
            self.add(self.tagged(f'{n}.mp3', artist='Kolm', album='Hits', album_artist=by), None)
        self.assertEqual(self.names(), (['Kolm', 'Many'], [('Hits', None), ('Hits', 'Kolm'), ('Hits', 'Many')], []))

    def test_a_deleted_artist_is_not_used_again(self):
        self.change("INSERT INTO djmdArtist (ID, Name, rb_local_deleted, created_at, updated_at) VALUES ('5', 'Kolm', 1, 'x', 'x')")
        self.assertNotEqual(self.row(self.add(self.tagged(artist='Kolm'))[0])['ArtistID'], '5')

    def test_at_the_end(self):
        self.add()
        self.assertEqual(self.order('A'), [(1, 'first.mp3'), (2, 'Šokiai.wav'), (7, 'last.mp3'), (8, 'New Žąsis.wav')])
        self.assertEqual(self.add(self.tagged(), 'E')[2], ('E', 1))
        self.assertEqual((self.order('E'), len(self.order('B')), len(self.order('C'))), ([(1, 'new.mp3')], 3, 1))

    def test_only_the_collection(self):
        self.assertEqual(self.add(playlist=None, folder=''), (self.new, True, None))
        self.assertEqual((self.row(self.new)['Title'], self.ask('SELECT count(*) FROM djmdSongPlaylist')), ('New Žąsis', [(7,)]))

    def test_the_folder_is_gone(self):
        self.assertEqual(self.add(folder=os.path.join(self.music, 'gone')), (self.new, True, ('A', 8)))

    def test_a_track_that_is_there_already_never_moves(self):
        elsewhere = os.path.join(os.path.dirname(self.music), 'elsewhere')
        os.mkdir(elsewhere)
        content = self.everything()['djmdContent']
        for folder in (elsewhere, None):
            place = replace.add(self.library, self.old, 'C' if folder else 'E', folder, self.copies)
            self.assertEqual(place, (self.old, False, ('C', 2) if folder else ('E', 1)))
        self.assertEqual((self.everything()['djmdContent'], os.listdir(elsewhere), os.path.isfile(self.old)), (content, [], True))
        self.assertEqual(self.add(self.old, None), (self.old, False, None))


class NotAdding(NewTracks):
    def test_a_track_of_the_owner_that_left_the_collection(self):
        self.refused(replace.NotThere, do=lambda: replace.add(self.library, self.new, 'A', None, self.copies))

    def test_no_such_playlist(self):
        for playlist in ('G', 'F', 'S', 'nobody'):
            self.refused(replace.NotThere, 'playlist is not in your rekordbox library anymore', lambda: self.add(playlist=playlist))

    def test_in_this_playlist_already(self):
        self.refused(replace.NotThere, 'in this playlist already', lambda: self.add(self.old))
        self.change("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ID = 'A-2'")
        self.assertEqual(self.add(self.old)[2], ('A', 8))

    def test_an_empty_library(self):
        self.change('UPDATE djmdContent SET rb_local_deleted = 1')
        self.refused(replace.Stop, 'looks different')

    def test_rekordbox_is_open(self):
        self.running.add('rekordbox.exe')
        self.refused(replace.Stop, 'Close rekordbox first')

    def test_rekordbox_is_opened_in_the_middle(self):
        path = self.tagged(**TAGS)
        with mock.patch.object(replace, '_programs', side_effect=[{'x'}, {'rekordbox.exe'}]):
            self.refused(replace.Stop, 'Close rekordbox first', lambda: self.add(path))

    def test_an_error_at_every_row(self):
        """Artist, album artist, album, genre, track and place: what was written before it is gone again, and the file is back."""
        path, insert = self.tagged(**TAGS), replace._insert
        for n in range(6):
            for error, shown in ((replace.sqlite.OperationalError('database or disk is full'), replace.Stop), (OSError(28, 'No space left on device'), OSError)):
                todo = [None] * n + [error]

                def wrong(db, table, row):
                    if e := todo.pop(0):
                        raise e
                    insert(db, table, row)
                with self.subTest(n), mock.patch.object(replace, '_insert', wrong):
                    self.refused(shown, do=lambda: self.add(path))
                    self.assertEqual(todo, [])

    def test_no_space_for_the_copy_of_the_library(self):
        with mock.patch.object(replace.shutil, 'copyfile', side_effect=OSError(28, 'No space left on device')):
            self.refused(replace.Stop, "couldn't copy")

    def test_the_library_is_copied_first(self):
        self.add()
        name, = os.listdir(self.copies)
        self.assertEqual(sounds.content(os.path.join(self.copies, name)), self.before[0])

    def test_a_file_that_is_playing(self):
        with open(self.new, 'rb'):
            self.assertEqual(self.refused(PermissionError).winerror, 32)

    def test_not_audio(self):
        with open(self.new, 'wb') as f:
            f.write(b'nothing to hear' * 1000)
        self.refused(Exception)

    def test_a_table_with_another_column(self):
        path = self.tagged(**TAGS)
        for table in ('djmdArtist', 'djmdAlbum', 'djmdGenre'):
            self.change(f'ALTER TABLE {table} ADD COLUMN Mood')
            self.refused(replace.Stop, 'looks different', lambda: self.add(path))
            self.change(f'ALTER TABLE {table} DROP COLUMN Mood')

    def test_another_place_changes_by_mistake(self):
        insert = replace._insert

        def wrong(db, table, row):
            insert(db, table, row)
            db.execute("DELETE FROM djmdSongPlaylist WHERE ID = 'B-2'")
        with mock.patch.object(replace, '_insert', wrong):
            self.refused(replace.Stop, 'looks different')


class TakingOut(NewTracks):
    def rows(self):
        return self.everything()['djmdContent'], self.names(), [self.order(p) for p in 'ABCE']

    def test_everything_is_back(self):
        path, before = self.tagged(**TAGS), self.rows()
        for playlist in ('A', None):
            where, added, place = self.add(path, playlist)
            self.assertEqual(self.out(where, place, added), (path, True))
            self.assertEqual((self.rows(), os.listdir(self.music), sorted(os.listdir(self.home))), (before, ['ŠOKIAI.wav'], ['New Žąsis.wav', 'new.mp3']))

    def test_in_the_middle_of_the_playlist(self):
        where, _, place = self.add(playlist='B')
        self.add(self.tagged(), 'B')
        self.out(where, place)
        self.assertEqual(self.order('B'), [(1, 'first.mp3'), (2, 'Šokiai.wav'), (3, 'last.mp3'), (4, 'new.mp3')])

    def test_of_two_places_the_nearest_one_goes(self):
        where, _, _ = self.add(playlist='B')
        self.change("UPDATE djmdSongPlaylist SET ContentID = (SELECT ID FROM djmdContent WHERE FileNameL LIKE 'New%') WHERE ID = 'B-1'")
        self.assertEqual(self.out(where, ('B', 5)), (where, False), 'it is still in there')
        self.assertEqual(self.order('B'), [(1, 'New Žąsis.wav'), (2, 'Šokiai.wav'), (3, 'last.mp3')])

    def test_the_owner_took_it_out_already(self):
        where, _, place = self.add()
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID = 'A' AND TrackNo = 8")
        self.assertEqual(self.out(where, place), (self.new, True))
        self.assertEqual(len(self.order('A')), 3)

    def test_after_rekordbox_analyzed_it(self):
        where, _, place = self.add()
        self.change("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL LIKE 'New%'")
        self.assertEqual(self.out(where, place), (where, False))
        self.assertEqual((self.row(where)['Title'], len(self.order('A')), os.path.isfile(where)), ('New Žąsis', 3, True))

    def test_in_another_playlist_too(self):
        where, _, place = self.add()
        self.assertEqual(self.add(where, 'C'), (where, False, ('C', 2)))
        self.assertEqual(self.out(where, place), (where, False))
        self.assertEqual(self.out(where, ('C', 2)), (self.new, True))

    def test_a_track_of_the_owner_stays(self):
        replace.add(self.library, self.old, 'C', None, self.copies)
        self.assertEqual(self.out(self.old, ('C', 2), False), (self.old, False))
        self.assertEqual((len(self.order('C')), os.path.isfile(self.old)), (1, True))

    def test_names_that_something_else_uses_stay(self):
        path = self.tagged(**TAGS)
        for column, table, name in (('ArtistID', 'djmdArtist', 'Kolm'), ('RemixerID', 'djmdArtist', 'Kolm'), ('OrgArtistID', 'djmdArtist', 'Many'),
                                    ('ComposerID', 'djmdArtist', 'Many'), ('GenreID', 'djmdGenre', 'Techno'), ('AlbumID', 'djmdAlbum', 'Naktis')):
            with self.subTest(column):
                where, _, place = self.add(path)
                self.change(f"UPDATE djmdContent SET {column} = (SELECT ID FROM {table} WHERE Name = '{name}') WHERE ID = '4'")      # a deleted one counts
                self.out(where, place)
                left = {'djmdArtist': ([name], [], []), 'djmdGenre': ([], [], [name]), 'djmdAlbum': (['Many'], [(name, 'Many')], [])}[table]
                self.assertEqual(self.names(), left)
                self.change(f"UPDATE djmdContent SET {column} = NULL WHERE ID = '4'", 'DELETE FROM djmdArtist', 'DELETE FROM djmdAlbum', 'DELETE FROM djmdGenre')

    def test_an_artist_of_another_album_stays(self):
        self.add(self.tagged('1.mp3', artist='Other', album='First', album_artist='Many'), None)
        where, _, place = self.add(self.tagged(artist='Many', album='Second', album_artist='Many'))
        self.out(where, place)
        self.assertEqual(self.names(), (['Many', 'Other'], [('First', 'Many')], []))

    def test_the_undo_of_an_upgrade_leaves_the_names_alone(self):
        self.change("INSERT INTO djmdArtist (ID, Name, created_at, updated_at) VALUES ('7', 'Kolm', 'x', 'x')")
        where, _ = self.put()
        self.undo(where)
        self.assertEqual(self.names()[0], ['Kolm'])

    def test_an_error_changes_nothing(self):
        where, _, place = self.add(self.tagged(**TAGS), 'B')
        self.add(playlist='B')
        self.refused(PermissionError, do=lambda: self.while_playing(where, place))
        with mock.patch.object(replace, '_programs', side_effect=[{'x'}, {'rekordbox.exe'}]):
            self.refused(replace.Stop, 'Close rekordbox first', lambda: self.out(where, place))
        real = replace._renumber
        with mock.patch.object(replace, '_renumber', lambda db, *more: (real(db, *more), db.execute("DELETE FROM djmdSongPlaylist WHERE ID = 'C-1'"))):
            self.refused(replace.Stop, 'looks different', lambda: self.out(where, place))
        self.assertEqual(self.out(where, place)[1], True)

    def while_playing(self, where, place):
        with open(where, 'rb'):
            self.out(where, place)
