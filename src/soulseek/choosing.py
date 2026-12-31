"""Which of the files that people have is the right track, and which one to try first. It only looks at names and at what people
say about their files. If a file really is good, only the check can tell."""
import os
import re
import unicodedata
from collections import Counter, defaultdict, namedtuple
from functools import lru_cache

from check import names
from check import realquality as q

LOSSLESS = ('.flac', '.wav', '.aiff', '.aif')
TYPES = ('.mp3', *LOSSLESS)
TOGETHER = 3                # how many seconds may be between two files of the same version
VERSIONS = set('''remix remixed rmx rework edit live instrumental acapella acappella accapella cappella karaoke cover
    bootleg mashup flip dub vip'''.split())
MIXES = set('original extended mix version feat ft featuring'.split())     # these say little: the length tells them apart
WHICH = VERSIONS | MIXES | set('radio club clean dirty explicit intro outro short long part pt demo remaster remastered acoustic'.split())    # worth keeping in a name
SCENE = re.compile(r'-(?:WEB|VINYL|CD[RSM]?|PROMO)(?:-\w*)*$')
SIDE = re.compile(r'^\s*[A-H]\d{1,2}(?:[.)]\s*|\s+-\s+(?=.*\s-\s))')           # of a record: "A1. Title"

File = namedtuple('File', 'user path size kbps seconds free queue speed')     # one answer to a search
Version = namedtuple('Version', 'name seconds files')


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


def shorter(line):
    """Less to search for: without (brackets), feat. and "Original Mix". A (Somebody Remix) stays, it's another track."""
    line = re.sub(r'\([^()]*\)|\[[^\[\]]*\]', lambda m: m[0] if words(m[0]) & VERSIONS else ' ', line)
    line = re.sub(r'(?<!\d\s)\b(?:feat|ft|featuring)\b[^()\[\]]*?(?=\s-\s|[(\[]|$)', ' ', line, flags=re.I)
    line = re.sub(r'[\s-]*\b(?:original|extended)\s+(?:mix|version)\b', ' ', line, flags=re.I)
    return re.sub(r'\s+', ' ', line).strip(' -')


def looser(line):
    """Only the first of several artists, because people write the others in many ways."""
    artist, *title = re.split(r'\s[-–—]\s', line, maxsplit=1)
    first = re.split(r'\s*,\s+|\s+(?:[&+/,]|x|vs\.?|and|with)\s+', artist.strip(), maxsplit=1, flags=re.I)[0]
    return f'{first} - {title[0]}' if title and first else line


def parts(path):
    name = re.split(r'[\\/]', path)[-1]
    return os.path.splitext(name)[0], os.path.splitext(name)[1].lower()


def promises(file, limit):
    """Whether it says that it's good enough. Only the check knows if that's true."""
    ext = parts(file.path)[1]
    return ext in TYPES and file.size > 0 and not (ext == '.mp3' and file.kbps and file.kbps < limit)


def fits(file, line, whole, seconds, limit):
    """line: what was searched for. whole: the full name of the track, which says if it should be a remix."""
    stem = parts(file.path)[0]
    name, title = words(stem), words(re.split(r'\s[-–—]\s', line, maxsplit=1)[-1])
    return (promises(file, limit)
            and title <= name and words(line) <= words(file.path)
            and not name & VERSIONS - words(whole)
            and not (seconds and file.seconds and abs(file.seconds - seconds) > 5))


def is_lossless(file):
    return parts(file.path)[1] in LOSSLESS


def order(file, seconds, small=False):
    """Lossless files first, or MP3s when it has to be small. Then who is likely to send it soon."""
    away = abs(file.seconds - seconds) if seconds and file.seconds else 6
    return is_lossless(file) == small, not file.free, file.queue, away, -file.speed


def kind(file):
    ext = parts(file.path)[1]
    if ext == '.mp3':
        return f'MP3 {min(file.kbps, 320)}' if file.kbps else 'MP3'
    return 'AIFF' if ext == '.aif' else ext[1:].upper()


@lru_cache(2 ** 15)
def _readable(path):
    """The name of a file without track numbers, underscores and what else people put around it."""
    stem = parts(path)[0]
    stem = re.sub(SCENE.pattern, '', stem, flags=0 if ' ' in stem else re.I)       # not from "Artist - Spider-Web"
    return names.search_name((SIDE.sub('', stem) or stem) + '.x')


@lru_cache(2 ** 15)
def _plain(name, searched):
    """Only "Artist - Title (Joe Remix)": without labels, websites, the album and the number on it. But never without a word of the search."""
    text = re.sub(r'\[([^\[\]]*)\]|\{([^{}]*)\}', lambda m: f' ({m[1] or m[2]})' if words(m[0]) & (WHICH | searched) else ' ', name)
    text = re.sub(r'[\s(-]*\bwww\.[\w.-]+\)?|\(\s*[\w-]+\.(?:com|org|net)\s*\)', ' ', text, flags=re.I)
    text = re.sub(r'\(\s*original(?:\s+(?:mix|version))?\s*\)|\boriginal\s+mix\s*$', ' ', text, flags=re.I)
    text = re.sub(r'^\s*\d{1,2}-\d\d\s+(?=\S)', '', text)
    text = [' '.join(p.split()) for p in re.split(r'(?:\s+[-–—]+)+\s+', f' {text} ') if p.strip(' -–—')]
    number = max((i for i in range(1, len(text) - 1) if re.fullmatch(r'\d{1,3}(?:-\d{1,3})?', text[i])), default=None)
    if number:                                      # "Artist - Album - 02 - Title", or "Album - 02 - Artist - Title"
        less = text[number + 1:] if len(text) - number > 2 else [text[0], text[-1]]
    else:
        less = [text[0], re.sub(r'^(?:\d-\d\d|0\d)[.\s]+(?=\S)', '', text[-1])] if len(text) > 1 and re.match(r'(?:\d-\d\d|0\d)[.\s]+\S', text[-1]) else text
    less = ' - '.join(less if words(' '.join(text)) & (VERSIONS | searched) <= words(' '.join(less)) else text)
    return less if words(less) else name


@lru_cache(2 ** 15)
def _unnumbered(name):
    """Without a number before or after it, which can be from a record or the tempo. Only true when others leave it out."""
    return re.sub(r'^(?:[A-H]?\d{1,4}[\s.-]+)+', '', name), re.sub(r'\s+\d{2,3}$', '', name)


def _called(names, files, searched, extra):
    """What a version is called: like most people write it, and with the artist if somebody does."""
    plain = [_plain(n, searched) for n in names]
    there = {n.casefold() for n in plain}
    plain = [next((less for less in _unnumbered(n) if less != n and less.casefold() in there), n) for n in plain]
    same, exact = Counter(n.casefold() for n in plain), Counter(plain)
    name = max(exact, key=lambda n: (searched <= words(n), ' - ' in n, same[n.casefold()], not (n.islower() or n.isupper()), len(extra(n)), exact[n], n))
    if ' - ' not in name and (missing := searched - words(name)):       # then a folder has the artist, like "Artist - Album"
        folders = [p.replace('_', ' ') for f in files for p in re.split(r'[\\/]', f.path)[:-1]]
        artists = Counter(a for p in folders for a, *album in [re.split(r'\s+[-–—]\s+', p.strip())] if missing <= words(a) and (album or missing == words(a)))
        name = f'{artists.most_common(1)[0][0]} - {name}' if artists else name
    return name


def _artist(typed, found):
    """The words of the artist in what was typed. Only those may be missing in the name of a file, when a folder has them:
    in "Artist - Title\\Artist - Other.mp3" it's the title, so that's another track. found: words of all names"""
    parts = re.split(r'\s[-–—]\s', typed, maxsplit=1)
    if len(parts) > 1:
        return words(parts[0])
    searched = words(typed)
    first = Counter(frozenset(words(name.split(' - ')[0]) & searched) for name, own in found if searched <= own and ' - ' in name)
    return first.most_common(1)[0][0] if first else None


def versions(files, typed):
    """Sorts the answers to a search by hand: every Version is the same recording, from all who have it. Most people first.
    Together are files of about the same length with the same words like "remix", unless their names say different things."""
    searched, line = words(typed), [w for part in spaced(typed).split() for w in words(part)]
    found = [(f, name, words(name)) for f in files for name in [_readable(f.path)]
             if parts(f.path)[1] in q.AUDIO and f.size]
    artist = _artist(typed, [(name, own) for _, name, own in found])

    def fitting(own):
        missing = searched - own
        return not missing or missing != searched and (missing <= artist if artist is not None else missing == set(line[:len(missing)]))

    def extra(name):                                # "Joe" in "Title (Joe Remix)", without a label or a year in brackets
        less = re.sub(r'\([^()]*\)|\[[^\[\]]*\]', lambda m: m[0] if words(m[0]) & (VERSIONS | {'mix'}) else ' ', name)
        return frozenset('remix' if w in ('rmx', 'remixed') else w for w in words(less) - searched - MIXES)

    facts = [(f, name, frozenset(own), extra(name)) for f, name, own in found if fitting(own)]
    common = Counter((f.seconds, more) for f, _, _, more in facts)
    groups, near, called = [], defaultdict(list), defaultdict(set)      # group: seconds, extra words, files, names
    for f, name, own, more in sorted(facts, key=lambda x: (not x[0].seconds, -common[x[0].seconds, x[3]])):
        kinds = more & VERSIONS                     # the most common ones come first, so the others can join them
        if f.seconds:
            near_by = [g for s in range(f.seconds - TOGETHER, f.seconds + TOGETHER + 1) for g in near[kinds, s]
                       if more <= groups[g][1] or more >= groups[g][1]]
            group = min(near_by, key=lambda g: abs(groups[g][0] - f.seconds), default=None)
        else:                                       # without a length only the name is left, and it has to be clear
            group = next(iter(called[own])) if len(called[own]) == 1 else near[own, 0][0] if near[own, 0] else None
        if group is None:
            group = len(groups)
            groups.append((f.seconds, more, [], []))
            near[kinds if f.seconds else own, f.seconds].append(group)
        if f.seconds:
            called[own].add(group)
        groups[group][2].append(f)
        groups[group][3].append(name)

    return sorted((Version(_called(names, files, searched, extra), seconds, files) for seconds, _, files, names in groups),
                  key=lambda v: (-len({f.user for f in v.files}), v.name, v.seconds))


def matching(before, now, busy):
    """Which version from before each of the new ones is, or None. before, now: the files of each version. The one with the most
    files in common, but first those in busy that have all their files in it: something was done with these, so they have to stay."""
    had = defaultdict(list)
    for old, files in enumerate(before):
        for f in files:
            had[f.user, f.path].append(old)
    shared = Counter((new, old) for new, files in enumerate(now) for f in files for old in had.get((f.user, f.path), ()))
    result, taken = [None] * len(now), set()
    for new, old in sorted(shared, key=lambda pair: (not (pair[1] in busy and shared[pair] == len(before[pair[1]])), -shared[pair], pair[1], pair[0])):
        if result[new] is None and old not in taken:
            result[new] = old
            taken.add(old)
    return result


def safe_name(path, longest=120):
    """A name that Windows accepts, from a path that a stranger typed."""
    stem, ext = parts(path)
    stem = ''.join('-' if c in '<>:"/\\|?*' else c for c in stem if unicodedata.category(c)[0] != 'C')
    stem = stem.strip(' .')[:longest].strip(' .') or 'track'
    if re.fullmatch(r'(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[0-9¹²³])\s*(\..*)?', stem, re.I):
        stem = '_' + stem
    return stem + ext
