"""What the app remembers, and where its files go."""
import contextlib
import os
import winreg

import files

SETTINGS = os.path.join(os.environ.get('APPDATA', os.path.dirname(os.path.abspath(__file__))), 'DJ Helper', 'settings.json')


def beside(name):
    """Something else that the app remembers, next to the settings."""
    return os.path.join(os.path.dirname(SETTINGS), name)


def load():
    return files.load(SETTINGS)


def save(**changes):
    files.save(SETTINGS, **changes)


def new_files():
    """Where found and converted tracks go: in the Music folder of Windows, which can be anywhere."""
    return _in_windows('My Music', 'Music')


def old_files():
    """Where they went before. Copies that were made then are still there."""
    return _in_windows('{374DE290-123F-4565-9164-39C4925E467B}', 'Downloads')


def _in_windows(key_name, usual):
    folder = ''
    with contextlib.suppress(OSError), winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
        folder = os.path.expandvars(winreg.QueryValueEx(key, key_name)[0])
    return os.path.join(folder if os.path.isdir(folder) else os.path.join(os.path.expanduser('~'), usual), 'DJ Helper')
