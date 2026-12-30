"""The Soulseek login. It's in the Windows Credential Manager, never in a file."""
import ctypes
from ctypes import wintypes


class _Credential(ctypes.Structure):
    _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD), ('TargetName', wintypes.LPWSTR),
                ('Comment', wintypes.LPWSTR), ('LastWritten', wintypes.FILETIME), ('BlobSize', wintypes.DWORD),
                ('Blob', ctypes.c_void_p), ('Persist', wintypes.DWORD), ('AttributeCount', wintypes.DWORD),
                ('Attributes', ctypes.c_void_p), ('TargetAlias', wintypes.LPWSTR), ('UserName', wintypes.LPWSTR)]


LOGIN = 'DJ Helper Soulseek'
_windows = ctypes.WinDLL('advapi32', use_last_error=True)
_windows.CredWriteW.argtypes = [ctypes.POINTER(_Credential), wintypes.DWORD]
_windows.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                               ctypes.POINTER(ctypes.POINTER(_Credential))]
_windows.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_windows.CredFree.argtypes = [ctypes.c_void_p]


def save_login(name, password, target=LOGIN):
    blob = password.encode('utf-16-le')
    keep = ctypes.create_string_buffer(blob, len(blob))
    c = _Credential(Type=1, TargetName=target, BlobSize=len(blob), Blob=ctypes.cast(keep, ctypes.c_void_p),
                    Persist=2, UserName=name)           # a normal password, on this PC only
    if not _windows.CredWriteW(c, 0):
        raise ctypes.WinError(ctypes.get_last_error())


def load_login(target=LOGIN):
    """-> name, password, or None"""
    found = ctypes.POINTER(_Credential)()
    if not _windows.CredReadW(target, 1, 0, found):
        return None
    try:
        c = found.contents
        return c.UserName, ctypes.string_at(c.Blob, c.BlobSize).decode('utf-16-le')
    finally:
        _windows.CredFree(found)


def forget_login(target=LOGIN):
    _windows.CredDeleteW(target, 1, 0)
