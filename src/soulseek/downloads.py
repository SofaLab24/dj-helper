"""Gets one file from the people who have it, and puts it into its folder.

The only files it ever deletes are its own unfinished downloads."""
import asyncio
import contextlib
import os
import re
import shutil
import uuid

import files

from . import choosing
from .network import Problem

NEXT, WAITING = 10, 10      # seconds until the next person is asked too, and how many may be asked at once
GIVE_UP, NOBODY = 60, 160   # seconds without a start: after the last one was asked, and for the whole track
STILL = 30                  # for a download that stands still
PATIENT = 5                 # people who are asked for a lossless file, before one with an MP3 is next
DOWNLOADS = 5               # tracks at once
UNFINISHED = 'DJ Helper unfinished'
OURS = re.compile(r'djhelper-[0-9a-f]{32}\.\w+(\.part)?')     # what a download is called in there, and what is made from it


class Downloads:
    """Asks people for a file, follows whoever sends first, and takes the others back."""

    def __init__(self, line):
        self._line = line

    def begin(self, folder):
        """Each time that it starts to work. folder: where good files go"""
        self._folder = os.path.abspath(folder)
        self.unfinished = os.path.join(self._folder, UNFINISHED)
        self._places = DOWNLOADS                    # free ones, one for each track
        self._busy, self._needed = set(), {}        # who was asked for something, and how many bytes are still to come

    async def download(self, track, files, tries):
        """Asks the first one, and every NEXT seconds one more, because many people have a queue. Whoever sends first is
        followed to the end and the others are taken back. -> the file and where it is, or None: then look who is left"""
        while not self._places or all(f.user in self._busy for f in files):
            track.update(state='waiting', text='Waiting for a free download place')
            await self._line.sleep(.5)
        self._places -= 1
        asked, seen, here = {}, set(), None         # asked: file -> path, transfer
        try:
            await self._line.online()
            os.makedirs(self.unfinished, exist_ok=True)
            begun = last = due = self._line.clock.now()
            while True:
                now = self._line.clock.now()
                for file, (path, transfer) in list(asked.items()):
                    state, got = self._line.net.progress(transfer)
                    if state == 'failed':
                        tries['failed'].add((file.user, file.path))
                        await self._take_back(asked, [file])
                        due = now
                    elif got or state == 'done':
                        tries.update(count=tries['count'] + 1, lossless=tries['lossless'] + choosing.is_lossless(file), waited=0)
                        others = [f for f in asked if f != file]
                        tries['taken_back'].update(others)
                        await self._take_back(asked, others)
                        if await self._follow(track, file, path, transfer):
                            here = path
                            return file, path
                        tries['failed'].add((file.user, file.path))
                        return None
                free = [f for f in files if f not in seen and f.user not in self._busy]
                waited = tries['waited'] + now - begun
                if waited >= NOBODY or now - last >= GIVE_UP or not asked and not free:
                    tries['waited'] = waited
                    tries['failed'].update((f.user, f.path) for f in asked)
                    return None
                if free and now >= due and len(asked) < WAITING:
                    file = free[0]
                    if sum(map(choosing.is_lossless, seen)) >= PATIENT:      # or time runs out before anybody is asked for an MP3
                        file = next((f for f in free if not choosing.is_lossless(f)), file)
                    self._room(file.size)
                    seen.add(file)
                    self._busy.add(file.user)
                    path = self.place(choosing.parts(file.path)[1])
                    asked[file] = path, None
                    asked[file] = path, await self._line.net.download(file, path)
                    last, due = now, now + NEXT
                track.update(state='downloading', text=f'Asked {len(asked)} people, waiting for the first to start'
                             if len(asked) > 1 else 'Waiting for the download to start')
                await self._line.sleep(.5)
        finally:
            try:
                await self._take_back(asked, list(asked), here)
            finally:                                # also when it's cancelled in here, or a place would be gone
                self._places += 1

    async def _take_back(self, asked, files, keep=None):
        """Side by side, because one can take seconds. Stopping waits for it: until then a file may be in use."""
        async def one(file):
            path, transfer = asked[file]
            if transfer:
                await self._line.net.drop(transfer)
            if path != keep:
                self.delete(path)
            del asked[file]
            self._busy.remove(file.user)
        if files:
            work = asyncio.gather(*map(one, files))
            try:
                await asyncio.shield(work)
            finally:
                await asyncio.wait([work], timeout=10)

    async def _follow(self, track, file, path, transfer):
        """-> whether all of it is here"""
        self._room(file.size)
        moved, had = self._line.clock.now(), 0
        try:
            while True:
                state, got = self._line.net.progress(transfer)
                if state != 'running':
                    return state == 'done'
                if got > had:
                    moved, had = self._line.clock.now(), got
                    self._needed[path] = max(0, file.size - got)
                    track.update(text=f'Downloading {min(99, got * 100 // file.size)}%')
                elif self._line.clock.now() - moved >= STILL:
                    return False
                await self._line.sleep(.5)
        finally:
            self._needed.pop(path, None)

    def _room(self, size):
        if shutil.disk_usage(self.unfinished).free < sum(self._needed.values()) + size + 5e8:
            raise Problem('The disk is almost full.')

    def place(self, ending):
        """-> where an unfinished file can be"""
        return os.path.join(self.unfinished, f'djhelper-{uuid.uuid4().hex}{ending}')

    def keep(self, path, name):
        """path: what was downloaded, or what was made from it. name: a path that gives it its name"""
        stem = os.path.splitext(choosing.safe_name(name, max(20, min(120, 240 - len(self._folder)))))[0]
        ext = os.path.splitext(path)[1]
        n = 1
        while True:
            new = os.path.join(self._folder, f'{stem} ({n}){ext}' if n > 1 else stem + ext)
            try:
                if not os.path.exists(new):
                    files.patiently(os.rename, path, new)       # on Windows this never replaces a file
                    return new
            except FileExistsError:
                pass
            n += 1

    def delete(self, path):
        """Only ever a download of our own, or what was made from it."""
        if os.path.dirname(path) == self.unfinished and OURS.fullmatch(os.path.basename(path)):
            with contextlib.suppress(OSError):
                files.patiently(os.remove, path)

    def sweep(self):
        """Also what was left behind when the PC went off in the middle of a download."""
        with contextlib.suppress(OSError):
            for name in os.listdir(self.unfinished):
                if OURS.fullmatch(name):
                    self.delete(os.path.join(self.unfinished, name))
            os.rmdir(self.unfinished)               # only works when it's empty
