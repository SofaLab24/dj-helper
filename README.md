# DJ Helper

Finds tracks whose real quality is lower than the file claims, e.g. a YouTube rip saved as MP3 320.
Files are only read, never changed.

**Use it:** open `DJ Helper.exe` and choose a folder, or drop a folder on the .exe.
Nothing else needs installing on Windows 11. If the .exe isn't there yet, run `build.bat` once (needs Python 3.10+).

- **Fake** - replace it.
- **Not sure** - suspicious but not certain. Look and listen first.
- **Fine** - nothing suspicious found.

Click a track to see where its sound stops, play it, or show it in its folder.
Click a column title to sort by name, date added or real quality; click again to reverse. Search looks in file and folder names.
**Save list** saves what is on screen, in the same order.

Command line: `.venv\Scripts\python realquality.py "D:\Music" --csv report.csv`

## How it works

Lossy encoders cut everything above a certain frequency (about 16 kHz at 128k, 19 at 192k, 20 at 320k).
Converting to a higher bitrate can't bring that back. The tool samples 16 parts of each track and looks for
that wall in the 30% of moments with the most treble. Averaging the whole track causes false alarms, because
a genuine 320 also drops *quiet* highs above 16 kHz.

## What it can't see

- **YouTube Opus audio converted to MP3 320.** Both stop at 20 kHz, so it shows as fine. As FLAC/WAV it is usually caught.
- Edits and bootlegs built from lossy samples can be flagged even if they are the best version that exists.

## Code

- `realquality.py` - the analysis and command line
- `app.py`, `ui.html` - the window
- `build.bat` - makes the .exe again after a change
- `test_realquality.py` - tests: `.venv\Scripts\python test_realquality.py`
- `CLAUDE.md` and `.claude/` - instructions for Claude

What's planned is in the [issues](https://github.com/SofaLab24/dj-helper/issues).
