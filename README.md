# Real Quality Checker

Finds tracks whose real quality is lower than the file claims, e.g. a YouTube rip saved as MP3 320.
Files are only read, never changed.

**Use it:** double-click `run.bat`, or drop a folder on it. Needs Python 3.10+; the first run installs the rest.

- **FAKE** - replace it.
- **CHECK** - suspicious but not certain. Click it and look at the spectrogram.
- **OK** - nothing suspicious found.

Click a track for its spectrogram, double-click to play, right-click to show it in Explorer.

Command line: `.venv\Scripts\python realquality.py --cli "D:\Music" --csv report.csv`

## How it works

Lossy encoders cut everything above a certain frequency (about 16 kHz at 128k, 19 at 192k, 20 at 320k).
Converting to a higher bitrate can't bring that back. The tool samples 16 parts of each track and looks for
that wall in the 30% of moments with the most treble. Averaging the whole track causes false alarms, because
a genuine 320 also drops *quiet* highs above 16 kHz.

## What it can't see

- **YouTube Opus audio converted to MP3 320.** Both stop at 20 kHz, so it shows as OK. As FLAC/WAV it is usually caught.
- Edits and bootlegs built from lossy samples can be flagged even if they are the best version that exists.

Tests: `.venv\Scripts\python test_realquality.py`
