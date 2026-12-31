# Find new tracks

[Back to the guide](README.md)

Search Soulseek for a track you don't have yet. DJ Helper checks the file and puts it at the end of your playlist.

1. Click a playlist and press **Find new tracks**. You can also type into **Tracks** above a list, and press **Find "..." as a new track** below it.
2. Type an artist or a title and press Enter. The first time it asks for a [Soulseek login](replacing-tracks.md#the-first-time).
3. After about 15 seconds you see the versions that people have. Press **Add** next to the one you want.
4. Close rekordbox if a bar at the top asks for it. It goes on by itself.
5. The row says **In Friday**, or whatever your playlist is called. In rekordbox, select the new tracks, right-click and choose **Analyze Track**. A track that you had before doesn't need that.

**Done** goes back to the playlist.

![Find new tracks: the versions of one track. One is downloading, one is in Friday, and one is somewhere else in the library](pictures/new-tracks.png)

## The versions

A row is one version, no matter how many people have it. It has the same columns as your own tracks, and the number next to the little people is how many have it. The bars are grey until the file was downloaded and checked. The version that most people have is at the top. You see up to 30 of them, so type more words if yours isn't there.

A radio edit and an extended mix are often called the same. The length tells them apart. Remixes, edits and live versions have their own rows.

If you already have a track like it, a line above the versions says so, with its playlists, and if yours is a fake. Only files at 320 or better are listed, and a line says if people have worse ones. FLAC is only there if the player you last chose in **Get gig-ready** plays it.

## What the row says

- **45%**, **Checking**: how far the download is.
- **Waiting**: it waits for its turn, or until you close rekordbox.
- **In Friday**: it's in this playlist.
- **You have it**: the same version is in your library, but not in this playlist. **Add** puts that track in and downloads nothing.
- **Downloaded**: the file is on your PC, but not in rekordbox. If you close the app while a track waits for rekordbox, you see this the next time you search for it. Press **Add** again.
- **Not added**: something was in the way. Put the mouse on it to see what.
- **Only fakes**, **Nobody sent it**, **Not good enough**: it didn't get a good file. You can press **Add** again later.

The words are about the playlist you're in. A track that you added to Friday says **You have it** when you search in Saturday.

## Where it goes

The file goes into the folder where most tracks of the playlist are. For an empty playlist it stays in `Music\DJ Helper`. Don't move or delete it there, or rekordbox can't find it anymore.

In **All tracks**, or in a folder of playlists, the track only goes into the rekordbox library. The row then says **In rekordbox**.

DJ Helper makes a copy of your rekordbox library before it changes it. [Get the old library back](problems.md#get-the-old-library-back) says how to use it.

## Undo

Put the mouse on **In Friday** and press **Undo**. It's also in the row of the track in your playlist, and stays there after you close the app. The track leaves the playlist, and rekordbox has to be closed for that.

If you haven't analyzed it yet and no other playlist has it, it also leaves the collection, and the file goes back to `Music\DJ Helper`.

## The download

It takes the best file of the version first, and lossless ones before MP3s. If that one is a fake, it deletes it and takes the next one, up to five times. Listen to the new file before you play it out, because [some fakes pass the check](quality.md#when-not-to-trust-it).

You can search for the next track while the last one is downloading, and go to other playlists. The number next to a playlist on the left is how far its new tracks are. **Stop** in a row ends only that track, and the one above the versions ends all your new tracks. Gigs and upgrades go on. Your searches stay there until you close the app.

## Why it waits sometimes

Soulseek blocks people who search too often, so there are [at least 20 seconds between two searches](replacing-tracks.md#why-it-takes-a-while). What you type goes before the upgrades.

It doesn't send the same text twice in 24 hours. It keeps the answers of the last 20 searches for that long, so you can type one again and see the same versions right away, even after closing the app.

After a search it stays connected to Soulseek for five minutes. During that time your account can't be logged in anywhere else.
