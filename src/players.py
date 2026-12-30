"""Which files a CDJ or XDJ plays, from "Supported file formats" in the manuals."""

# the highest kHz, and the lossless types it plays besides WAV and AIFF
HIGH = 96, ('FLAC', 'Apple Lossless')
BOTH = 48, ('FLAC', 'Apple Lossless')
FLAC = 48, ('FLAC',)
BASIC = 48, ()
PLAYERS = {             # in the order of the list on the page
    'CDJ-3000X': HIGH, 'CDJ-3000': HIGH, 'CDJ-2000NXS2': HIGH, 'CDJ-1500X': BOTH, 'CDJ-2000NXS': BASIC,
    'CDJ-900NXS': BASIC, 'CDJ-2000': BASIC, 'CDJ-900': BASIC, 'CDJ-850': BASIC, 'CDJ-350': BASIC,
    'OPUS-QUAD': HIGH, 'OMNIS-DUO': BOTH, 'XDJ-AZ': HIGH, 'XDJ-1000MK2': BOTH, 'XDJ-1000': BASIC, 'XDJ-700': BASIC,
    'XDJ-XZ': FLAC, 'XDJ-RX3': FLAC, 'XDJ-RX2': BASIC, 'XDJ-RX': BASIC, 'XDJ-RR': BASIC, 'XDJ-R1': BASIC}
NO_32_KHZ = 'CDJ-3000X', 'CDJ-3000', 'CDJ-1500X', 'OPUS-QUAD', 'OMNIS-DUO', 'XDJ-AZ'      # as MP3 or AAC
ENDINGS = {'MP3': ('mp3',), 'AAC': ('m4a', 'aac', 'mp4'), 'Apple Lossless': ('m4a', 'mp4'), 'WAV': ('wav',),
           'AIFF': ('aif', 'aiff'), 'FLAC': ('flac', 'fla')}


def _problem(player, kind, ending, rate, bits, extensible):
    """-> what it is, text, sure. Only the first one: another type of file also solves the rest."""
    limit, types = PLAYERS[player]
    small = kind in ('MP3', 'AAC')
    khz = f'{rate / 1000:g} kHz'
    if not small and kind not in ('WAV', 'AIFF', *types):
        return kind, f"{kind} doesn't play on {{}}", True
    if not small and bits not in (0, 16, 24):
        return f'{bits}-bit {kind}', f"{bits}-bit {kind} doesn't play on {{}}", True
    if rate > (48 if small else limit) * 1000:
        return khz, f'{khz} is too high for {{}}', True
    if rate < 44100 and (not small or rate == 32000 and player in NO_32_KHZ):
        return khz, f'{khz} is too low for {{}}', True
    if rate not in (32000, 44100, 48000, 88200, 96000) and rate > 32000:
        return khz, f"{khz} doesn't play on {{}}", True
    if ending not in ENDINGS[kind]:
        return f'{kind} called .{ending}', f'{kind} called .{ending} might not play on {{}}', False
    if extensible:
        return f'Oddly saved {kind}', f'Some players refuse the way this {kind} was saved', False
    if rate < 32000:
        return khz, f'{khz} might not play on {{}}', False


def problems(kind, ending, rate, bits=0, extensible=False):
    """What stops a file from playing. The players are their places in PLAYERS, and go where the text has {}.
    short: only what is wrong with the file, like "32-bit WAV", for the list.

    bits is 0 when it isn't known or doesn't matter. Each player is in one problem at most.
    """
    found = {}
    for i, player in enumerate(PLAYERS):
        problem = _problem(player, kind, ending, rate, bits, extensible)
        if problem:
            found.setdefault(problem, []).append(i)
    return [dict(short=short, text=text, sure=sure, players=players) for (short, text, sure), players in found.items()]


def refused(r, player, sure=True):
    """Whether it won't play for sure on this player, or on any of them when none is chosen. Not sure: it might not.
    r: the result of the check"""
    return any((p['sure'] or not sure) and (not player or list(PLAYERS).index(player) in p['players']) for p in r['problems'])
