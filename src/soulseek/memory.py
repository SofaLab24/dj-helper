"""What the search remembers after the app was closed: when it last searched and logged in, and what it found."""
import contextlib
import json

import files

from .choosing import File

DAY = 24 * 3600     # seconds
KEPT = 20           # how many searches by hand are kept for the day


class Memory(dict):
    """The state file: when it last searched and logged in, and what became of each track."""

    def __init__(self, path, now):
        super().__init__(search=0, login=0, pause=(0, 0), tracks={})
        self._path = path
        try:
            with files.patiently(lambda: open(path, encoding='utf-8')) as f:
                self.update(json.load(f))
        except FileNotFoundError:
            pass
        except (ValueError, TypeError):             # nobody knows how long ago it was, so be careful
            self.update(search=now, login=now)
        self.pop('searches', None)                  # from an older DJ Helper

    def save(self, **changes):
        """Next to the old one first, so that there is always a whole file."""
        self.update(changes)
        files.write(self._path, json.dumps(self))


class Answers(dict):
    """What searches by hand found in the last 24 hours: text -> when and files. So the same text shows them right away, also after
    closing the app."""

    def __init__(self, path, now):
        super().__init__()
        self._path = path
        with contextlib.suppress(OSError, ValueError, TypeError, KeyError):     # damaged: they are gone
            self.update({text: dict(when=a['when'], files=[self._file(f) for f in a['files']])
                         for text, a in files.read(path).items() if abs(now - a['when']) < DAY})

    @staticmethod
    def _file(f):
        if not all(map(isinstance, f, (str, str, *[int] * 6))):
            raise ValueError
        return File(*f)

    def keep(self, text, when, found):
        self.pop(text, None)
        self[text] = dict(when=when, files=found)
        for old in [t for t, a in self.items() if abs(when - a['when']) >= DAY] + list(self)[:-KEPT]:
            self.pop(old, None)
        with contextlib.suppress(OSError):          # then they are only there until the app closes
            files.write(self._path, json.dumps(self))
