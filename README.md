# DJ Helper

Finds tracks whose real quality is lower than the file claims, e.g. a YouTube rip saved as MP3 320, and shows which of
your rekordbox playlists they are in. Your tracks and your rekordbox library are only read, never changed.

**Use it:** download the .exe from the [newest release](https://github.com/SofaLab24/dj-helper/releases/latest), open it and press **Check my rekordbox library**.
The playlists are on the left, with the number of fake and not sure tracks in each. Click one to see its tracks. With a lot of playlists, type part of the name in the box above them.
For downloads that aren't in rekordbox yet, press **Choose a folder** or drop a folder on the .exe.

- **Fake** - replace it.
- **Not sure** - suspicious but not certain. Look and listen first.
- **Fine** - nothing suspicious found.
- **Missing** - rekordbox knows this track, but the file is gone.

Click a track to see where its sound stops, play it, or show it in its folder.
Click a column title to sort by name, date added or real quality; click again to reverse. Search looks in the names.
**Save list** saves the tracks on screen to a text file and opens it. There is one track per line, like `Artist - Title`, ready to copy into a search.
The names come from the tags in the file. Without tags they come from the file name, so check those lines before you search.

To get a list of the tracks worth replacing, click a playlist (or stay on **Whole library**), choose for example **Below 320k** next to the search box and press **Save list**.
It goes by how good a track really is: a fake WAV that is as good as a 320k MP3 isn't in the list, and an honest 128k MP3 is.
Missing tracks and ones that can't be judged always stay in it.

The tab **Won't play** shows the tracks that a CDJ or XDJ refuses, and why. Choose your player next to the search box. Red tracks won't play on it, and yellow ones might not.
The quality you chose doesn't count there.

## What it needs

Windows 11, and rekordbox 6 or 7 for the playlists. Nothing else needs installing.

- Windows may say it protected your PC. Click **More info > Run anyway**. It does that with small programs it hasn't seen often.
- The app finds the rekordbox library by itself, also if you moved it. If it doesn't, choose the `master.db` file at the bottom of the start screen.
- An update of rekordbox can change how it saves the library. The app then says that it can't read it, and folders still work.
- Intelligent playlists aren't shown, because rekordbox only saves their rules.

Command line: `.venv\Scripts\python src\realquality.py "D:\Music" --csv report.csv`

## How it works

Lossy encoders cut everything above a certain frequency (about 16 kHz at 128k, 19 at 192k, 20 at 320k).
Converting to a higher bitrate can't bring that back. The tool samples 16 parts of each track and looks for
that wall in the 30% of moments with the most treble. Averaging the whole track causes false alarms, because
a genuine 320 also drops *quiet* highs above 16 kHz.

## What it can't see

- **YouTube Opus audio converted to MP3 320.** Both stop at 20 kHz, so it shows as fine. As FLAC/WAV it is usually caught.
- Edits and bootlegs built from lossy samples can be flagged even if they are the best version that exists.
- **Won't play** only checks the files. A USB stick can also fail because of how it is formatted or exported.

## Code

- `src/` - the app:
  - `app.py`, `ui.html` - the window
  - `realquality.py` - the analysis and command line
  - `rekordbox.py` - reads the playlists from a copy of the rekordbox library
  - `players.py` - which files each CDJ and XDJ plays
  - `names.py` - turns tags and file names into the lines of a saved list
- `tests/` - run them with `.venv\Scripts\python -m unittest`
- `build.bat` - makes the .exe on your own PC (needs Python 3.12 or newer)
- `.github/workflows/` - runs the tests when the code changes, and builds the releases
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
