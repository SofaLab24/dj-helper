# For developers

[Back to the guide](README.md)

Python 3.12 or newer on Windows. `build.bat` makes the `.venv` with everything in it, and puts `DJ Helper.exe` in the main folder.

```
.venv\Scripts\python src\app.py                                       the window, without building
.venv\Scripts\python -m unittest                                      the tests
.venv\Scripts\python src\realquality.py "D:\Music" --csv report.csv   check a folder from the command line
.venv\Scripts\python docs\pictures.py                                 draw the pictures of this guide again
```

Turn on the hook that stops pushes to `main` once per clone: `git config core.hooksPath .githooks`

## Where things are

- `src/` - the app:
  - `app.py`, `ui.html` - the window
  - `realquality.py` - the analysis and command line
  - `rekordbox.py` - reads the playlists from a copy of the rekordbox library
  - `players.py` - which files each CDJ and XDJ plays
  - `names.py` - turns tags and file names into the lines of a saved list
  - `soulseek.py` - looks for better versions on Soulseek, with [aioslsk](https://github.com/JurgenR/aioslsk)
  - `replace.py` - compares a new file with the old one and puts the new track into the same playlists. Nothing else changes the rekordbox library. The new rows look like the ones from [rekordbox-edit](https://github.com/jviall/rekordbox-edit)
- `tests/` - they make their own audio, their own rekordbox library and a pretend Soulseek. `test_window.py` tries the page in Edge, without opening a window
- `docs/` - this guide. [How the window is designed](design.md) says where new things go and how they look
- `.github/workflows/` - runs the tests when the code changes, and builds the releases
- `CLAUDE.md` and `.claude/` - instructions for Claude

## How it finds fakes

MP3 and similar formats cut everything above a certain height: about 16 kHz at 128k, 19 at 192k and 20 at 320k. Saving at a higher bitrate can't bring that back. The app takes 16 samples of 3 seconds from each track and looks for that wall.

It only looks at the 30% of moments with the most treble. A real 320 also drops *quiet* highs above 16 kHz, so the average of a whole track would cause false alarms.

## Making a change

Every [issue](https://github.com/SofaLab24/dj-helper/issues) is built on its own `feature/` branch and gets to `main` through a pull request with green tests. The page of this guide that it changes is part of the same pull request.

## Making a release

Open [Release](https://github.com/SofaLab24/dj-helper/actions/workflows/release.yml), press **Run workflow** and choose what kind of version it is:

- **patch** - only fixes (1.2.3 becomes 1.2.4)
- **minor** - new features (1.2.3 becomes 1.3.0)
- **major** - a big change (1.2.3 becomes 2.0.0)

The release shows up a few minutes later, with the .exe and a list of what was merged since the last one.
