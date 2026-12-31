"""The results of the checks, and what else there is to know about a file."""
import contextlib
import json
import os
import sys
import threading

import files
import settings

from . import realquality as q


def judges():
    """What decides how tracks are judged. Different in every version of the app, without a number to keep up to date."""
    here, names = os.path.dirname(os.path.abspath(__file__)), ('realquality.py', 'facts.py', 'players.py', 'names.py')
    return [files.stamp(p) for p in ([sys.executable] if hasattr(sys, 'frozen') else [os.path.join(here, n) for n in names])]


class Checked:
    """The results of earlier checks, and what the owner said about a track. It is only checked again when its file or the app has
    changed. The answers are in a file of their own, because they stay when the app changes."""

    def __init__(self):
        self._lock = threading.Lock()
        self._tracks, self._new = None, False   # path -> stamp of the file, result
        self._answers = None                    # path -> stamp of the file, 'good' or 'fake'

    def tracks(self):
        with self._lock:
            if self._tracks is None:
                self._judges, was = judges(), files.load(settings.beside('checked.json'))
                try:
                    self._tracks = dict(was['tracks']) if was['judges'] == self._judges else {}
                except (KeyError, TypeError, ValueError):       # nothing there yet, or damaged
                    self._tracks = {}
            return self._tracks

    def add(self, stamp, result):
        self._tracks[result['path']] = [stamp, dict(result)]    # a copy, because the list adds more to it
        self._new = True

    def save(self):
        """In one step, so there is never half a file."""
        with self._lock, contextlib.suppress(OSError):
            if self._new:
                self._new = False
                tracks = {p: t for p, t in self._tracks.copy().items() if os.path.isfile(p)}
                files.write(settings.beside('checked.json'), json.dumps(dict(judges=self._judges, tracks=tracks)))

    def result(self, path):
        """Of the check, for one file. It's only read when that isn't known yet."""
        now, known = files.stamp(path), self.tracks().get(path)
        if not now or not known or known[0] != now:
            known = now, list(q.scan([path]))[0]
            if known[1]['verdict'] not in (q.MISSING, q.ERROR):
                self.add(*known)
        return {**known[1], 'size': files.size(now), 'said': self.said(path)}

    # what the owner said

    def _said(self):
        with self._lock:
            if self._answers is None:
                self._answers = files.load(settings.beside('said.json'))
            return self._answers

    def _keep(self, **answers):
        """None takes one away."""
        self._said().update(answers)
        with contextlib.suppress(OSError):      # then it only counts until the app is closed
            files.save(settings.beside('said.json'), **answers)

    def said(self, path):
        """-> 'good', 'fake', or '' when there is no answer, or only one about an older version of the file"""
        was = self._said().get(os.path.normcase(path))
        now = was and files.stamp(path)
        return next((what for what in ('good', 'fake') if now and was == [now, what]), '')

    def say(self, path, what):
        """what: 'good', 'fake', or '' to take it back"""
        self._keep(**{os.path.normcase(path): [files.stamp(path), what] if what else None})

    def follow(self, before, now):
        """This file was moved, and is still the same."""
        a, b = os.path.normcase(before), os.path.normcase(now)
        if was := self._said().get(a):
            self._keep(**{a: None, b: was})


def saved_on(path):
    """When the file was saved here. Not the modified date: that changes when DJ software edits tags."""
    try:
        s = os.stat(path)
        return getattr(s, 'st_birthtime', s.st_ctime)
    except OSError:
        return 0


def about(path, r):
    """What the list wants to know about a file, besides the result of its check."""
    return dict(name=os.path.basename(path), date=saved_on(path), size=files.size(files.stamp(path)), state=q.state(r), bars=q.bars(r))
