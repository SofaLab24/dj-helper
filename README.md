# DJ Helper

A small Windows app for DJs who use rekordbox. It helps with two things:

- **Get a playlist ready for a gig.** It finds tracks that sound worse than their file claims, like a YouTube rip saved as MP3 320, and looks for better ones on Soulseek. It also converts what your CDJ or XDJ doesn't play. One button does this for a whole playlist, in the playlist itself or in [a copy for that gig](docs/copies.md).
- **Find new tracks.** You search Soulseek in the app and choose a version. It downloads the file, checks that it's as good as it says, and puts it into your playlist.

It never changes your own music files, and only deletes [old versions](docs/replacing-tracks.md#delete-the-old-versions) that have a better file of the same track, when you press the button for it. It only changes your rekordbox library when you press **Upgrade**, **Use new**, **Undo**, or **AIFF**, **MP3 320** or **Add** for a new track, or start a gig with **Change it**, and makes a copy of the library first.

![The window: the playlists on the left, and the tracks of one playlist with their marks, quality, format and bit rate](docs/pictures/window.png)

## Use it

1. Download the .exe from the [newest release](https://github.com/SofaLab24/dj-helper/releases/latest) and open it. If Windows says it protected your PC, click **More info > Run anyway**.
2. It checks your rekordbox library by itself. The first time takes about half a minute. For tracks that aren't in rekordbox, you can check a folder instead.

You need Windows 11, and rekordbox 6 or 7 for the playlists. Better versions and new tracks come from Soulseek. That needs a [free account](docs/replacing-tracks.md#the-first-time), which you can make in the app. [What leaves your PC](docs/README.md#what-leaves-your-pc) says who sees what.

**[Read the guide](docs/README.md)** to learn what the marks mean, which files your player plays, and how to get your first playlist ready.

Something went wrong? [When something doesn't work](docs/problems.md) has the usual problems, and says where to report a new one.

## Work on it

[How to help](CONTRIBUTING.md) says what to do with an idea or a fix, and [For developers](docs/development.md) how to run, test and release the app. What's planned is in the [issues](https://github.com/SofaLab24/dj-helper/issues).

DJ Helper is under the [GPL-3.0](LICENSE). You may use, change and share it, but a changed version that you share has to be under the same license. Every release comes with the licenses of the parts inside it.
