# For developers

[Back to the guide](README.md)

Python 3.12 or newer on Windows. `build.bat` makes the `.venv` with everything in it, and puts `DJ Helper.exe` in the main folder. It needs internet every time, for [our PyAV](#a-new-version-of-pyav).

```
.venv\Scripts\python src\app.py                                       the window, without building
.venv\Scripts\python tests\run.py                                     the tests, side by side
.venv\Scripts\python tests\run.py unit                                only the unit tests, in a few seconds
.venv\Scripts\python tests\mistakes.py check/names                    small mistakes in one file, and which of them no test notices
.venv\Scripts\python src\report.py "D:\Music" --csv report.csv        check a folder from the command line
.venv\Scripts\python docs\pictures.py                                 draw the pictures of this guide again
```

## Where things are

- `src/` - the app. What everybody uses is at the top, and each part has a folder:
  - `app.py` - starts the window
  - `api.py` - does what the buttons ask for
  - `report.py` - the check on the command line
  - `tracks.py` - what is in the list, and what changes in it after an upgrade or an Undo
  - `activity.py` - remembers what the app did: upgrades, new tracks and gigs, and what went wrong
  - `settings.py` - where the settings are, and the folders for new files
  - `files.py` - saves the app's own files in one step, and other small things that several parts need
  - `check/` - listens to tracks and says how good they really are
    - `realquality.py` - listens to the sound and judges it, and draws the picture of a track
    - `facts.py` - what a file says about itself: tags, format and length. It also notices when the sound stops too early
    - `players.py` - which files each CDJ and XDJ plays
    - `names.py` - turns tags and file names into what the app searches for
    - `checked.py` - remembers the results of the checks, so that only new and changed tracks are checked again, and what you said about a track
  - `gig/` - gets a playlist ready for a gig
    - `plan.py` - decides what each track of a playlist needs before a gig, and says how large the playlist gets and how long that takes
    - `run.py` - does what `plan.py` decided, with the help of the others. An upgrade of single tracks runs through it too
    - `convert.py` - turns tracks into MP3 320 or AIFF, with PyAV and [mutagen](https://github.com/quodlibet/mutagen)
    - `copies.py` - makes the copy of a playlist and deletes it again. `_remove` in there is the only code that deletes finished music files for good
  - `library/` - the rekordbox library
    - `rekordbox.py` - reads the playlists from a copy of the rekordbox library
    - `old.py` - chooses which file of each track stays and which ones can go, and checks that again before each file. That's behind `Api.old_versions` and `Api.delete_old`
    - `bin.py` - puts an old version into the Recycle Bin, after `old.py` has checked it
    - `adding.py` - follows new tracks until they are in their playlist. They wait there for the download, and until rekordbox is closed. One that takes the place of an old track goes on as an upgrade
    - `versions.py` - finds all files of the same track, by what the app made or found for it, or by the name, the length and the sound. `versions.json` remembers what the sound and the owner said
    - `replace.py` - compares a new file with the old one, puts the new track into the playlists, and takes it out again. Nothing else changes the rekordbox library. The new rows look like the ones from [rekordbox-edit](https://github.com/jviall/rekordbox-edit)
  - `soulseek/` - everything about Soulseek, for upgrades and new tracks
    - `finder.py` - decides what is searched, downloaded and checked, and when
    - `pace.py` - makes the pauses that keep Soulseek from banning you
    - `downloads.py` - asks people for a file, follows whoever sends first, and deletes what is no use
    - `choosing.py` - decides which files are the right track, and which one to try first
    - `network.py` - the connection to Soulseek, with [aioslsk](https://github.com/JurgenR/aioslsk)
    - `memory.py` - what it still knows after the app was closed
    - `login.py` - keeps the name and password in the Windows Credential Manager
  - `window/` - the window itself. [How the window is designed](design.md) says where new things go. `app.py` puts these files together into one page
    - `index.html` - the icons, the parts of the window and the dialogs. A new file has to be named in here
    - `look.css` - the colours, and how everything looks apart from the export window
    - `gig.css` - how the export window looks
    - `basics.js` - what the window knows right now, small helpers, and the words for each track
    - `left.js` - follows the check, and shows the playlists and their copies
    - `list.js` - the tracks in the middle, with search, sorting and chips
    - `track.js` - the right side, with everything about one track
    - `upgrade.js` - **Upgrade**, **Undo**, and every answer: **Good**, **Fake**, **Use new** and **Keep old**
    - `gig.js` - the export window, from its settings to the finished copy
    - `new.js` - the search for new tracks, and adding them to a playlist
    - `activity.js` - **Activity**: what is running, what needs an answer, what is finished, and the line on the left
    - `start.js` - the Soulseek login, settings, buttons and keys, and what happens when the window opens. It has to be the last script
- `tests/` - [the tests](#the-tests), sorted by what they do:
  - `unit/` and `integration/` - with a folder for each one in `src/`, and the tests of the files at the top
  - `ui/` - one file for each part of the window. What they share is in its `world.py`
  - `pretend/` - what the others share: a pretend Soulseek, a small rekordbox library, and a playlist that needs something before a gig
  - `sounds.py` - makes the audio for the tests
  - `run.py` - runs them side by side, `mistakes.py` tries how good they are, and `__init__.py` keeps them away from your real files
- `docs/` - this guide, and `pictures.py`, which draws its pictures
- `vendor/` - for the parts of the .exe that others made. `ffmpeg.sh` builds an FFmpeg with only the audio parts, which goes into [our PyAV](#a-new-version-of-pyav). `licenses.py` lists the licenses of everything inside the .exe
- `.github/` - `workflows/` runs the tests and builds the releases and our PyAV, `ISSUE_TEMPLATE/problem.yml` is the form for problem reports, and `dependabot.yml` checks for updates to Python packages and GitHub Actions
- `CONTRIBUTING.md` and `SECURITY.md` - how to help, and how to report a security problem privately
- `AGENTS.md`, `CLAUDE.md`, `.agents/`, `.claude/` and `.gemini/` - instructions, roles and skills for coding agents

## The tests

The folder says what a test does:

- **Unit** tests check one piece by itself, and everything around it is pretended. They make no audio and no library: `tests\run.py unit`
- **Integration** tests check several pieces together, with real audio files, a small rekordbox library, or a whole search on a pretend Soulseek: `tests\run.py integration`
- **UI** tests open the page of the window in Edge, with a pretend app behind it. They click and type, and look at what the page shows and what it asks the app for: `tests\run.py ui`

No test goes through the whole .exe. A release only opens it once to see that it starts, and the rest is tried by hand.

`tests\run.py` runs the unit tests first. If one fails, it stops there. GitHub does the same, and gives the others to three computers. You can put names behind it, like `tests\run.py unit gig` or `tests\run.py ui/list`. When a unit test makes audio, opens a library or starts a program, the run stops and says that it belongs somewhere else.

A test is worth having when it fails for a mistake that somebody would notice in the app, and no other test does. So:

- Write it as a unit test if that can show the mistake. Take a real file, a library or the page only when the mistake can't be seen without them.
- Don't run the same steps again for another case that takes the same way through the code. One test with a table of cases is enough.
- Never let the result depend on how fast the computer is.
- Try a new one with `mistakes.py`. If a test can go and the same mistakes are still noticed, delete it.

A sound is only made once in each run of Python and copied after that, by `once` in `sounds.py`. All pages of a class open in one Edge, one after the other, by `run` in `ui/world.py`.

## How it finds fakes

MP3 and similar formats cut everything above a certain height: about 16 kHz at 128k, 19 at 192k and 20 at 320k. Saving at a higher bitrate can't bring that back. The app takes 16 samples of 3 seconds from each track and looks for that wall.

It only looks at the 30% of moments with the most treble. A real 320 also drops *quiet* highs above 16 kHz, so the average of a whole track would cause false alarms.

To find files that stop in the middle, it jumps to 5 seconds before the end that the file promises. If nothing is there, it reads the whole file to see where it stops. More than 3 seconds have to be missing.

## Making a change

See [How to help](../CONTRIBUTING.md) first if you want to send a pull request. Every [issue](https://github.com/SofaLab24/dj-helper/issues) is built on its own `feature/` branch and gets to `main` through a pull request with green tests. The page of this guide that it changes is part of the same pull request.

What to change for what:

- **A new player:** a line in `PLAYERS` in `check/players.py`, and the same line in the table of `wont-play.md`. The window gets its list from `PLAYERS`. Add the player to `NO_32_KHZ` too if its manual leaves out 32 kHz for MP3 and AAC, because no test can know that. `tests/unit/check/test_players.py` tells you what is missing: `test_the_table_in_the_guide_is_right` fails until the table fits, and the others until the lists in that file fit too.
- **A new file type:** its ending in `AUDIO` in `check/realquality.py`, and its name in `kind()` in `check/facts.py`. If it's lossless, `analyze()` in `realquality.py` has to know that. In `check/players.py`, `PLAYERS` says who plays it and `ENDINGS` how its files are called. If it isn't lossless, `_problem()` there needs it next to MP3 and AAC. FFmpeg has to be able to read it, and `vendor/ffmpeg.sh` lists what ours can read.
  - To put it into rekordbox, add its number to `TYPES` in `library/replace.py`.
  - To download it, add it to `LOSSLESS` in `soulseek/choosing.py`, or to `TYPES` there if it isn't lossless. The player doesn't matter for a lossless download, because `into()` in `gig/convert.py` makes an AIFF or an MP3 320 of it.
- **A new reason why a track won't play:** `_problem()` in `check/players.py`. **Get gig-ready** then converts the track or looks for a better one. The list doesn't show it.
- **A new problem with the sound:** `analyze()`, `state()`, `good_enough()` and `bars()` in `check/realquality.py`, and `what()` in `gig/plan.py`, which decides what happens to the track before a gig. For a new mark, the window needs its sign and words in `basics.js` (`MARKS`, `mark()`, `CHIPS`, `verdict()`), its place when you sort in `KEYS` in `list.js`, and its colour in `look.css`.
- **A new button:** the file of its part in `window/`, a function in `api.py` for what it does, and its icon in `index.html` if there isn't one that fits. [How the window is designed](design.md) says where it goes.

Then run `tests\mistakes.py` on the lines that are new, to see which mistakes in them no test would notice.

## A new version of PyAV

The PyAV that `pip` installs brings all of FFmpeg, and most of that is for video. Ours makes the .exe 26 MB smaller. GitHub builds it and publishes it as a release of its own, and `requirements.txt` has its address and checksum. `pip` refuses a file that isn't exactly that one. To move to a newer one:

1. Change the version and checksum of PyAV in `.github/workflows/audio-library.yml`, and of FFmpeg in `vendor/ffmpeg.sh`. It has to be the FFmpeg version that PyAV uses in its own builds.
2. Open [Audio library](https://github.com/SofaLab24/dj-helper/actions/workflows/audio-library.yml), press **Run workflow** and choose your branch. It takes about 10 minutes, and publishes the package when all tests pass with it.
3. The page of the run shows a line that starts with `av @`. Put it into `requirements.txt` in place of the old one. Put the new versions into `vendor/licenses.py`. The run on GitHub shows those of LAME, mpg123, Opus and zlib where it installs them.
4. Check a real music folder with the old and the new version. Every track should get the same result.

## Making a release

Open [Release](https://github.com/SofaLab24/dj-helper/actions/workflows/release.yml), press **Run workflow** and choose what kind of version it is:

- **patch** - only fixes (1.2.3 becomes 1.2.4)
- **minor** - new features (1.2.3 becomes 1.3.0)
- **major** - a big change (1.2.3 becomes 2.0.0)

The release shows up a few minutes later, with the .exe, a list of what was merged since the last one, and `Licenses.txt` with the licenses of everything inside the .exe.
