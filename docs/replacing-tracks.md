# Replacing bad tracks

[Back to the guide](README.md)

First choose which tracks you want to replace. Click a playlist, or stay on **Whole library**. The tab **To fix** shows what isn't [good enough](quality.md#choosing-what-is-good-enough).

The buttons at the bottom work with the tracks you ticked. With nothing ticked, they work with the whole list. **Find better versions** looks for them on Soulseek by itself. If you want to search yourself, **Save list** above the tracks makes a list.

A good lossless track that your player doesn't take says **Convert to AIFF**. DJ Helper converts it and never searches for it. [Won't play](wont-play.md#what-to-do-about-it) says how that works.

## Find better versions

### The first time

1. Press **Find better versions**. It asks for a Soulseek name and password.
2. Use a second account, not the one you use in SoulseekQt. An account can only be logged in once at a time. You can also type a new name and password, and Soulseek makes the account when you log in.
3. Choose a folder to share, if you want. Others can download what is in it, and nothing else. You can leave it empty, but many people refuse those who share nothing.
4. Press **Log in and start**.
5. Windows may ask if DJ Helper can use the network. It's fine to allow it. If you don't, it still works, but it can reach fewer people.

After that, the button starts right away.

### While it looks

It takes one track after the other and skips the ones that are good already. For each one it searches, downloads the best file that fits and checks it. If that's a fake, it deletes the download and tries the next one, up to five times. If a download hasn't started after 10 seconds, it asks the next person too and takes the file from whoever starts first. If nobody starts, it gives up on that track after 3 minutes at most.

You can keep using the app, and the PC doesn't go to sleep. **Stop** ends it, and **Find better versions** goes on later. If you close the app it stops too. Tracks it was still working on may then have to wait until the next day, because it never sends the same search twice in 24 hours.

It goes slowly on purpose, because Soulseek blocks people who search too much. The searches set the pace: there are at least 20 seconds between two of them, so about 3 tracks a minute. 113 tracks take about 40 minutes. Up to five downloads run next to the searches, and the last ones can take a little longer. When the connection is lost, everything waits for 35 minutes.

### What it found

Each track shows in its own row how far it is:

![The list during a search, with two tracks that can be replaced and one that is downloading](pictures/better-versions.png)

- **MP3 320 found**: the new file passed the check. Click the track, and you can play the new file on the right or show it in its folder.
- **Only fakes**: there were files, but none were good enough.
- **Not found**: nobody had a file that fits, or it didn't arrive.

You can go to other playlists in the meantime. **Better versions** on the left brings back all tracks of the last search. A new search starts a new list there. If you hadn't replaced some of the old ones, search for them again: they are found right away.

The new files are in the folder `DJ Helper` in your Downloads. Nothing in rekordbox changes until you press **Change this playlist** or **Replace**. Listen to the new ones first, because [some fakes pass the check](quality.md#when-not-to-trust-it).

A new file is never below the quality you chose. With **as good as it says**, it looks for 320k or better. It only takes FLAC if you chose a player that plays it. With **every CDJ and XDJ** it takes files that every player plays. It tries lossless files before MP3s, so your MP3 can end up as a WAV. If the first three lossless files it downloads are fakes, or five people don't start to send theirs, it goes on with the MP3s.

### The shared folder and logging out

Click your Soulseek name at the bottom left. There you can change the shared folder, stop sharing, or press **Log out**. That stops the search and removes your name and password from this PC. DJ Helper only connects to Soulseek while it looks for tracks, and for five minutes after you [looked for a new one](new-tracks.md).

## Put the new track in place of the old one

1. Close rekordbox.
2. Tick the tracks you want to replace, or none for the whole list, and press **Change this playlist** at the bottom. It does the better versions that were found and the tracks to convert. The text next to it says how many there are, like "2 found for all playlists, 7 to convert here". With ticks, the button says how many tracks it changes. For a single track, click it and press **Replace** on the right.
3. Open rekordbox. The new tracks are in the same playlists, in the same places. Sort the collection by the date added to find them at the top. Select them, right-click and choose **Analyze Track**. rekordbox doesn't do that by itself for these, even with **Auto Analysis** on.

Which playlists change depends on the track:

- **A better version** goes into every playlist that has the old track.
- **A converted track** only goes into the playlist you're in. The old one stays in your other playlists. In a folder of playlists, the button is called **Change these playlists** and does all of them. In **Whole library** it's **Change all playlists**.

If you convert the same track in another playlist later, DJ Helper uses the AIFF that is there already. It makes a new one if you changed the original since then.

The new file moves into the folder of the old one. If that name is taken, it gets a number. If the folder is gone, the file stays in `DJ Helper` in your Downloads, so don't delete it there. In rekordbox the new track has the title, artist, comment, rating and color of the old one, but no cues. It can be another type of file, or a little longer or shorter.

DJ Helper doesn't change or delete the old file. The old track also stays in the collection. When it's in no playlist anymore, DJ Helper doesn't show it, unless you put it into one again.

**Undo** puts the old track back into its playlists. Click the track to find the button. It's there until you check your tracks again or close the app. rekordbox has to be closed for this too. If you converted a track in one playlist after the other, **Undo** takes back the last change in the playlist you're in. If you haven't analyzed the new track yet and no other playlist has it, it leaves the collection and its file goes back to `DJ Helper` in your Downloads. Otherwise both stay. After that, the button at the bottom leaves this track alone. **Replace anyway** on the right still works.

Before it changes anything, DJ Helper makes a copy of your rekordbox library. [Get the old library back](problems.md#get-the-old-library-back) says how to use it.

### When it doesn't replace a track

The row says why, and the track stays as it is. Click it to read more. For the first three, **Replace anyway** on the right does it. A track to convert only stops for cues, or because of its file.

- **It has cues.** They stay with the old track, so you would have to set them again on the new one.
- **It may be another version.** Listen to both. Tracks shorter than about half a minute always end up here, because there is too little to compare.
- **Your old file is gone**, so there is nothing to compare. Listen to the new one before you replace it. Cues stay with the old track here too, but the row doesn't say if there are any.
- **Another program is using the new file.** It may be playing in a music player. Close it there and press the button again.
- **It can't be converted.** The file is damaged. **Find better versions** looks for another one now.
- **It isn't in this playlist anymore.** You changed the playlist in rekordbox. Press **Again** at the top left.
- **It isn't in your rekordbox library.** That happens when you checked a folder. Import the new file into rekordbox yourself.

If rekordbox is open, nothing is replaced. The text at the bottom tells you to close it.

### On a USB stick

Export the playlist to the stick again.

## Save list

**Save list** makes a text file with one track per line, like `Artist - Title`. You can copy the lines into a search one by one.

Click **Save list** next to the search above the tracks, and choose where to save it. The file opens right away. It has the tracks you ticked or the whole list, in the same order. A track that is there twice gets one line.

The names come from the tags in the file. Without tags they come from the file name, and then a line can look odd or miss the artist. Look over those before you search.

After you download something yourself, check it with **Check a folder instead** before you import it. A file that says 320 can be a fake again.
