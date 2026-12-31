"""Start them from the main folder with: python -m unittest, or side by side with run.py

The folder says what a test does:
unit           tests one piece by itself, and everything around it is pretended. No audio, no library, no other program
integration    tests several pieces together: real audio files, a small rekordbox library, or a search from start to finish on a pretend Soulseek
ui             opens the page in Edge with a pretend app behind it, clicks and types, and looks at what the page shows and asks for
pretend/ and sounds.py are what they share."""
import os
import sys
import tempfile
import traceback

# the files of the app import each other by their bare names, like the .exe does
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))

from unittest import mock

import settings
from library import bin

# No test may ever reach the real settings, also when it forgets to choose another place for them
_home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
settings.SETTINGS = os.path.join(_home.name, 'app', 'settings.json')
# Nor the real Recycle Bin. Those of bin.py put a pretend one here
bin._shell = mock.Mock(**{f'{name}.side_effect': AssertionError('a test wanted to use the real Recycle Bin') for name in ('SHFileOperationW', 'SHQueryRecycleBinW')})


def alone(*_, **more):
    """In place of everything that a unit test may not do. It ends the whole run, because the app would go on after an error."""
    traceback.print_stack()
    print('A unit test made audio, a library or a new process. It belongs in tests/integration', file=sys.stderr, flush=True)
    os._exit(1)


if os.environ.get('TESTS') == 'unit':       # from run.py
    import multiprocessing.process
    import subprocess

    import av
    from sqlcipher3 import dbapi2
    av.open = dbapi2.connect = subprocess.Popen.__init__ = multiprocessing.process.BaseProcess.start = alone
