"""python -m unittest - the Recycle Bin, with a pretend Windows. The real one is never asked."""
import contextlib
import ctypes
import os
import tempfile
import unittest
from unittest import mock

from library import bin

GUID = '{12345678-aaaa-bbbb-cccc-1234567890ab}'
PLACE = rf'Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume\{GUID}'
POLICY = r'Software\Microsoft\Windows\CurrentVersion\Policies\Explorer'


class Bin(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'Žąsis \N{OWL} fake.mp3')
        with open(self.path, 'wb') as f:
            f.write(bytes(2 ** 20))
        self.seen, self.says, self.aborts, self.deletes = [], 0, False, True
        self.kind, self.drive, self.name, self.asked = 3, True, True, 0
        self.keys = {('user', PLACE): dict(NukeOnDelete=0, MaxCapacity=2)}
        shell = mock.Mock(SHFileOperationW=self.operation, SHQueryRecycleBinW=self.query)
        kernel = mock.Mock(GetVolumePathNameW=lambda path, to, n: self.fill(to, 'D:\\') if self.drive and path == self.path and n == len(to) else 0,
                           GetDriveTypeW=lambda drive: self.kind if drive == 'D:\\' else 0,
                           GetVolumeNameForVolumeMountPointW=lambda drive, to, n: self.fill(to, rf'\\?\Volume{GUID}' + '\\') if self.name and drive == 'D:\\' and n == len(to) else 0)
        registry = mock.Mock(HKEY_CURRENT_USER='user', HKEY_LOCAL_MACHINE='all', OpenKey=lambda root, place: contextlib.nullcontext(self.look(self.keys, (root, place))),
                             QueryValueEx=lambda key, name: (self.look(key, name), 4))
        for name, value in (('_shell', shell), ('_kernel', kernel), ('winreg', registry)):
            patch = mock.patch.object(bin, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    @staticmethod
    def fill(to, text):
        to.value = text
        return 1

    @staticmethod
    def look(found, name):
        if name not in found:
            raise FileNotFoundError(name)
        if isinstance(found[name], Exception):
            raise found[name]
        return found[name]

    def query(self, drive, info):
        self.assertEqual((drive, info._obj.length), ('D:\\', 24))
        return self.asked

    def operation(self, do):
        do = do._obj
        self.seen.append((do.what, do.flags, ctypes.string_at(do.source, len(self.path.encode('utf-16-le')) + 4).decode('utf-16-le'), do.target, do.window))
        if self.deletes:
            os.remove(self.path)
        do.aborted = self.aborts
        return self.says

    def test_what_windows_is_asked_to_do(self):
        bin.throw(self.path)
        self.assertEqual(self.seen, [(3, 0x4 | 0x10 | 0x40 | 0x400 | 0x2000 | 0x4000, self.path + '\0\0', None, None)])
        self.assertEqual(ctypes.sizeof(bin._Operation), 56, 'like in the header of Windows, for 64 bits')

    def test_it_fails(self):
        for says, aborts, deletes in ((5, False, False), (0, True, False), (0, False, False), (5, False, True), (0, True, True)):
            with self.subTest(says=says, aborts=aborts, deletes=deletes):
                self.says, self.aborts, self.deletes = says, aborts, deletes
                with open(self.path, 'ab'):
                    pass
                with self.assertRaises(OSError):
                    bin.throw(self.path)
        self.assertEqual(len(self.seen), 5)

    def test_only_one_whole_path_of_a_file(self):
        """Windows would take * for all files in the folder."""
        folder = os.path.dirname(self.path)
        for path in (os.path.join(folder, '*.mp3'), folder, os.path.basename(self.path), os.path.join(folder, 'gone.mp3')):
            with self.subTest(path), contextlib.chdir(folder), self.assertRaises(OSError):
                bin.throw(path)
        self.assertEqual((self.seen, os.path.isfile(self.path)), ([], True))

    def test_it_holds_the_file(self):
        self.assertIs(bin.holds(self.path), True)
        self.keys.clear()
        self.assertIs(bin.holds(self.path), True, 'nothing in the registry, so Windows does the usual')
        self.keys['user', PLACE] = {}
        self.keys['user', POLICY] = self.keys['all', POLICY] = dict(NoRecycleFiles=0)
        self.assertIs(bin.holds(self.path), True)

    def test_it_does_not(self):
        fine = dict(NukeOnDelete=0, MaxCapacity=2)
        for why, change in {
                'a USB stick': dict(kind=2), 'a network drive': dict(kind=4), 'no drive': dict(drive=False), 'no bin there': dict(asked=-1), 'a drive without a name': dict(name=False),
                'deletes for good': dict(keys={('user', PLACE): dict(fine, NukeOnDelete=1)}), 'as large as the bin': dict(keys={('user', PLACE): dict(fine, MaxCapacity=1)}),
                'an odd limit': dict(keys={('user', PLACE): dict(fine, MaxCapacity='much')}), 'the registry is closed': dict(keys={('user', PLACE): PermissionError()}),
                'the PC never uses it': dict(keys={('all', POLICY): dict(NoRecycleFiles=1)}), 'this person never uses it': dict(keys={('user', POLICY): dict(NoRecycleFiles=1)}),
                'the file is gone': dict(path=self.path + 'x')}.items():
            with self.subTest(why), mock.patch.multiple(self, **change):
                self.assertIs(bin.holds(self.path), False)


if __name__ == '__main__':
    unittest.main()
