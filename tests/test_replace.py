"""python -m unittest - a new file in the place of an old one: is it the same recording, and is no file ever lost."""
import errno
import os
import stat
import tempfile
import unittest
from unittest import mock

import av
import numpy as np

import replace

SR = 44100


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


class Breaks:
    """An open file where something goes wrong. fails, lies: which of the writes, counted from 0. room: bytes on the disk"""

    def __init__(self, file, fails=(), lies=(), room=1e9):
        self.file, self.fails, self.lies, self.room, self.count = file, fails, lies, room, -1

    def __getattr__(self, name):
        return getattr(self.file, name)

    def __enter__(self):
        return self

    def __exit__(self, *e):
        self.file.close()

    def write(self, block):
        self.count += 1
        if self.count in self.fails:
            raise OSError(errno.EIO, 'broken')
        block = block[:1000]                    # Windows may write less than it was asked to
        return self.file.write(bytes(len(block)) if self.count in self.lies else block)

    def truncate(self, size=None):
        if size and size > self.room:
            raise OSError(errno.ENOSPC, 'No space left on device')
        return self.file.truncate(size)


class Files(unittest.TestCase):
    OLD, NEW = b'old sound' * 700, b'the new sound' * 900

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.source, self.copy = (os.path.join(tmp.name, *n) for n in (
            ('Music', 'Žąsis 𝒎𝒆.mp3'), ('New', 'better.mp3'), ('New', 'Old files', 'Žąsis 𝒎𝒆.mp3')))
        for path, content in ((self.path, self.OLD), (self.source, self.NEW)):
            os.makedirs(os.path.dirname(path))
            with open(path, 'wb') as f:
                f.write(content)
        patch = mock.patch.object(replace, 'BLOCK', 2000)
        patch.start()
        self.addCleanup(patch.stop)

    def put(self):
        replace.put(self.source, self.path, self.copy)

    def content(self, path):
        with open(path, 'rb') as f:
            return f.read()

    def refused(self, error=OSError):
        """Nothing is lost and nothing useless stays behind."""
        with self.assertRaises(error) as e:
            self.put()
        if os.path.exists(self.path):
            self.assertEqual(self.content(self.path), self.OLD)
        self.assertEqual(self.content(self.source), self.NEW)
        self.assertFalse(os.path.exists(self.copy))
        return e.exception

    def broken(self, **how):
        alone = replace._alone
        return mock.patch.object(replace, '_alone', lambda path: Breaks(alone(path), **how))

    def test_the_new_sound_is_in_the_same_file(self):
        before = os.stat(self.path)
        self.put()
        after = os.stat(self.path)
        self.assertEqual(self.content(self.path), self.NEW)
        self.assertEqual((after.st_ino, after.st_birthtime_ns), (before.st_ino, before.st_birthtime_ns))
        self.assertEqual(self.content(self.copy), self.OLD)
        self.assertFalse(os.path.exists(self.source))

    def test_undo_brings_back_both(self):
        before = os.stat(self.path)
        self.put()
        replace.put(self.copy, self.path, self.source)
        self.assertEqual((self.content(self.path), self.content(self.source)), (self.OLD, self.NEW))
        self.assertEqual(os.stat(self.path).st_ino, before.st_ino)
        self.assertFalse(os.path.exists(self.copy))

    def test_open_in_another_program(self):
        with open(self.path, 'rb'):
            self.assertEqual(self.refused(PermissionError).winerror, 32)

    def test_read_only(self):
        os.chmod(self.path, stat.S_IREAD)
        self.addCleanup(os.chmod, self.path, stat.S_IWRITE)
        self.assertEqual(self.refused(PermissionError).winerror, 5)

    def test_gone(self):
        os.remove(self.path)
        self.assertEqual(self.refused(FileNotFoundError).filename, self.path)

    def test_the_new_one_is_gone(self):
        os.remove(self.source)
        with self.assertRaises(FileNotFoundError):
            self.put()
        self.assertEqual(self.content(self.path), self.OLD)

    def test_it_breaks_while_writing(self):
        for write in (0, 3, 11):
            with self.broken(fails=[write]):
                self.assertEqual(self.refused().errno, errno.EIO)

    def test_the_disk_is_full(self):
        with self.broken(fails=range(99), room=len(self.OLD)):
            self.assertEqual(self.refused().errno, errno.ENOSPC, 'before anything was written')

    def test_what_was_written_is_read_again(self):
        with self.broken(lies=[3]):             # the disk says that it worked, but it saved something else
            self.refused()

    def test_when_the_old_one_cannot_be_put_back_it_says_where_the_copy_is(self):
        with self.broken(fails=range(3, 99)), self.assertRaises(replace.HalfWritten) as e:
            self.put()
        self.assertIn(self.copy, str(e.exception))
        self.assertEqual((self.content(self.copy), self.content(self.source)), (self.OLD, self.NEW))

    def test_an_existing_copy_is_never_overwritten(self):
        os.makedirs(os.path.dirname(self.copy))
        with open(self.copy, 'wb') as f:
            f.write(b'from last week')
        with self.assertRaises(FileExistsError):
            self.put()
        self.assertEqual((self.content(self.path), self.content(self.copy)), (self.OLD, b'from last week'))

    def test_a_new_file_that_is_still_playing_just_stays(self):
        with open(self.source, 'rb'):
            self.put()
        self.assertEqual((self.content(self.path), self.content(self.source)), (self.NEW, self.NEW))
