# DJ Helper

Finds tracks whose real quality is lower than the file claims, e.g. a YouTube rip saved as MP3 320.
Files are only read, never changed.

**Use it:** download the .exe from the [newest release](https://github.com/SofaLab24/dj-helper/releases/latest), open it and choose a folder,
or drop a folder on the .exe. Nothing else needs installing on Windows 11. If Windows says it protected your PC,
click **More info > Run anyway**. It says that about every small program without a paid certificate.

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
- `build.bat` - makes the .exe on your own PC (needs Python 3.12 or newer)
- `test_realquality.py` - tests: `.venv\Scripts\python test_realquality.py`
- `.github/workflows/` - runs the tests on every push, and builds the releases
- `.githooks/` - stops pushes straight to `main`. Turn it on once per clone: `git config core.hooksPath .githooks`
- `CLAUDE.md` and `.claude/` - instructions for Claude

## Releasing

Each issue is built on its own `feature/` branch and gets to `main` through a pull request with green tests. When it feels like a new version, open
[Release](https://github.com/SofaLab24/dj-helper/actions/workflows/release.yml), press **Run workflow** and choose what kind of version it is:

- **patch** - only fixes (1.2.3 becomes 1.2.4)
- **minor** - new features (1.2.3 becomes 1.3.0)
- **major** - a big change (1.2.3 becomes 2.0.0)

That builds the .exe. The release shows up a few minutes later with it and a list of what was merged since the last one.

What's planned is in the [issues](https://github.com/SofaLab24/dj-helper/issues).
