# When something doesn't work

[Back to the guide](README.md)

## Windows says it protected your PC

Click **More info > Run anyway**. Windows says this about small programs that few people have downloaded.

## It can't find my rekordbox library

The app finds it by itself, also when you moved it in the settings of rekordbox. If it doesn't, click **Find my rekordbox library** on the start screen and choose the file `master.db`. It's usually in `%APPDATA%\Pioneer\rekordbox`.

## It can't read my rekordbox library

It has to be the library of rekordbox 6 or 7. If it is, a rekordbox update may have changed how it gets saved, and DJ Helper needs an update too. Checking a folder still works.

## Missing tracks

rekordbox knows these, but the file isn't where it was. If they are on an external drive, plug it in and press **Again** at the top left. If you moved the files, open **File > Display All Missing Files** in rekordbox and use **Relocate**.

## A playlist or track isn't there

- Intelligent playlists aren't shown, because rekordbox only saves their rules.
- Tracks from streaming services aren't shown, because there is no file to check.
- A playlist with a track in it that DJ Helper converted for a [copy](copies.md) isn't shown. If it's one of your own, take that track out in rekordbox and press **Again**.

## A track can't be read

The file is damaged or isn't really audio. Click it to see why, and try to play it. If it doesn't play, download it again.

## A track wasn't replaced

Click the track, and the right side says why. [When it doesn't replace a track](replacing-tracks.md#when-it-doesnt-replace-a-track) says what to do about it.

Sometimes no track can be replaced. Then the text at the bottom says why:

- **Close rekordbox first:** it's still open. Close it and press the button again.
- **rekordbox didn't close properly**, or **another program uses your library:** open rekordbox, close it and try again.
- **Your library looks different than expected:** a rekordbox update may have changed how it gets saved. Nothing was changed, and DJ Helper needs an update before it can replace tracks.

## A copy can't be made or deleted

- **Not enough space:** the copy goes to your Downloads folder, so make space on that drive.
- **This playlist was only checked in part:** you stopped the check. Press **Again** at the top left and let it finish.
- **DJ Helper is making another copy:** it makes one at a time. It may be running in another window.
- **A copy isn't finished:** the PC went off just before it was ready. Make the same copy again, or delete it.
- **Some files stay after Delete:** [What DJ Helper deletes](copies.md#what-dj-helper-deletes) says why.

## Get the old library back

DJ Helper copies your rekordbox library before it changes it. The newest five copies are in `%APPDATA%\DJ Helper\Library copies`, with the date and time in their names. For a single track, [Undo](replacing-tracks.md#put-the-new-track-in-place-of-the-old-one) is easier. To go back to a copy:

1. Close rekordbox.
2. Open `%APPDATA%\Pioneer\rekordbox`. If there is a file `master.db-wal`, rekordbox didn't close properly. Open it and close it once more.
3. Move `master.db` to another folder, so you still have it. Everything you did in rekordbox since the copy was made is only in there.
4. Copy the newest file from `Library copies` over, and rename it to `master.db`.
5. Open rekordbox.

If you moved the library in the settings of rekordbox, `master.db` is in the folder you chose. The new files stay where they are. If you want them, import them into rekordbox.

## Soulseek closed the connection, and it waits

This can happen when Soulseek blocks you for a while, or when your internet is gone. DJ Helper waits for 35 minutes and goes on by itself. The text at the bottom says at what time. If it's lost again right away, it waits 70 minutes, and after that it gives up. Closing the app doesn't make the wait shorter. Don't log in with another program in the meantime, because that can make a block longer.

## The account was logged in somewhere else

An account can only be logged in once at a time. Close the other program, like SoulseekQt, or use a second account: click your name at the bottom left, press **Log out**, then start again.

## Already searched for today

DJ Helper sends the same search only once in 24 hours. For better versions it forgets the answers when you close it. If it was closed in the middle of a track, that one has to wait. Click the track to see until when.

For [new tracks](new-tracks.md) it keeps the answers, so you can type the same text again. You only see this if the answers got lost, for example because the PC went off in the middle of the search, or if it already sent the same text for a better version. Add or leave out a word, and it can search right away.

## Start over with the settings

Close the app and delete `%APPDATA%\DJ Helper\settings.json`. It holds the quality and player you chose, the folder you share, and the library if you chose one by hand.

`soulseek.json` next to it holds what was searched for and found. Leave it there, because it also remembers how long to wait. `replaced.json` holds which tracks you replaced. Without it, the old ones show up again. `answers.json` holds what your last searches for new tracks found, and you can delete it. `checked.json` holds the results of the checks. If you delete it while the app is closed, the next check looks at every track again. `copies.json` holds which files belong to your [copies](copies.md). Leave it there: without it, DJ Helper can't delete them, and copies that you imported show up as playlists. `gig.json` holds which files were found or converted for which track, so that nothing is made twice. You can delete it.
