"""What a playlist needs before a gig, and what an upgrade needs. Decides only, and changes nothing: run.py has it done.

what() decides what happens to a track, playlist() says it for a whole playlist, with its size and how long it takes, and goal() is
what the playlist should become.
"""
import os

from check import players
from check import realquality as q

from . import convert, copies

SMALL, BETTER, WHOLE = copies.SMALL, '320+', 'Lossless'      # the sounds to choose from
UPGRADE, SAME = 'upgrade', 'same'           # in the place of a sound: upgrade looks for better ones; same puts the best file you have into every playlist
COPY, HERE, LOOSE = 'copy', 'here', 'loose'     # where it goes. loose: a better version only goes to the new files
ENDINGS = {'mp3': '.mp3', 'aiff': '.aiff'}
LENGTH = 6 * 60             # seconds, for a track when nobody knows how long it is
LOSSLESS = 176400           # bytes a second of a 16-bit AIFF
LOGIN = 60                  # seconds before the first search, and for the last download
WORK = dict(mp3=.015, aiff=.002)    # seconds that it takes to convert a second of sound, for one of the workers


def what(r, goal, none=False, found=False, mine=False):
    """r: the result of the check. none: nobody has a better one, or the owner doesn't want it.
    found: it came from Soulseek for this, so a playlist that has to be lossless gets it as an AIFF. What the owner has stays a WAV or FLAC.
    A found MP3 320 is all right too, for a track that is bad.
    mine: a better file that the owner has already, see helps(). It takes the place of a track like a download, so it also becomes an AIFF
    -> 'find', 'ask', 'mp3', 'aiff', or '' when it goes along as it is"""
    if goal['sound'] == SAME:
        return 'aiff' if convert.into(r, False) == '.aiff' and not r.get('broken') else ''
    if mine and convert.lossless(r):
        return convert.into(r, goal['sound'] == SMALL)[1:]
    if goal['sound'] == UPGRADE:
        bad, small = q.state(r) in ('fake', 'low', 'broken'), q.state(r) == 'good' and q.bars(r) != '3'
        return 'find' if (bad or small and not found) and not none else ''
    lossless, no = r['claims'].endswith(' lossless'), players.refused(r, goal['player'], False)
    into = 'mp3' if goal['sound'] == SMALL or not lossless else 'aiff'
    gone = r['verdict'] in (q.MISSING, q.ERROR)
    if none:                                        # it doesn't get any better, but at least it plays, and is small when that's wanted
        return into if (no or lossless and goal['sound'] == SMALL) and not gone and not r.get('broken') else ''
    whole = goal['sound'] == WHOLE
    if q.bars(r) != '3' if whole and not (found and q.state(r) == 'good') else not q.good_enough(r):
        return 'ask' if q.state(r) == 'unsure' and (not whole or lossless and not found) else 'find'     # an MP3 is no use, sure or not
    if lossless and goal['sound'] == SMALL or no or whole and found and lossless and not r['claims'].startswith('AIF'):
        return into if lossless and not r.get('broken') else 'find'
    return ''


def picky(r, goal):
    """Whether only a lossless file is better than this one, like for an MP3 320, for one that may be good, or for a fake that sounds like a 320."""
    if goal['sound'] == WHOLE:
        return q.good_enough(r) or q.state(r) == 'unsure'
    return goal['sound'] == UPGRADE and (q.state(r) == 'good' or q.state(r) == 'fake' and not r['stops'] and r['level'] >= 320)


def useless(new, goal):
    """A file that somebody has. A lossless one gets converted, so the player doesn't matter for it."""
    return what(new, goal, found=True) == 'find' or not convert.lossless(new) and refused(new, goal)


def refused(new, goal):
    """Whether it's no use for an upgrade as it is, because it won't play."""
    return goal['sound'] == UPGRADE and players.refused(new, goal['player'])


def helps(r, new, goal, mine=False):
    """Whether new can take the place of r. mine: the owner has it already, so it has to be good for sure, and Lossless means lossless"""
    if mine and (q.state(new) != 'good' or goal['sound'] == WHOLE and q.bars(new) != '3'):
        return False
    if mine and convert.lossless(new):
        return True
    return not useless(new, goal) and not refused(new, goal) and (not picky(r, goal) or q.bars(new) == '3')


def settles(r, goal):
    """Whether nothing has to be searched because of this better version from before. An MP3 is no reason not to look for a lossless one."""
    return what(r, goal, found=True) != 'find' and (goal['sound'] != WHOLE or q.bars(r) == '3')


def goal(settings, playlist, changed=None):
    """What this playlist should become: what it had the last time, or the last one of all, with what was changed now. Lossless is only for the
    playlist it was chosen for, because it's large and takes long. MP3 320 is always a copy, because it would put a worse file in the place
    of a lossless one."""
    g = dict(sound=BETTER, player=settings.get('player'), into=COPY)
    goals = settings.get('goals')
    own, last = isinstance(goals, dict) and goals.get(playlist), settings.get('goal')
    if not own and isinstance(last, dict) and last.get('sound') == WHOLE:
        last = {**last, 'sound': BETTER}
    for more in (own or last, changed):
        g.update(more if isinstance(more, dict) else {})
    return dict(sound=g['sound'] if g['sound'] in (SMALL, BETTER, WHOLE) else BETTER, player=g['player'] if g['player'] in list(players.PLAYERS) else '',
                into=HERE if g['into'] == HERE and g['sound'] != SMALL else COPY)


def upgrade(settings, library):
    """The goal of an upgrade. library: whether there are playlists to put it into"""
    return {**goal(settings, None), 'sound': UPGRADE, 'into': HERE if library else LOOSE}


def same(settings):
    """The goal of putting the best file of a track into every playlist."""
    return {**goal(settings, None), 'sound': SAME, 'into': HERE}


def kind(goal):
    """What a copy for it is called."""
    if goal['sound'] == WHOLE:
        return f"{goal['player']} lossless".strip()
    return SMALL if goal['sound'] == SMALL else goal['player'] or copies.ANY


def choices(kind):
    """The other way around: what was chosen for a copy of this kind. An MP3 320 doesn't say for which player."""
    if kind == SMALL:
        return dict(sound=SMALL, into=COPY)
    player = kind.removesuffix('lossless').strip()
    return dict(sound=WHOLE if player != kind else BETTER, player='' if kind == copies.ANY else player, into=COPY)


def turned(r, path):
    """The result for a file that was converted from the one of r, without reading it. It isn't worth more than before."""
    small, rate, channels = path.lower().endswith('.mp3'), convert.rate_for(r['rate']), min(2, r['channels'])
    bits = 0 if small else 24 if r['bits'] > 16 else 16
    return {**r, 'path': path, 'claims': 'MP3 320' if small else 'AIFF lossless', 'kbps': 320 if small else round(rate * bits * channels / 1000),
            'rate': rate, 'channels': channels, 'bits': bits, 'problems': [],
            **(dict(verdict=q.OK, level=320) if small and q.good_enough(r) else {})}       # a WAV that sounds like a 320 is honest as one


def playlist(tracks, goal, found, kept, yours=lambda r, goal: None, made=lambda path, ending: []):
    """tracks: the results of all tracks. found(path): the result for a better version that is there already, or None.
    kept(path): whether the owner kept the old one, so nothing better is wanted.
    yours, made: like in Api._yours() and Api._made_from()
    -> tracks: path and what happens to each of them, and too when a file of the owner takes its place: the other files that leave their playlists for it, size: bytes of the whole playlist afterwards, seconds: about how long it takes.
    A better version that isn't there yet counts as an MP3 320, or as a 16-bit AIFF when lossless ones are looked for first. That's
    rather too large, but nobody wants to find out while exporting to the stick."""
    import soulseek             # here, because it takes long to load, and api.py needs this file from the start
    rows, size, searches, work = [], 0, 0, 0
    for r in {os.path.normcase(r['path']): r for r in tracks}.values():     # one that is in it twice counts once
        do = what(r, goal)
        if do == 'find' and kept(r['path']):
            do = what(r, goal, none=True)
        rows.append(dict(path=r['path'], do=do))
        if do == 'find':
            if mine := yours(r, goal):
                new, _, same = mine
                do = what(new, goal, found=True, mine=True)
                stays = {os.path.normcase(p) for p in (made(new['path'], ENDINGS[do]) if do in ENDINGS else [new['path']])}      # what goes in is in its own playlists already
                rows[-1]['too'] = [p for p in dict.fromkeys([*same, *([new['path']] if do else [])]) if os.path.normcase(p) not in stays and not kept(p)]
            new = mine[0] if mine else found(r['path'])
            if not mine and (not new or not settles(new, goal)):
                searches += 1
                size += int((r['seconds'] or LENGTH) * (40000 if goal['sound'] == SMALL else LOSSLESS))
                continue
            r, do = new, do if mine else what(new, goal, found=True)
        size += convert.will_take(r, do == 'mp3') if do in ENDINGS else r['size']
        work += r['seconds'] * WORK.get(do, 0)
    seconds = searches * soulseek.SEARCH_GAP + (LOGIN if searches else 0) + work / max(1, q.WORKERS / 2)
    return dict(tracks=rows, size=size, seconds=round(seconds))
