"""The connection to Soulseek. The only file that uses aioslsk."""
import asyncio
import contextlib
import logging
import os
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from .choosing import File


class Lost(Exception):
    """The connection is gone, or Soulseek says that we are banned."""


class Problem(Exception):
    """Something only the owner can solve, as a sentence for the screen."""


class BadLogin(Problem):
    """Solved by logging in again."""


def _free_port(usual):
    """The usual port, or any other one when SoulseekQt already has it."""
    for port in (usual, 0):
        with contextlib.suppress(OSError), socket.socket() as s:
            s.bind(('0.0.0.0', port))
            return s.getsockname()[1]
    return usual


def _readers():
    """Reads the shared folder. Only two at a time, apart from the downloads, and it stops at once."""
    pool = ThreadPoolExecutor(2)
    pool.shutdown = partial(pool.shutdown, wait=False, cancel_futures=True)
    return pool


class Network:
    """The few things we need from aioslsk. It's only imported here, so nobody waits for it who doesn't use it."""

    def __init__(self):
        self._client, self._said, self._was_open = None, '', False

    @staticmethod
    def settings(name, password, share, folder):
        from aioslsk import settings as s
        shared = [s.SharedDirectorySettingEntry(path=share)] if share and os.path.isdir(share) else []
        return s.Settings.model_construct(      # without looking for settings in the environment
            credentials=s.CredentialsSettings(username=name, password=password),
            network=s.NetworkSettings(server=s.ServerSettings(reconnect=s.ReconnectSettings(auto=False)),
                                      listening=s.ListeningSettings(port=_free_port(60000), obfuscated_port=0),
                                      upnp=s.UpnpSettings(enabled=False)),
            shares=s.SharesSettings(download=folder, directories=shared),
            rooms=s.RoomsSettings(auto_join=False, private_room_invites=False))

    async def open(self, name, password, share, folder):
        from aioslsk import events
        from aioslsk.client import SoulSeekClient
        from aioslsk.exceptions import AuthenticationError
        logging.getLogger('aioslsk').setLevel(logging.CRITICAL + 1)     # it would log names and passwords
        self._client = c = SoulSeekClient(self.settings(name, password, share, folder), executor_factory=_readers)
        c.events.register(events.KickedEvent, self._kicked)
        c.events.register(events.AdminMessageEvent, self._announced)
        c.events.register(events.PrivateMessageEvent, self._message)
        try:
            async with asyncio.timeout(60):
                await c.start()
                await c.login()
        except AuthenticationError as e:
            if e.reason == 'INVALIDPASS':
                raise BadLogin('Soulseek says that the password is wrong.') from None
            if e.reason == 'INVALIDUSERNAME':
                raise BadLogin("Soulseek doesn't accept this name.") from None
            raise Lost from None
        except Exception:
            raise Lost from None
        self._was_open = True

    def _kicked(self, event):
        self._said = 'kicked'

    def _announced(self, event):
        if re.search(r'\bbann?ed\b', event.message, re.I):
            self._said = self._said or 'lost'

    def _message(self, event):
        if event.message.is_server_message():       # anybody else can write that too
            self._announced(event.message)

    def trouble(self):
        """-> '', 'kicked' or 'lost'. While it is only being opened, nothing can be lost yet"""
        return self._said or ('lost' if self._was_open and not self._client.session else '')

    async def close(self):
        if self._client:
            with contextlib.suppress(Exception):
                async with asyncio.timeout(3):
                    await self._client.stop()

    async def search(self, text):
        try:
            return await self._client.searches.search(text)
        except Exception:                           # it could not be sent
            raise Lost from None

    def answers(self, request):
        """What came since the last time."""
        from aioslsk.protocol.primitives import AttributeKey
        results, request.results = request.results, []
        found = []
        for r in results:
            for f in r.shared_items:                # the locked ones are in another list
                a = f.get_attribute_map()
                found.append(File(r.username, f.filename, f.filesize, a.get(AttributeKey.BITRATE, 0),
                                  a.get(AttributeKey.DURATION, 0), r.has_free_slots, r.queue_size, r.avg_speed))
        return found

    def forget(self, request):
        """Nothing comes for it anymore."""
        self._client.searches.remove_request(request)

    async def download(self, file, path):
        """Not started until it knows where to save: by itself it would use the name that the other one sent."""
        t = await self._client.transfers.download(file.user, file.path, paused=True)
        t.local_path = path
        await self._client.transfers.queue(t)
        return t

    def progress(self, transfer):
        """-> 'done', 'failed' or 'running', and how many bytes are here"""
        return ({'COMPLETE': 'done', 'FAILED': 'failed', 'ABORTED': 'failed'}.get(transfer.state.VALUE.name, 'running'),
                transfer.bytes_transfered)

    async def drop(self, transfer):
        with contextlib.suppress(Exception):
            # Cancelled while its file is being made, that file would only appear after we deleted it.
            for _ in range(20):
                if transfer.state.VALUE.name != 'DOWNLOADING' or os.path.exists(transfer.local_path):
                    break
                await asyncio.sleep(.05)
            await self._client.transfers.remove(transfer)
