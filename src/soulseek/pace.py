"""The one connection to Soulseek. It goes slowly on purpose, because Soulseek bans people who search or log in too often, and
trying again quickly makes a ban longer. These numbers and the waiting in Line are what keeps the owner from being banned.
Nobody may loosen them: no number gets smaller, and nothing goes around Line."""
import asyncio
import time

from .memory import DAY, Memory
from .network import BadLogin, Lost, Problem

SEARCH_GAP, LOGIN_GAP = 20, 60      # seconds
PAUSE = 35 * 60             # a ban takes 30 minutes
SOON = 10 * 60              # a connection that is lost within this time was lost right away


class Clock:
    """The only place that knows the time, so that the tests don't have to wait."""
    now = staticmethod(time.time)
    sleep = staticmethod(asyncio.sleep)


class Line:
    """Whoever wants something from Soulseek waits in here first. It knows nothing of tracks."""

    def __init__(self, state_file, login, network, clock, show, next_typed):
        """show(state, text, until): for the screen. next_typed(): whether something that the owner typed waits to be sent"""
        self._file, self._login, self._network, self.clock = state_file, login, network, clock
        self._show, self._next_typed = show, next_typed
        self.memory = self.net = None

    def begin(self, share, unfinished):
        """Before anything else, each time that it starts to work. Both are folders."""
        self.memory = Memory(self._file, self.clock.now())
        self._share, self._unfinished = share, unfinished
        self._losses, self._online_since = 0, 0
        self._connecting = asyncio.Lock()           # so that there is never more than one connection

    def left(self, since, gap):
        """Seconds until the gap is over, and never more than the gap."""
        return min(gap, max(0, since + gap - self.clock.now()))

    async def _hold(self, since, gap):
        since = min(since, self.clock.now())        # the clock of the PC may have been set back
        while left := self.left(since, gap):
            self.listen()
            await self.clock.sleep(min(left, .5))
        self.listen()

    async def sleep(self, seconds):
        await self._hold(self.clock.now(), seconds)

    def listen(self):
        trouble = self.net and self.net.trouble()
        if trouble == 'kicked':
            raise Problem('This Soulseek account was logged in somewhere else. Close that program, or use a second account.')
        if trouble:
            raise Lost

    async def online(self):
        async with self._connecting:
            if self.net:
                self.listen()
            else:
                await self._connect()

    async def _connect(self):
        since, gap = self.memory['pause']
        if left := self.left(since, gap):
            until = self.clock.now() + left
            clock = time.strftime('%H:%M', time.localtime(until))
            self._show('pausing', f'Soulseek closed the connection or could not be reached. It goes on at {clock}.', until)
            await self._hold(since, gap)
        self._show('connecting')
        await self._hold(self.memory['login'], LOGIN_GAP)
        login = self._login()
        if not login:
            raise BadLogin('Log in to Soulseek first.')
        self._online_since = self.clock.now()
        self.memory.save(login=self._online_since)
        self.net = self._network()
        try:
            await self.net.open(*login, self._share, self._unfinished)
        except BaseException:                       # also when it's cancelled: nobody may take half a connection for a real one
            await self.close()
            raise
        self._show('working')

    async def close(self):
        net, self.net = self.net, None
        if net:
            await net.close()

    def lost(self):
        """Trying again quickly is what gets people banned for longer."""
        now = self.clock.now()
        self._losses = self._losses + 1 if now - self._online_since < SOON else 1
        self.memory.save(pause=(now, PAUSE * min(self._losses, 2)))
        if self._losses > 2:
            raise Problem('Soulseek keeps closing the connection. Try again in a few hours.')

    async def turn(self, by_hand):
        """Until the next search may be sent. What the owner typed goes first."""
        while True:
            last = self.memory['search']
            await self._hold(last, SEARCH_GAP)
            if last != self.memory['search']:       # somebody else was faster
                continue
            if by_hand or not self._next_typed():
                return
            await self.sleep(.5)

    def sent_today(self, text):
        before = self.memory['searches'].get(text)
        return before if before and abs(self.clock.now() - before['when']) < DAY else None
