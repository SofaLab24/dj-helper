"""Puts an old version into the Recycle Bin of Windows. This is the only code that takes away music that DJ Helper didn't convert or
download itself. Api.delete_old() is the only one that may ask for it, and checks everything about the file before.

There is no other way in here: what the Recycle Bin doesn't take stays where it is.
"""
import ctypes
import os
import winreg
from ctypes import wintypes

import files

FIXED, DELETE = 3, 3
# FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI, FOF_NO_CONNECTED_ELEMENTS, FOF_WANTNUKEWARNING
FLAGS = 0x4 | 0x10 | 0x40 | 0x400 | 0x2000 | 0x4000
EXPLORER = r'Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume'
POLICIES = r'Software\Microsoft\Windows\CurrentVersion\Policies\Explorer'


class _Operation(ctypes.Structure):         # SHFILEOPSTRUCTW
    _fields_ = [('window', wintypes.HWND), ('what', wintypes.UINT), ('source', ctypes.c_void_p), ('target', ctypes.c_void_p), ('flags', wintypes.WORD),
                ('aborted', wintypes.BOOL), ('names', ctypes.c_void_p), ('title', ctypes.c_void_p)]


class _Info(ctypes.Structure):              # SHQUERYRBINFO
    _fields_ = [('length', wintypes.DWORD), ('size', ctypes.c_int64), ('items', ctypes.c_int64)]


_shell, _kernel = ctypes.WinDLL('shell32'), ctypes.WinDLL('kernel32')
_shell.SHFileOperationW.argtypes = [ctypes.POINTER(_Operation)]
_shell.SHQueryRecycleBinW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(_Info)]
_shell.SHQueryRecycleBinW.restype = ctypes.c_long
_kernel.GetVolumePathNameW.argtypes = _kernel.GetVolumeNameForVolumeMountPointW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
_kernel.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]


def _setting(root, place, name):
    """-> the number in the registry, or None when it isn't there and Windows does the usual"""
    try:
        with winreg.OpenKey(root, place) as key:
            return int(winreg.QueryValueEx(key, name)[0])
    except FileNotFoundError:
        return None


def holds(path):
    """Whether the Recycle Bin of this drive would take this file. False when that isn't sure."""
    there, drive, volume, info = files.stamp(path), ctypes.create_unicode_buffer(1024), ctypes.create_unicode_buffer(64), _Info(ctypes.sizeof(_Info))
    if not there or not _kernel.GetVolumePathNameW(path, drive, 1024) or _kernel.GetDriveTypeW(drive.value) != FIXED:
        return False
    if _shell.SHQueryRecycleBinW(drive.value, ctypes.byref(info)) or not _kernel.GetVolumeNameForVolumeMountPointW(drive.value, volume, 64):
        return False
    place = EXPLORER + '\\' + volume.value.removeprefix('\\\\?\\Volume').rstrip('\\')
    try:
        if _setting(winreg.HKEY_CURRENT_USER, place, 'NukeOnDelete') or any(
                _setting(root, POLICIES, 'NoRecycleFiles') for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE)):
            return False                    # Windows was told to delete files for good
        most = _setting(winreg.HKEY_CURRENT_USER, place, 'MaxCapacity')         # in MB
    except (OSError, TypeError, ValueError):
        return False
    return most is None or most * 2 ** 20 > files.size(there)


def throw(path):
    """OSError when it isn't in the Recycle Bin after that."""
    if not os.path.isabs(path) or not os.path.isfile(path):
        raise OSError(f'Not a file: {path}')
    source = ctypes.create_unicode_buffer(path + '\0')      # it's a list of files, so it ends with two zeros
    do = _Operation(what=DELETE, source=ctypes.addressof(source), flags=FLAGS)
    why = _shell.SHFileOperationW(ctypes.byref(do))
    if why or do.aborted or os.path.lexists(path):
        raise OSError(f"Windows didn't delete it ({why})")
