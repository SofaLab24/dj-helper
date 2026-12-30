"""The quality check - finds tracks whose real audio quality is lower than the file claims.

This is the analysis and the command line; app.py is the window.
Usage: python src/realquality.py folder [--csv out.csv] [--all]

Audio files are only ever read, never modified.
"""
import argparse
import contextlib
import csv
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

import av
import numpy as np

from names import search_name
from players import problems

AUDIO = ('.mp3', '.wav', '.flac', '.aiff', '.aif', '.m4a', '.aac', '.ogg', '.opus', '.wma')
WORKERS = max(1, min(12, (os.cpu_count() or 4) // 2))   # leave room for DJ software
N = 4096                    # FFT size
BAND = 250                  # Hz per analysis band
SPOTS, SPOT_SEC = 16, 3.0   # parts of the track that get sampled
NO_WALL = 22.05
CUT = 3                     # seconds that have to be missing before a track counts as cut off
UNKNOWN = 0x7ef00000        # bytes. Programs that don't know the length yet write about this much or more
# sound that stops at or below this kHz: what it looks like, and the MP3 bitrate it is worth
LOOKS = ((16.4, '~128k', 128), (17.6, '~160k', 160), (19.3, '~192k', 192), (19.6, '~256k', 256),
         (20.6, '~320k / Opus', 320), (99, 'full range', 320))

FAKE, CHECK, OK, ERROR, MISSING = 'FAKE', 'CHECK', 'OK', 'ERROR', 'MISSING'
ORDER = {FAKE: 0, CHECK: 1, ERROR: 2, OK: 3}


# ---------------------------------------------------------------- analysis

def _samples(frame):
    """Always two rows, because a stereo MP3 can have a few mono frames in it."""
    a = frame.to_ndarray()
    if a.dtype == np.uint8:
        a = (a.astype('f4') - 128) / 128
    elif a.dtype.kind == 'i':
        a = a.astype('f4') / np.iinfo(a.dtype).max
    if not frame.format.is_planar:
        a = a.reshape(-1, len(frame.layout.channels)).T
    return (a[:2] if len(a) > 1 else np.repeat(a, 2, 0)).astype('f4')


def _frames(container, stream):
    """Decoded audio without the damaged bits. Many MP3s end in a scrap of old tag data, which isn't audio."""
    for packet in container.demux(stream):
        try:
            frames = packet.decode()
        except av.error.InvalidDataError:
            continue
        yield from frames


def _read(container, stream, seconds):
    got, n, want = [], 0, seconds * stream.codec_context.sample_rate
    for frame in _frames(container, stream):
        got.append(_samples(frame))
        n += got[-1].shape[1]
        if n >= want:
            break
    return np.concatenate(got, 1) if got else np.zeros((2, 0), 'f4')


def _bands(x, sr):
    """Level (dB) per moment and per 250 Hz band. Mid+side, so stereo tricks can't cancel out."""
    count = x.shape[1] // N
    if not count:
        return np.zeros((0, 88), 'f4')
    w = np.hanning(N).astype('f4')
    mid, side = x.mean(0), (x[0] - x[1]) / 2
    power = sum(np.abs(np.fft.rfft(c[:count * N].reshape(count, N) * w)) ** 2 for c in (mid, side))
    db = 10 * np.log10(power / (w.sum() / 2) ** 2 + 1e-16)
    band = (np.fft.rfftfreq(N, 1 / sr) // BAND).astype(int)
    out = np.full((count, 88), -160, 'f4')
    for b in range(min(88, band.max() + 1)):
        out[:, b] = db[:, band == b].mean(1)
    return out


def measure(bands):
    """Find the 'wall' lossy encoders leave: a sudden drop to nothing above some frequency.

    Only the 30% of moments with the most treble are judged. Even a genuine 320 drops
    quiet highs above 16 kHz, but its loud hits still reach 20 kHz; a transcode's never do.
    """
    bands = bands[bands[:, 40:56].mean(1) > -95]        # skip silence
    if len(bands) < 30:
        return None
    treble = bands[:, 52:60].mean(1)
    bands = bands[treble >= np.percentile(treble, 70)]
    below = (bands[:, :-4] + bands[:, 1:-3]) / 2
    above = (bands[:, 3:-1] + bands[:, 4:]) / 2
    drop = (below - above)[:, 40:]                      # walls from 10 kHz up
    # Take the lowest big drop, not the biggest: clipping in loud tracks sprays faint noise
    # above the real wall, which leaves a second (often bigger) drop at 20 kHz.
    row = np.arange(len(drop))
    big = drop > 26
    at = np.where(big.any(1), big.argmax(1), drop.argmax(1))
    for _ in range(3):                                  # step to the steepest point of that drop
        up = np.minimum(at + 1, drop.shape[1] - 1)
        at = np.where(drop[row, up] > drop[row, at], up, at)
    wall = np.where(drop[row, at] > 18, (at + 42) * BAND / 1000, NO_WALL)
    return dict(wall=wall, p50=float(np.percentile(wall, 50)), p75=float(np.percentile(wall, 75)),
                shelf=float(np.median(below[row, at + 40])),
                residue=float(np.median(bands[:, 82:86].mean(1))))


def looks_like(khz):
    return next(name for limit, name, _ in LOOKS if khz <= limit)


def level(lossless, kbps, codec, verdict, khz):
    """What the track is really worth, as an MP3 bitrate."""
    heard = next(worth for limit, _, worth in LOOKS if khz <= limit)
    claimed = next((worth for b, worth in ((300, 320), (240, 256), (180, 192), (150, 160)) if kbps >= b), 128)
    if lossless:
        return heard
    if codec == 'mp3':
        return claimed if verdict == OK else min(heard, claimed)
    return max(heard, claimed) if verdict == OK else heard      # the others do more with the same bitrate


def judge(lossless, kbps, m, codec=''):
    """-> verdict, cutoff kHz, looks like, reason"""
    if lossless:
        cut = m['p50']
        if cut > 20.6:
            return OK, cut, looks_like(cut), ''
        if m['residue'] > -115 or m['p75'] > 20.6:
            return CHECK, cut, looks_like(cut), 'There is faint sound above that, so it is a loud conversion or an edit made from lossy samples'
        return FAKE, cut, looks_like(cut), 'Lossless file made from a lossy source'
    cut = m['p75']
    need = next((k for b, k in ((300, 19.6), (240, 19.0), (180, 17.9), (150, 16.9)) if kbps >= b), 0)
    if not need or codec == 'opus':
        return OK, cut, looks_like(cut), 'Low bitrate, but honest about it' if not need else ''
    reach = float((m['wall'] >= need).mean())
    if reach >= .13:
        return OK, max(cut, need), 'as claimed', ''
    if reach >= .08:
        return CHECK, cut, looks_like(cut), f'It only rarely reaches {need:g} kHz'
    if m['shelf'] < -90:
        return CHECK, cut, looks_like(cut), 'There is very little treble in this track, so it is hard to tell'
    return FAKE, cut, looks_like(cut), f'Never really gets above {cut:.1f} kHz'


def should_reach(lossless, kbps):
    """Roughly how high (kHz) a genuine file of this kind goes."""
    if lossless:
        return 22.0
    return next((k for b, k in ((300, 20.0), (240, 19.5), (180, 18.7), (150, 17.2)) if kbps >= b), 16.0)


def result(path, verdict, reason=''):
    """level 0: nobody knows what it is worth. search: what to search for to download it again.
    problems: why some players won't play it. kbps: what the file says, also for a lossless one. seconds 0: nobody knows how long
    it is. bits 0: it isn't lossless.
    stops: the second at which the sound ends too early. 0: the track is complete, or nobody can tell"""
    return dict(path=path, verdict=verdict, claims='', cutoff=0.0, expected=0.0, looks='', level=0, reason=reason,
                search=search_name(path), problems=[], kbps=0, seconds=0, stops=0, rate=0, channels=0, bits=0)


def state(r):
    """The mark of a track, everywhere in the app: 'broken' (gone or can't be read), 'fake' (it isn't what it says, or stops in the
    middle), 'unsure', 'low' (honest, but below 320) or 'good'. r: the result of the check"""
    if r['verdict'] in (MISSING, ERROR):
        return 'broken'
    if r['stops'] or r['verdict'] == FAKE:
        return 'fake'
    return 'unsure' if r['verdict'] == CHECK else 'good' if r['level'] >= 320 else 'low'


def good_enough(r):
    """For a gig, which is another question than the mark: a WAV that sounds like a 320 is a fake, and still good enough."""
    return r['verdict'] not in (MISSING, ERROR) and not r['stops'] and r['level'] >= 320


def bars(r):
    """What it's worth, whatever the file says: '3' lossless, '2' 320, '1' less, '' when there is nothing to hear.
    With a q in front when that isn't sure. A track that stops in the middle isn't worth more than '1'."""
    if r['verdict'] in (MISSING, ERROR):
        return ''
    if r['stops']:
        return '1'
    if r['verdict'] == OK and r['claims'].endswith(' lossless'):
        return '3'
    return ('q' if r['verdict'] == CHECK else '') + ('2' if r['level'] >= 320 else '1')


def _tag(name, *places):
    """OGG and Opus keep their tags in the stream. One with unreadable letters is as good as none."""
    return next((v for tags in places for k, v in tags.items()
                 if k.lower() == name and v.strip() and not re.search('[\ud800-\udfff\ufffd]', v)), '')


def _parts(path):
    """What a WAV is made of: name, size, and the file at the place where that part begins. Decoding hides this."""
    with contextlib.suppress(OSError, struct.error), open(path, 'rb') as f:
        at = 12
        for _ in range(50):                     # an odd file has no end of them
            f.seek(at)
            name, size = struct.unpack('<4sI', f.read(8))
            yield name, size, f
            at += 8 + size + size % 2


def _extensible(path):
    """Whether a WAV has the "extensible" kind of header."""
    return next((f.read(2) == b'\xfe\xff' for name, _, f in _parts(path) if name == b'fmt '), False)


def _missing(path, a_second):
    """How many seconds of sound a WAV has less than it says. FFmpeg doesn't tell. a_second: bytes"""
    return next(((f.tell() + size - os.path.getsize(path)) / a_second for name, size, f in _parts(path)
                 if name == b'data' and size < UNKNOWN), 0)


def _end(path, start=0, a_second=0):
    """The second at which the sound ends, without decoding it. a_second: bytes, when the size counts too"""
    end = size = 0
    with contextlib.suppress(av.error.FFmpegError), av.open(path) as c:
        if start:
            c.seek(int(start * 1e6))
        for p in c.demux(c.streams.audio[0]):
            size += p.size
            if p.pts is not None and p.duration:
                end = max(end, float((p.pts + p.duration) * p.time_base))
    return max(end, size / a_second if a_second else 0)


def _length(path, container, says, a_second):
    """-> how long the track should be, and at which second it stops when that is too early, otherwise 0"""
    if container == 'wav':
        missing = _missing(path, a_second) if a_second else 0
        return (says + missing, says) if missing > CUT and says + missing > 10 else (says, 0)
    if says * a_second >= UNKNOWN:
        return _end(path), 0
    if says <= 10 or says - _end(path, says - 5) <= CUT:
        return says, 0
    # Without a length in the file, FFmpeg guesses one from the size. Then all of that size is there
    end = _end(path, a_second=a_second if container in ('mp3', 'aac') else 0)
    return says, end if says - end > CUT else 0


def _facts(path, container, cc, codec):
    """What players.problems wants to know."""
    kind, bits = 'This file type', 0
    if codec.startswith('pcm'):
        kind = {'wav': 'WAV', 'aiff': 'AIFF'}.get(container, kind)
        bits = 32 if codec.startswith('pcm_f') else int((re.findall(r'\d+', codec) or [8])[0])     # no number: A-law
    elif codec == 'opus':
        kind = 'Opus'
    elif container == 'ogg' or codec == 'vorbis':
        kind = 'OGG'
    elif codec.startswith('wma'):
        kind = 'WMA'
    elif codec in ('flac', 'alac'):
        kind, bits = {'flac': 'FLAC', 'alac': 'Apple Lossless'}[codec], cc.bits_per_raw_sample
    elif codec in ('mp3', 'aac'):
        kind = codec.upper()
    return kind, os.path.splitext(path)[1][1:].lower(), cc.sample_rate, bits, kind == 'WAV' and _extensible(path)


def analyze(path):
    r = result(path, ERROR)
    try:
        av.logging.set_level(av.logging.PANIC)
        with av.open(path) as c:
            s = c.streams.audio[0]
            r['search'] = search_name(path, *(_tag(t, c.metadata, s.metadata) for t in ('artist', 'title')))
            cc = s.codec_context
            sr, codec = cc.sample_rate, cc.name.replace('float', '')
            lossless = codec.startswith('pcm') or codec in ('flac', 'alac')
            kbps = round((cc.bit_rate or c.bit_rate or 0) / 1000)
            ext = os.path.splitext(path)[1][1:].upper()
            r['claims'] = f'{ext} lossless' if lossless else f'{ext} {kbps}'
            r['expected'], r['kbps'] = should_reach(lossless, kbps), kbps
            facts = _facts(path, c.format.name, cc, codec)
            r.update(problems=problems(*facts), rate=sr, channels=cc.channels, bits=facts[3])
            r['seconds'], r['stops'] = _length(path, c.format.name, (c.duration or 0) / 1e6, (cc.bit_rate or 0) / 8)
            duration = r['stops'] or r['seconds']
            if duration > SPOTS * SPOT_SEC * 1.5:
                parts = []
                for i in range(SPOTS):
                    c.seek(int(duration * (i + .5) / SPOTS * 1e6))
                    # the first samples after a seek are decoder warm-up
                    parts.append(_bands(_read(c, s, SPOT_SEC)[:, 2500:], sr))
                bands = np.concatenate(parts)
            else:
                bands = _bands(_read(c, s, 120), sr)
        if sr < 44100:
            r.update(verdict=CHECK, reason=f'Low sample rate ({sr} Hz)')
            return r
        if not len(bands):
            raise ValueError('too short or damaged')
        m = measure(bands)
        if m is None:
            r.update(verdict=CHECK, reason='Too short or too quiet to judge')
            return r
        r['verdict'], r['cutoff'], r['looks'], r['reason'] = judge(lossless, kbps, m, codec)
        r['level'] = level(lossless, kbps, codec, r['verdict'], r['cutoff'])
    except Exception as e:
        r.update(reason=f"This file could not be read ({getattr(e, 'strerror', None) or e})", problems=[], seconds=0, stops=0)
    return r


def find_audio(root):
    if os.path.isfile(root):
        return [root]
    return [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs
            if f.lower().endswith(AUDIO) and not f.startswith('._')]


def _alone(path):
    """In a process of its own, so that a crash of the decoder says which file it was."""
    try:
        with ProcessPoolExecutor(1) as pool:
            return pool.submit(analyze, path).result()
    except BrokenProcessPool:
        return result(path, ERROR, 'Corrupt file: crashed the decoder')


def scan(paths, stop=None):
    """Yield a result per path as they finish. A damaged file can crash the decoder, and with it all processes. It's one of those that
    were being read then, and no more than 2 * WORKERS + 1 are handed out at a time. So only the next few are read alone."""
    left, alone = dict.fromkeys(paths), False       # in their order
    while left:
        some = list(left)[:2 * WORKERS + 1 if alone else None]
        with (ThreadPoolExecutor if alone else ProcessPoolExecutor)(min(WORKERS, len(some))) as pool:
            try:
                jobs = []
                with contextlib.suppress(BrokenProcessPool):        # it can crash before all of them are in
                    for p in some:
                        jobs.append(pool.submit(_alone if alone else analyze, p))
                for job in as_completed(jobs):
                    if isinstance(job.exception(), BrokenProcessPool):
                        continue
                    r = job.result()
                    del left[r['path']]
                    yield r
                    if stop and stop.is_set():
                        return
            finally:                    # also when nobody wants the rest
                pool.shutdown(cancel_futures=True)
        if stop and stop.is_set():
            return
        alone = not alone


def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, ['verdict', 'path', 'claims', 'looks', 'cutoff', 'reason', 'stops'], extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def sort_key(r):
    return ORDER[r['verdict']], r['cutoff'], r['path'].lower()


def spectrogram(path, width, height):
    """Whole track as a height x width image in grey, 0-22 kHz. Loud is black."""
    size, columns, buf, have = 2048, [], [], 0
    w = np.hanning(size).astype('f4')
    with av.open(path) as c:
        s = c.streams.audio[0]
        sr = s.codec_context.sample_rate
        hop = max(size, int((c.duration or 0) / 1e6 * sr / width))
        for frame in _frames(c, s):
            buf.append(_samples(frame).mean(0))
            have += len(buf[-1])
            while have >= hop:
                x = np.concatenate(buf)
                n = min(4, hop // size)
                p = np.abs(np.fft.rfft(x[:n * size].reshape(n, size) * w)) ** 2
                columns.append(10 * np.log10(p.mean(0) / (size / 4) ** 2 + 1e-16))
                buf, have = [x[hop:]], len(x) - hop
    if not columns:
        raise ValueError('no audio')
    img = np.array(columns).T
    hz = np.linspace(22000, 0, height)
    rows = (hz / (sr / 2) * (len(img) - 1)).round().astype(int).clip(0, len(img) - 1)
    cols = np.linspace(0, img.shape[1] - 1, width).round().astype(int)
    img = img[rows][:, cols]
    img[hz > sr / 2] = -np.inf          # a low sample rate has nothing up there
    return (255 * (1 - ((img + 115) / 80).clip(0, 1))).astype('u1')


def main():
    ap = argparse.ArgumentParser(description='Find tracks whose real quality is lower than claimed.')
    ap.add_argument('folder')
    ap.add_argument('--csv', help='save every result to this CSV file')
    ap.add_argument('--all', action='store_true', help='also print the OK files')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    rows = sorted(scan(find_audio(a.folder)), key=sort_key)
    for r in rows:
        if a.all or r['verdict'] != OK or r['stops']:
            cut = f"  (stops after {r['stops']:.0f} of {r['seconds']:.0f} seconds)" if r['stops'] else ''
            print(f"{r['verdict']:5}  {r['cutoff']:5.1f} kHz  {r['claims']:14} looks {r['looks']:13} {os.path.basename(r['path'])}{cut}")
    print('\n' + ', '.join(f"{sum(r['verdict'] == v for r in rows)} {v}" for v in ORDER))
    if a.csv:
        write_csv(a.csv, rows)


if __name__ == '__main__':
    main()
