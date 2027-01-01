# Find new tracks

[Back to the guide](README.md)

Search Soulseek for a track you don't have yet. DJ Helper checks the file and puts it at the end of your playlist.

1. Click a playlist and press **Find new tracks**. You can also type into **Tracks** above a list, and press **Find "..." as a new track** below it.
2. Type an artist or a title and press Enter. The first time it asks for a [Soulseek login](replacing-tracks.md#the-first-time).
3. The first versions show up after about 3 seconds. Press **AIFF** or **MP3 320** next to the one you want. You don't have to wait until the search is over.
4. Close rekordbox if a bar at the top asks for it. It goes on by itself.
5. The row says **In Friday**, or whatever your playlist is called. In rekordbox, select the new tracks, right-click and choose **Analyze Track**. A track that you had before doesn't need that.

**Done** goes back to the playlist.

![Find new tracks: the versions of one track. The search is still running, one version is downloading, one is in Friday, and one is somewhere else in the library](pictures/new-tracks.png)

## The versions

A row is one version, no matter how many people have it. So 12 files can be a single row, with FLAC, AIFF and MP3 together. The row shows the best of them. Its name is artist and title, put together from what most people call their files. The new file gets the same name. rekordbox shows the title from the tags in the file, so it can look a bit different there. It has the same columns as your own tracks, and the number next to the little people is how many have it. Put the mouse on that number to see how many have it lossless and how many as MP3. The bars are grey until the file was downloaded and checked.

The search goes on for 45 seconds, and the wheel next to it turns until it's over. It can end sooner if you search for something else meanwhile. **Stop** next to the wheel ends it when you've seen enough. Your downloads go on. The line below counts the files so far, and how many versions they are. The first versions are sorted by how many people have them, and later ones come at the end, so nothing moves away from under your mouse. You see up to 100 versions. Type more words if yours isn't there.

A radio edit and an extended mix are often called the same. The length tells them apart. Remixes, edits and live versions have their own rows.

If you already have a track like it, a line above the versions says so as soon as you press Enter, with its playlists, and if yours is a fake. Only files at 320 or better are listed, and a line says if people have worse ones.

## AIFF or MP3 320

- **AIFF** is lossless. Take it for a big system, or if you slow tracks down a lot. It's about four times as large as an MP3 320.
- **MP3 320** is fine for most gigs, and more tracks fit on your USB stick.

Both play on every CDJ and XDJ. If people only have a version as MP3, there is only **MP3 320**, because saving an MP3 as AIFF doesn't make it better.

Many people have FLAC or WAV. After the check, DJ Helper turns it into an AIFF that sounds the same, or into an MP3 320 if you chose that. It doesn't keep the FLAC or WAV.

## What the row says

- **45%**, **Checking**: how far the download is.
- **Converting**: the file is good, and becomes an AIFF or an MP3 320.
- **Waiting**: it waits for its turn, or until you close rekordbox. If you close DJ Helper while it waits, it goes in by itself the next time you open the app and rekordbox is closed.
- **In Friday**: it's in this playlist, and the row shows your file. When yours is an MP3 and people have it lossless, **AIFF** shows up under the mouse. [It takes the place of yours](#a-better-one-of-a-track-that-you-have).
- **You have it**: the same version is in your library, but not in this playlist. **Add** puts that track in and downloads nothing.
- **AIFF** and **Your MP3**: you have it as an MP3, and people have it lossless. **Your MP3** puts that one in and downloads nothing. **AIFF** [takes its place](#a-better-one-of-a-track-that-you-have). The rest of the row is about the lossless one, and only the play button plays yours.
- **Downloaded**: the file is on your PC, but not in rekordbox, for instance after **Undo**, or if you pressed **Stop** while it waited. Press **Add** to put it in. If you took the wrong format, the button for the other one is next to it. When nobody has a good one in that format, you still have the first file.
- **Use new** and **Keep old**: your old one has cues, and they [stay with it](replacing-tracks.md#when-it-asks-you). Choose if you want the new one anyway.
- **May be another version**: the new one is in, but it doesn't sound the same as your old one, or the two couldn't be compared. Listen to it, and press **Undo** if it's the wrong one.
- **Not added**: something was in the way. Put the mouse on it to see what.
- **Only fakes**, **Nobody sent it**, **Not good enough**: it didn't get a good file. Put the mouse on the row to try again with **AIFF** or **MP3 320**.

The words are about the playlist you're in. A track that you added to Friday says **You have it** when you search in Saturday.

## A better one of a track that you have

Search for a track that you have as an MP3, and press **AIFF** in its row. The AIFF takes the place of your MP3 in every playlist. If the track wasn't in the playlist you're in, it goes to the end of it. For a fake or a track below 320, **MP3 320** does the same. A fake that already sounds like a 320 only has **AIFF**, because another 320 doesn't make it better.

It works like [Upgrade](replacing-tracks.md), but you chose the version yourself, so it only asks when your old file has cues. Your old file stays on the disk and rekordbox has to be closed. If a gig is getting ready, the row says **Waiting** until that is finished. If you close the app before the new one is in, it goes in by itself the next time you open DJ Helper and rekordbox is closed.

**Undo** brings the old one back into all its playlists, and into this one if you added it here. Press **Undo** again to take it out.

## Where it goes

The file goes into the folder where most tracks of the playlist are. For an empty playlist it stays in `Music\DJ Helper`. Don't move or delete it there, or rekordbox can't find it anymore.

In **All tracks**, or in a folder of playlists, the track only goes into the rekordbox library. The row then says **In rekordbox**.

DJ Helper makes a copy of your rekordbox library before it changes it. [Get the old library back](problems.md#get-the-old-library-back) says how to use it.

## Undo

Put the mouse on **In Friday** and press **Undo**. It's also in the row of the track in your playlist and in [Activity](replacing-tracks.md#activity), and stays there after you close the app. The track leaves the playlist, and rekordbox has to be closed for that.

If you haven't analyzed it yet and no other playlist has it, it also leaves the collection, and the file goes back to `Music\DJ Helper`.

## The download

For **AIFF** it only takes lossless files. For **MP3 320** it takes the MP3s first, and a lossless one if there is no good MP3. If a file is a fake, it deletes it and takes the next one, up to five times. Listen to the new file before you play it out, because [some fakes pass the check](quality.md#when-not-to-trust-it).

You can search for the next track while the last one is downloading, and go to other playlists. [Activity](replacing-tracks.md#activity) at the bottom left shows how far all of them are, and your searches too. **Stop** in a row ends only that track. When several are on their way, **Stop all** above the versions ends all of them. Gigs and upgrades go on. Your searches stay there until you close the app.

## Why it waits sometimes

Soulseek blocks people who search too often, so there are [at least 20 seconds between two searches](replacing-tracks.md#why-it-takes-a-while). What you type goes before the upgrades.

It keeps the answers of the last 20 searches for 24 hours. So you can type one again and see the same versions right away, even after closing the app. The line above them says when it searched. If you want to know who has it now, press **Search again** next to it. New versions come below the ones that are there.

After a search it stays connected to Soulseek for five minutes. During that time your account can't be logged in anywhere else.
