# Upgrade bad tracks

[Back to the guide](README.md)

**Upgrade** takes a better file that you have already, or finds one on Soulseek and checks it, and puts it into every playlist that had the old one. If you want a whole playlist ready for a gig, use [Get gig-ready](copies.md) instead. It upgrades the bad tracks too.

1. Click a playlist and press **Upgrade 12** above the list. That's for all its fakes, broken tracks and those below 320. For only some of them, press **Fake**, **Below 320** or **Broken** first, or search. For a single one, put the mouse on it and press **Upgrade** in its row.
2. Close rekordbox when a bar at the top asks for it. It goes on by itself.
3. Open rekordbox. The new tracks are in the same playlists, in the same places. Select them, right-click and choose **Analyze Track**. rekordbox doesn't do that by itself for these, even with **Auto Analysis** on.
4. If the playlist is on a USB stick already, export it again.

![A playlist during an upgrade: one track is replaced, two are being worked on, and one has a question](pictures/upgrade.png)

The bars in the button show what you get: 320 or better, or lossless when you look at **320**. It doesn't count tracks that are being upgraded already, that you kept, or that nobody had better. DJ Helper remembers the last two after you close it. A track that nobody had better counts again after a week, or as soon as you have a better file yourself. One where you pressed **Keep old** or **Undo** stays out, and [a gig](copies.md#gig-ready) doesn't ask about it again either. If you change your mind, press **Upgrade** in its row, which always starts right away. Put the mouse on the button to see how long it takes at least.

When you have a better file of a track already, **Upgrade** takes that one and searches nothing. So it's done in a few seconds and needs no login. [Your own better file](#your-own-better-file) says which one it takes.

You can upgrade more tracks while it works. In [Activity](#activity), **Stop** ends one track and **Stop all** ends everything. **Upgrade** goes on later.

## Your own better file

Say Friday has a fake MP3, and you have a good FLAC of the same track in Warm-up. **Upgrade** turns the FLAC into an AIFF and puts that into both playlists. Other files of the track leave their playlists for it too, like with [**AIFF everywhere**](#same-file-everywhere). One **Undo** takes all of it back.

- A good lossless file comes first. Without one, a good MP3 320 is enough for a fake or a track below 320. Under **320**, and for a fake that already sounds like a 320, it has to be lossless.
- It's one of the files under [**Versions**](#all-files-of-a-track) on the right, also one that is in no playlist. Files of a copy for a gig don't count. Right after the check it may still be comparing the sound, and then it doesn't know all of them yet.
- Your files stay where they are and only get read. The AIFF is a new file.
- A file that you kept with **Keep old**, **Keep both** or **Undo** stays in its playlists.
- It asks first when the bad file has cues, or when another file that would leave has more cues than yours. The question says how many each of them has. It also asks when you said that two files are the **Same track**, but they don't sound the same.

[Get gig-ready](copies.md) does the same. After **Change it**, **Undo** on the right side takes back one track with all its files, and **Undo all** in [Activity](#activity) takes back the whole gig. When your file is in the playlist too and has cues, it asks once. Press **Keep old** there, and your file stays in its playlists.

## Get a lossless version of an MP3 320

An MP3 320 is fine, so **Upgrade** leaves it alone when you look at **All**. If you want it lossless, press **320** above the list, then **Upgrade 48** for all of them or **Upgrade** in one row. The button is also on the right side when you click a track. It only takes lossless files and turns them into an AIFF, which goes into every playlist that has the MP3.

You can also choose the version yourself: [search for the track](new-tracks.md#a-better-one-of-a-track-that-you-have) and press **AIFF**.

Your MP3 stays on the disk until you [delete the old versions](#delete-the-old-versions), and **Undo** brings it back. An MP3 that a gig made from your lossless file doesn't count, because **Undo** gets that one back. When nobody has it lossless, nothing changes and the row says so. Under the mouse, the button above the list says how long it takes at least, and how much larger the files get. A lossless track is about four times as large, so read [when it's worth it](quality.md#when-lossless-is-worth-it) first.

## Turn your WAVs and FLACs into AIFF

Good WAV, FLAC and Apple Lossless files aren't bad, so they stay under **Lossless** with a green check. If you want them as AIFFs that play on every CDJ and XDJ, press **Lossless** above the list, then **Convert 3** for all of them or **Convert** in one row. On the right side the button says **Convert to AIFF**. An AIFF that some players refuse (like a 96 kHz or 32-bit one) counts too; normal AIFFs stay untouched. With a folder instead of your rekordbox library, **Convert** isn't there.

1. Press **Lossless** above the list, then **Convert 3** (or **Convert** in one row).
2. Close rekordbox if the bar at the top asks for it.
3. Open rekordbox, select the new tracks and choose **Analyze Track**.

The AIFF takes the place in every playlist, and other files of the same track leave them too, like **AIFF everywhere**. Before you press, the tooltip (and the text below **Convert to AIFF** on the right) shows how much space it needs until you delete the old files, how many tracks have cues, and that rekordbox has to analyze them again. An AIFF is as large as a WAV and up to twice as large as a FLAC. Files above 48 kHz become 44.1 or 48 kHz, and 32-bit ones become 24-bit.

Your WAV or FLAC is only read, and stays on the disk until you [delete the old versions](#delete-the-old-versions). When a track has cues, DJ Helper asks **AIFF everywhere** or **Keep both** first while the other tracks go on. If there isn't enough space on the disk, it says so and changes nothing. A file that can't be converted stays where it is, and its row says why. **Undo** brings the old file back; after that, **Convert 3** leaves that track out while **Convert** in its row still works.

If you convert the same file again, DJ Helper uses the AIFF from before. If you have put another recording in its place, that file stays as it is and DJ Helper makes a new AIFF.

## Activity

**Activity** at the bottom left shows everything that DJ Helper is doing and has done: upgrades, searches, [new tracks](new-tracks.md) and [gigs](copies.md). Next to it you see how much is left. When only your answers are missing, it says how many need you.

![Activity: an upgrade and two files of a track have a question, three tracks are being worked on, and the finished ones are below, with Undo](pictures/activity.png)

- **Needs you** is at the top. For an upgrade, play the new file, then press **Use new** or **Keep old**. [Why it asks](#when-it-asks-you) is under the mouse. For [putting the same file everywhere](#same-file-everywhere), it asks when a file that would leave a playlist has more cues than the winner: press **AIFF everywhere** (or **MP3 320 everywhere**) or **Keep both**. After **Keep both**, it also [tells you when the new file has the cues](#keep-both-until-the-cues-are-set). For two files that may be [the same track](#same-track-or-another-track), press **Same track** or **Another track**.
- **Now** is what is running. **Stop** in a row ends only that one, and the others go on. A track that you stop stays in its playlists as it was, and you can press its button there again. If a better version was downloaded already, the next **Upgrade** uses it. **Stop all** ends everything. It keeps what is finished, and an upgrade can still get your answer.
- After that comes what is finished, by day. **Undo** and **Undo all** are there, and **Gig-ready** opens the last steps of a copy again. A search that is over shows how many versions it found. Click it to go there. When you take one of them, the new track is in the list instead of the search. When something didn't work, the row says why, and **Try again** shows up under the mouse if there is still something to try. For a gig with **Change it** that you stopped halfway, **Undo all** is there too.
- A track that you got with **Download** while you [checked a folder](first-check.md#tracks-that-arent-in-rekordbox) has **Show the file** instead of **Undo**. It opens the folder with the file selected, also after you close the app. When the file isn't there anymore, the button is gone.
- The question of an upgrade or a gig waits until something else starts or you close the app. Then it goes to **Didn't work** as "Not answered", with **Try again**, and with **Undo all** if a gig changed something already. A question about two files stays until you answer it, also after you close the app.

Click a track to see everything about it. The list is still there after you close the app, but without the searches. What you can't undo leaves it after a week. Tracks from before this list existed are under **Earlier**, as long as you can undo them.

## The first time

It asks for a Soulseek name and password. Use a second account, not the one you use in SoulseekQt, because an account can only be logged in once at a time. You can also type a new name and password, and Soulseek makes the account when you log in.

Choose a folder to share, if you want. Others can download what is in it, and nothing else. You can leave it empty, but many people refuse those who share nothing.

Windows may ask if DJ Helper can use the network. It's fine to allow it. If you don't, it still works, but it can reach fewer people.

You can change the folder or log out in **Settings > Soulseek**. **Log out** also removes your name and password from this PC.

## All files of a track

When you have a track as several files, the list shows it once. In a playlist, the row is about the file that is in there. In **All tracks** and in a folder of playlists, it's the worst one that a playlist there uses, so a fake never hides behind a good file. **Upgrade** and the other buttons in the row are about that file too.

Click the track. **Versions** on the right lists every file that you have of it, the best one first: the format, the size, its playlists and how many cues it has. You can play each of them. Under it are also old files that you upgraded and files that belong to a [copy for a gig](copies.md). The one with the darker background is the one that the row is about. When an upgrade asks you something, the new file is at the top.

![The right side of a fake MP3. Versions lists an AIFF that is in no playlist, and the fake with its playlists and 3 cues](pictures/track.png)

Files belong together when DJ Helper made one from the other, or when they have the same artist and title, are at most 3 seconds apart and sound the same. It compares the sound by itself after the check. That takes a second or two for each pair, and you can use the list meanwhile. During an upgrade or a gig it waits until that's over. Afterwards it remembers the result, until one of the files changes.

It only compares five places of 10 seconds, so a clean version with the same name and length can end up here too. With a folder instead of the rekordbox library, each file stands alone.

### Same file everywhere

When your playlists use different files of the same track (for example, a FLAC in two playlists and an MP3 in a third), one press puts the best one into all of them.

1. Put the mouse on the track and press **AIFF everywhere** in its row, or on the right. There it takes the place of **Upgrade**.
2. Or open [Activity](#activity) and press **Same file everywhere 7** next to the chips to do all of them at once. That button is only there while playlists use different files.
3. Close rekordbox if the bar at the top asks for it. When it's done, open rekordbox, select any newly converted tracks and choose **Analyze Track**.

The good lossless file wins. If it's a FLAC or WAV, DJ Helper converts it to an AIFF first (leaving the original untouched). Without a good lossless file, the good MP3 320 wins and the button says **MP3 320 everywhere**. Between equal files, one with more cues wins, then the one in more playlists. Without a good file, there is no button and the track stays one for **Upgrade**.

If a playlist already had two files of the track, it ends up with the winner once. Imported copies for a gig stay as they are. When a file that would leave a playlist has more cues than the winner, DJ Helper asks first (**AIFF everywhere** or **Keep both**), and the other tracks go on meanwhile. After **Keep both**, **Same file everywhere** leaves that track out until [the new file has the cues](#keep-both-until-the-cues-are-set). After **Undo** it leaves it out for good. The button in its row works all the time. **Undo** in the row, on the right or in **Activity** takes the whole press back in one click.

### Same track or another track

When DJ Helper isn't sure about two files, it asks in [Activity](#activity), under **Needs you**. Click the question to play both, then press **Same track** or **Another track**. It asks when

- the name and the length fit, but the sound doesn't match. Files shorter than about half a minute always end up here, because they can't be compared
- they sound the same and are equally long, but one has a longer name, like "(Clean)".

Until you answer, each of them has its own row. Your answer counts more than the sound. DJ Helper remembers it until one of the files changes. You can take it back with **Undo** at the bottom right after answering, or anytime on the right side of either track. Nothing changes in rekordbox or in your files.

## When it asks you

The row shows **Use new** and **Keep old** when you have to decide. These tracks are also under **Not sure**, and at the top of [Activity](#activity). Click the track to see why, and to play the old and the new one.

- **It may be another version.** It doesn't ask this when you [chose the version yourself](new-tracks.md#a-better-one-of-a-track-that-you-have). Tracks shorter than about half a minute always end up here, because there is too little to compare.
- **The old one has cues.** They stay with the old track, so you would have to set them again on the new one.
- **Your old file is gone**, so there is nothing to compare.

### Keep both until the cues are set

**AIFF everywhere** and **Convert** ask something else: a file that would leave a playlist has more cues than the AIFF. If you need the cues, set them on the AIFF before the old file goes.

1. Press **Keep both**. The AIFF goes right below the old file, into the playlist where you pressed it. In **Activity**, **All tracks** or a folder it's the first playlist of the old file. If one of your playlists has the AIFF already, it stays there and nothing is put in.
2. Open rekordbox, select the AIFF and choose **Analyze Track** if it's new. Then set the cues. The row in DJ Helper says **Set the cues** meanwhile, and shows under the mouse where the AIFF is.
3. Come back to DJ Helper. rekordbox can stay open for that. When the AIFF has as many cues and loops as the file with the most, [Activity](#activity) says "The AIFF has 3 cues now" under **Needs you**.
4. Press **AIFF everywhere** there, or **Same file everywhere** for all such tracks at once, and close rekordbox. The old file leaves your playlists and stays on the disk. If you'd rather have both, press **Keep both** again, and it stops asking.

If you want fewer cues, press **AIFF everywhere** in the row at any time. It doesn't ask again. **Undo** in **Activity** takes the AIFF out of the playlist, and so does **Undo, take it out again** on the right side of the track, in each of its playlists. After **AIFF everywhere**, **Undo** brings the old files back.

Until you finish, the playlist has the track twice, and so do an export and a copy for a gig. DJ Helper only counts the cues and doesn't look where they are. rekordbox may set one by itself when it analyzes a track, so the reminder can come too early.

## When there is no better one

- **No better one found**: nobody had one, or they were all fakes. Click the track to see which. For a track by two artists, it also searched with only the first one.
- **Nobody has it lossless**: the same, for an MP3 320. Yours stays.
- **You kept the old one**: you pressed **Keep old** or **Undo**.
- **Not upgraded**: something was in the way. Click the track to see what.

It only takes files that pass the check at 320 or better. It takes lossless ones first, also FLAC and WAV, and turns them into an AIFF that plays on every CDJ and XDJ. So your MP3 can end up as an AIFF, which is about four times as large as an MP3 320. For a fake that already sounds like a 320 it only takes a really lossless one. Listen to the new ones before you play them out, because [some fakes pass the check](quality.md#when-not-to-trust-it).

## Why it takes a while

Soulseek blocks people who search too much. That's why there are at least 20 seconds between two searches, so about 3 tracks a minute. 113 tracks take about 40 minutes. When Soulseek closes the connection, everything waits for 35 minutes.

If a download is a fake, it's deleted and the next one gets its turn, up to five times. If nobody starts to send, it gives up on that track after 3 minutes at most. The PC doesn't go to sleep meanwhile. DJ Helper is only connected to Soulseek while it looks for tracks, and for five minutes after you [searched for a new one](new-tracks.md).

## Your old tracks, and Undo

DJ Helper doesn't change the old file, and only deletes it when you [press the button for it](#delete-the-old-versions). The old track leaves your playlists and stays in the collection. The new file is called artist and title, like `Artist - Title`, and moves into the folder of the old one. If that folder is gone, it stays in `Music\DJ Helper`, so don't delete it there. In rekordbox the new track has the title, artist, comment, rating and color of the old one, but no cues.

**Undo** puts the old track back into its playlists. Put the mouse on the row, or open [Activity](#activity), where all of them are together. A gig with **Change it** has **Undo all** there, for everything that it changed in the playlist. A [new track](new-tracks.md#undo) has it too. All of that is still there after you close the app, as long as the old file is where it was. Each rekordbox library has its own. rekordbox has to be closed for this too.

To compare an upgraded track with the old one, click it and play both under [**Versions**](#all-files-of-a-track).

If you haven't analyzed the new track yet and no other playlist has it, **Undo** also takes it out of the collection, and its file goes back to `Music\DJ Helper`. Otherwise both stay.

### Delete the old versions

When your playlists have the best file of a track, the others only take up space: the fake, the MP3 320, a second copy, the WAV that became the AIFF. Open [Activity](#activity) and press **Delete 2 old versions** next to the chips. It's about all playlists. The files go to the Recycle Bin of Windows. Or click a track and press **Delete 3 old versions** on the right, which is only about that track. Before each file goes, DJ Helper reads the one that stays from start to end, so it takes a few seconds for each. After that, choose **File > Display All Missing Files** in rekordbox and delete them there, so that they leave the collection too. It also shows the tracks on a drive that isn't plugged in, so plug in your drives first.

What goes depends on the best file of the track, and that one always stays:

| The best file | What can go |
|---|---|
| A good AIFF | All other files of the track, also a good MP3 320. If you need an MP3 320 for a gig, [Get gig-ready](copies.md) makes one from the AIFF |
| A good WAV or FLAC | Only fakes, tracks below 320 and tracks that stop in the middle. Press [**Convert**](#turn-your-wavs-and-flacs-into-aiff) first |
| A good MP3 320, and nothing lossless | All others, also a second MP3 320 |

The button in **Activity** leaves out two kinds. Click the track to delete those on the right:

- A file with more cues than the one that stays. rekordbox keeps its cues until you delete it from the collection, and then they are gone. It says above the button how many there are.
- A file that may be another version, or that only belongs to the track because you pressed **Same track** or **Use new**. Listen to both first.

To get a file back, open the Recycle Bin, right-click the file and choose **Restore**. Then press **Settings > Look again** in DJ Helper. The file is under **Versions** again, and in **All tracks** if you took back **Same track**. A track that was upgraded has **Undo** again. If you already deleted the old track from the collection, **Undo** can't put it back.

A file stays when

- the better one is gone, isn't good or is in no playlist
- it's in a playlist itself, also in an imported copy, or it waits to go into one
- a [copy of a playlist](copies.md) was made from it. Delete the copy first
- you still have to answer a question about it
- it's a WAV or FLAC, and the AIFF has less in it: a lower sample rate, fewer bits or fewer channels. **Convert** makes 48 kHz out of 96, so the original stays then. That goes for a fake too, because the check can be wrong
- it can't be read, or it changed since DJ Helper compared it
- the two may be different versions, and the better one changed since DJ Helper put it there
- it's an MP3 320, and the track has another file that may be a good lossless one, but DJ Helper can't read it or hasn't compared it yet
- another program uses it
- its drive has no Recycle Bin, like a USB stick or a network drive.

Click the track, and it says below the file, under **Versions**, why it stays.

### The copy of your library

Before it changes anything, DJ Helper makes a copy of your rekordbox library. [Get the old library back](problems.md#get-the-old-library-back) says how to use it.

## If you download something yourself

Check it with **Settings > Check a folder** before you import it. A file that says 320 can be a fake again.
