"""Makes the line you search for to download a track again, like "Artist - Title"."""
import os
import re
import unicodedata
from functools import lru_cache

NOBODY = {'', 'various', 'various artists', 'va', 'unknown', 'unknown artist', 'artista'}
JUNK = re.compile(r'''[(\[{]\s*(?:(?:official|music|lyrics?|video|audio|visuali[sz]er|hd|hq|4k|\d{2,3}\s*kbps
    |free\s*(?:dl|d/l|download|dwnl)|original\s+mix)\s*)+[)\]}]''', re.I | re.X)
COPY = re.compile(r'(?<=\S)(?:(?<!-\d\d)-\d{1,2}|\s\(\d{1,2}\))\s*$')
# A YouTube id has 11 characters. The mix of letters and digits tells it apart from a word like [Bonus_Track].
ID = re.compile(r'\s*\[(?:\d{6,}|(?=[^\]]*(?:[a-z][A-Z]|\d[A-Za-z_-]))[\w-]{11})\]\s*$')
KEY = re.compile(r'\s+-\s+\d{1,2}[AB]\s+-\s+\d{2,3}\s*$', re.I)
NUMBER = re.compile(r'^\s*(?:\d{1,2}-(?=\d))?(?:\d{1,4}(?:\s*\.(?!\d)|\s+-\s|-(?!\d))|0\d{1,3}\s)\s*')
SIDE = re.compile(r'^\s*[A-H]\d?\s+-\s+(?=.*\S\s+-\s)')       # of a record: "A - Artist - Title"

MIXES = frozenset('original extended mix version feat ft featuring'.split())     # these say little: the length tells the versions apart


def spaced(text):
    """Punctuation turned into spaces. That also means that no word starts with a -, which would exclude it."""
    return ' '.join(''.join(c if unicodedata.category(c)[0] in 'LNM' else ' '
                            for c in unicodedata.normalize('NFC', text)).split())


@lru_cache(2 ** 15)          # the answers to a search are sorted again each time that there are new ones
def words(text):
    """To compare: without accents, capitals and the apostrophe in "don't"."""
    text = unicodedata.normalize('NFKD', re.sub("['’‘`´]", '', text)).casefold()
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return frozenset(spaced(text.translate(str.maketrans('øłđı', 'oldi'))).split())


def _drop(what, text, instead=''):
    """Without it, unless that leaves nothing to search for."""
    rest = what.sub(instead, text)
    return rest if re.search(r'\w', rest) else text


def _tidy(text):
    text = _drop(JUNK, re.sub(r'[\s\x00-\x1f]+', ' ', unicodedata.normalize('NFKC', text)), ' ')
    text = re.sub(r'\s+', ' ', text)
    return re.sub(r' -(?: -)+ ', ' - ', text).strip(' -') or text.strip()


def _from_file(path):
    text = os.path.splitext(os.path.basename(path))[0]
    before = None
    while text != before:                   # they come in any order, like "[1487168740]-2"
        before = text
        for what in (COPY, ID, KEY):
            text = _drop(what, text)
    text = text.replace('_', ' ')
    if ' ' not in text:
        text = text.replace('+', ' ')
    return _tidy(_drop(SIDE, _drop(NUMBER, text)).replace('--', ' - '))


def search_name(path, artist='', title=''):
    """The artist and title are the tags in the file. Without them it has to come from the file name."""
    artist, title = _tidy(artist), _tidy(_drop(NUMBER, title))
    if re.sub(r'[./]', '', artist).lower() in NOBODY:
        return title if ' - ' in title else _from_file(path)
    if not title:
        return _from_file(path)
    if re.match(re.escape(artist) + r'\s*[-–—]\s', title, re.I):
        return title
    return f'{artist} - {title}'
