# Get a playlist ready for a gig

[Back to the guide](README.md)

Click a playlist and press **Get gig-ready**. It gets better versions of the bad tracks and converts what your player doesn't take.

![The window of Get gig-ready with the player, the sound, the playlist, and what will happen to the tracks](pictures/gig-ready.png)

## Choose and start

1. **Player** is what you play on. Take **Every player** if you don't know.
2. **Sound** is how the tracks should be:
   - **MP3 320** turns everything lossless into an MP3, also what it downloads. This is the smallest.
   - **320+** wants 320 or better. Lossless tracks stay lossless, and become AIFF if the player can't play them. A lossless download always becomes an AIFF.
   - **Lossless** looks for a lossless version of every MP3 and every fake. If nobody has one, a bad track becomes an MP3 320, and a good one stays as it is. If it finds a FLAC or WAV, it turns that into an AIFF, which sounds exactly the same. Your own FLACs and WAVs stay as they are if the player can play them. The playlist gets about four times larger, so read [when it's worth it](quality.md#when-lossless-is-worth-it) first.
3. **Playlist** is where the result goes:
   - **New copy** makes a second playlist, like `Friday (CDJ-2000)`, or `Friday (CDJ-2000 lossless)` for **Lossless**. Friday stays as it is. When that copy is already there, it says **Update copy**, and **Start** brings the copy up to date.
   - **Change it** changes Friday itself. A better or converted version goes into every playlist that has the old track, so a track is the same file everywhere. When other playlists change too, it says how many below **Change it**, and which ones under the mouse. With **MP3 320** you can't press it, because that is always a copy.
4. Below that you see how many tracks stay, get converted, get upgraded or need your ears. The size now and afterwards is under **Sound**. Press **Start**.

When you have a [better file of a track](replacing-tracks.md#your-own-better-file) already, the gig takes that one and doesn't search. The time in **Start** counts that already, and when every bad track has one, no login opens. A lossless one goes in as an AIFF, or as an MP3 with **MP3 320**. For **Lossless**, only a lossless file counts. **Change it** puts it into every playlist of the track, and **New copy** leaves your playlists as they are.

You can close the window and use the app while it works. **Activity** at the bottom left shows how far it is, and so does the button that said **Get gig-ready**. **Stop** keeps what is finished, and so does closing the app. **Start** goes on from there. Better versions take the longest, about 3 tracks a minute, [because of Soulseek](replacing-tracks.md#why-it-takes-a-while).

If it asks you to log in to Soulseek and you don't want to, press **Skip**. The tracks that need a better version then go along as they are, and are listed at the end. The next **Start** looks for them again. When Soulseek is down, the app waits until it can try again. **Skip** is there too, next to **Stop**, if you don't have the time.

With **Change it**, rekordbox has to be closed at the end. If it's open, DJ Helper says so, waits, and goes on by itself. **Undo** also waits until the playlist is ready.

Each playlist remembers what you chose. Press **Start** again later, and it only does what is new. **Get gig-ready** in a copy opens what you chose for that copy.

## Almost

**Almost** means that only the tracks with a question are left. Press it to answer them:

- **Good** or **Fake**: the app isn't sure about your track. Play it and decide. For a fake it looks for a better one. Your answer [counts everywhere](quality.md#when-you-know-better), so it doesn't ask about this track again. Pressed the wrong one? **Undo** is at the bottom of the window for a few seconds, and on the right side of the track after that. The question comes back, also when the playlist is **Gig-ready** already, as long as you didn't start anything else or close the app.
- **Use new** or **Keep old**: it found a better one, but it may be another version, or the old one has cues that would get lost. You can play both. After **Keep old**, no gig asks about a better version of this track again.

If you aren't logged in to Soulseek, **Fake** opens the login. **Skip** there counts for the whole gig: it doesn't look for better versions of the other tracks either. **Undo** takes back your answer and the **Skip**. After **Change it**, the new file may be in your playlist already. Then press **Undo** in its row instead.

A copy with open questions is never **Gig-ready**. If you closed the app before you answered, press **Get gig-ready** and **Start**, and it asks again.

## Gig-ready

![Gig-ready: the three steps in rekordbox, a track that you kept, and one that nobody has better](pictures/copy.png)

1. Press **Open rekordbox**.
2. For a copy, choose **File > Import > Import Playlist** and open the file that DJ Helper shows. If you changed the playlist itself, select the new tracks and choose **Analyze Track**.
3. Export the playlist to your USB stick as usual.

After **Change it**, the button above the list stays on **Gig-ready** until you start something else, check the library again or undo something. Press it to see these steps, and **Start again** there to get the playlist ready once more. To get the old tracks back, press **Undo all** in [Activity](replacing-tracks.md#activity).

Tracks that nobody has better go along as they are, and are listed below the steps. If your player can't play one of them, it gets converted anyway. With **Lossless**, a good MP3 that nobody has lossless stays an MP3, and a bad one becomes an MP3 320 if somebody has that. It says so next to the track. A track whose file is gone and that nobody has isn't in a copy.

Tracks where you pressed **Keep old**, or **Undo** after an upgrade, go along as they are too, even if they're fakes. They are in the same list with "You kept the old one". If you want a better one after all, press **Upgrade** in the row of the track, in your playlist and not in the copy. Then get the playlist ready again. A lossless track that is fine doesn't have that button.

If the list says "It can't be converted, so it goes along as it is", the track may not play on your player.

Converted tracks play on every CDJ and XDJ. As AIFF, 24-bit tracks stay 24-bit, and anything above 48 kHz comes down to 44.1 or 48 kHz. Title, artist, album, genre, year, label, key, BPM, comment and cover come along. Cues don't, because a converted track is new for rekordbox. It also gets a new beat grid.

## The copy

The copy is on the left, under its playlist, and only says what it's for, like `CDJ-2000`. The whole name is under the mouse. Click it to see its tracks. **Gig-ready** shows the last steps again, together with the reasons why any track isn't as good as the others. It's also in [Activity](replacing-tracks.md#activity). A copy keeps its name when you give the playlist another one in rekordbox, and **Start** still updates that copy.

When you add tracks to the playlist, take some out or change their order after making the copy, the line below the copy's name says so and **Gig-ready** becomes **Get gig-ready** again. Press it and **Start** to update the copy. Only the new tracks get converted. If you imported the copy into rekordbox before, delete that old playlist in rekordbox before you import the updated one again.

On your PC it's a folder in `Music\DJ Helper`. A copy that is still in your Downloads from an older version works there until you delete it. Only the converted tracks and the playlist file are in there. For all other tracks the copy uses the files you have, or the better versions, which are next to that folder.

If you import the copy into rekordbox, DJ Helper doesn't show that as another playlist. If you put a converted track into a playlist of your own, DJ Helper leaves out that track. Deleting the copy deletes its file too.

## Delete it after the export

1. Click the copy on the left and press **Delete this copy**. The converted files are gone for good, and not in the Recycle Bin. You can always make the copy again.
2. In rekordbox, delete the playlist of the copy.
3. Plug in all drives that have music on them.
4. Choose **File > Display All Missing Files** in rekordbox and delete what's listed there.

> **Never select the whole copied playlist and remove its tracks from the collection.** Your own tracks that didn't need converting are in it too. They would leave the collection with their cues. **Display All Missing Files** only lists tracks whose file is gone.

If a drive isn't plugged in, its tracks are missing for rekordbox too. Don't delete those. If you see a track of yours that is missing for another reason, use **Relocate** when you still have the file.

### What DJ Helper deletes

DJ Helper only deletes files that it converted itself, from the folder of that copy, and only while the original is there. Anything you put into the folder yourself stays. The only files of your own that it ever takes away are [old versions](replacing-tracks.md#delete-the-old-versions), which have a better file of the same track, when you press the button for it. They go to the Recycle Bin. A file that a copy was made from stays until you delete the copy.

If you put another recording in the place of a converted file, it stays too, and DJ Helper tells you so. It isn't part of the copy anymore, and the next **Start** converts the track again under another name. To find out, DJ Helper compares the sound of each file that changed, so one with other tags is still deleted. If it can't tell, like with less than about 20 seconds of sound, the file stays. In a copy from an older version, it only notices the change when the date of the file is later than the copy.

A file whose original is gone stays, because it may be the only one you have. It also stays when the original is on a drive that isn't plugged in. A file that another program is using stays too. Close it there and press **Delete this copy** again.
