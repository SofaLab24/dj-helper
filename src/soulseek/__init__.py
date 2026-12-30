"""Finds better versions of tracks on Soulseek, and new tracks that the owner types in: search, download, check, and take
the next one while it is a fake.

There is no window here, api.py starts it and asks status(). It goes slowly on purpose, because Soulseek bans
people who search or log in too often. The only files it ever deletes are its own unfinished downloads.

finder.py    does the work: what is searched and downloaded when
pace.py      the pauses in between, which keep Soulseek from banning the owner
downloads.py asks people for a file, follows whoever sends first, and deletes what is no use
choosing.py  which files are the right track, and which one is tried first
network.py   the connection to Soulseek
memory.py    what is still known after the app was closed
login.py     the name and password, in the Windows Credential Manager

The names below are the ones that the rest of the app uses. It loads slowly, so api.py and gig/plan.py import it only when they need it.
"""
from .choosing import TYPES
from .finder import Finder
from .login import forget_login, load_login, save_login
from .pace import SEARCH_GAP
