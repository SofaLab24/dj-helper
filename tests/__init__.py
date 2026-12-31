"""Start them from the main folder with: python -m unittest"""
import os
import sys
import tempfile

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
