"""Start them from the main folder with: python -m unittest, or side by side with fast.py

There are three kinds, and each class says which one it is:
quick    only looks at numbers, names and small text files. That's every class that says nothing
slow     makes audio files or a rekordbox library, starts other programs, or needs more than a few seconds: kind = 'slow'
window   opens the page in Edge. That's every Page in window/"""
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


def quick(*_, **more):
    """In place of everything that a quick test may not do. It ends the whole run, because the app would go on after an error."""
    traceback.print_stack()
    print("A quick test made audio, a library or a new process. Put kind = 'slow' into its class", file=sys.stderr, flush=True)
    os._exit(1)


if os.environ.get('TESTS') == 'quick':      # from fast.py
    import multiprocessing.process
    import subprocess

    import av
    from sqlcipher3 import dbapi2
    av.open = dbapi2.connect = subprocess.Popen.__init__ = multiprocessing.process.BaseProcess.start = quick
