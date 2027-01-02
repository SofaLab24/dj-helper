# First check

[Back to the guide](README.md)

You need Windows 11. For the playlists you also need rekordbox 6 or 7 on the same computer.

1. Download the .exe from the [newest release](https://github.com/SofaLab24/dj-helper/releases/latest) and open it. There is nothing to install. If Windows says it protected your PC, click **More info > Run anyway**.
2. The app checks your rekordbox library by itself. The first time, about 1300 tracks take half a minute on a fast PC. You can press **Stop** and still see what was checked so far.
3. Click a playlist on the left. The red number is how many fakes are in it. An orange one counts the tracks that the app isn't sure about. A track that you have as several files only counts once, and it's a fake as long as a playlist there uses the fake.
4. Look at the marks in front of the tracks. A green check is good, a red x is a fake. [Fakes and quality](quality.md) explains the others.
5. Press **Get gig-ready**. Choose your player, the sound, and **New copy**, which leaves the playlist as it is. Then press **Start**.
6. The first time, it asks for a [Soulseek login](replacing-tracks.md#the-first-time) if a track needs a better version.
7. When it says **Gig-ready**, do the three steps it shows. [Get a playlist ready for a gig](copies.md) has the details.

The check only reads your tracks, so rekordbox can stay open. The app remembers the results, and the next time it only checks new and changed tracks. After an update of the app it checks everything once more, because the new version may judge tracks differently.

## Finding your way around

- **Playlists** at the top left searches for a playlist. Press Enter to open the first match. The name of a folder shows everything in it.
- **Tracks** above the list, or Ctrl+F, searches the playlist you're in. If the track isn't there, **Find "..." as a new track** below the list [looks for it on Soulseek](new-tracks.md).
- **Fake 3** above the list only shows the three fakes. The others next to it, like **Below 320** and **Lossless**, work the same way.
- **Upgrade 12**, next to them, [looks for better versions](replacing-tracks.md) of the bad tracks that you see.
- Click a heading to sort by it. Click again to turn the order around, and once more to get back the order of the playlist.
- Click a track for its details on the right. There you can play it, upgrade it or show the file. Esc closes them.
- **Look again** in the **Settings** at the bottom left looks for new and changed tracks, for example after you added some in rekordbox.

Up and Down go through the tracks, Enter opens the details and Space plays the track. The app is light or dark, like Windows.

## Why rekordbox counts more tracks

rekordbox counts files. DJ Helper counts tracks, so one that you have as a FLAC and as an MP3 is one row and counts once. Right after the check there can be more rows, because the app still has to compare the sound. [All files of a track](replacing-tracks.md#all-files-of-a-track) says which files belong together.

## How much space a playlist takes

The size is under the name of the playlist. In a folder or in **All tracks**, a file that is in several playlists only counts once, like on a USB stick. All files of a track count, because each of them takes space. **Get gig-ready** shows the size before and after.

The sizes are counted like in Windows Explorer, so you can compare them with the free space on your stick. They only cover the music files. When you export, rekordbox adds about 0.3 MB per track for waveforms and beat grids. That's about 300 MB for 1000 tracks.

## Tracks that aren't in rekordbox

Press **Settings > Check a folder**, or drop a folder on the .exe. The app also checks the folders inside. This is handy for new downloads, before you import them. **Settings > My rekordbox library** goes back.

In a folder, the buttons for bad tracks say **Download** instead of **Upgrade**. The better version goes to `Music\DJ Helper`, and you import it yourself. To find it later, open [Activity](replacing-tracks.md#activity) and press **Show the file**. There is no **Get gig-ready**, because there is no playlist.

It reads MP3, WAV, FLAC, AIFF, M4A, AAC, OGG, Opus and WMA.
