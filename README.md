# DJ Helper

A small Windows app for DJs who use rekordbox. It helps with two things:

- **Getting ready for a gig.** It finds tracks that sound worse than their file claims, like a YouTube rip saved as MP3 320, and tracks that won't play on your CDJ or XDJ. It can look for better versions on Soulseek and put them into the same playlists, in the place of the bad ones. A good track that your player doesn't take gets converted. For older players or a small USB stick, it [makes a copy of a playlist](docs/copies.md) that you delete after the export.
- **Finding new tracks.** You search Soulseek in the app and choose a version. It downloads the file and checks that it's as good as it says.

It never changes or deletes your own music files. It only changes your rekordbox library when you press **Replace**, **Undo** or a button like **Change this playlist**, and makes a copy of it first.

![The window: playlists on the left, five tracks to fix in the middle, and one of them on the right](docs/pictures/window.png)

## Use it

1. Download the .exe from the [newest release](https://github.com/SofaLab24/dj-helper/releases/latest) and open it. If Windows says it protected your PC, click **More info > Run anyway**.
2. It checks your rekordbox library by itself. The first time takes about half a minute. For tracks that aren't in rekordbox, you can check a folder instead.

You need Windows 11, and rekordbox 6 or 7 for the playlists.

**[Read the guide](docs/README.md)** to learn what the results mean, which files your player plays, and how to replace the bad ones.

## Work on it

[For developers](docs/development.md) says how to run, test and release it. What's planned is in the [issues](https://github.com/SofaLab24/dj-helper/issues).

DJ Helper is under the [GPL-3.0](LICENSE). You may use, change and share it, but a changed version that you share has to be under the same license. Every release comes with the licenses of the parts inside it.
