# When something doesn't work

[Back to the guide](README.md)

## Windows says it protected your PC

Click **More info > Run anyway**. Windows says this about small programs that few people have downloaded.

## It can't find my rekordbox library

The app finds it by itself, also when you moved it in the settings of rekordbox. If it doesn't, press **Find my rekordbox library** on the start screen, or **Settings > Another library**, and choose the file `master.db`. It's usually in `%APPDATA%\Pioneer\rekordbox`.

## It can't read my rekordbox library

It has to be the library of rekordbox 6 or 7. If it is, a rekordbox update may have changed how it gets saved, and DJ Helper needs an update too. Checking a folder still works.

## Missing tracks

rekordbox knows these, but the file isn't where it was. If they are on an external drive, plug it in and press **Settings > Look again**. If you moved the files, open **File > Display All Missing Files** in rekordbox and use **Relocate**.

## A playlist or track isn't there

- Intelligent playlists aren't shown, because rekordbox only saves their rules.
- Tracks from streaming services aren't shown, because there is no file to check.
- A playlist with a track in it that DJ Helper converted for a [copy](copies.md) isn't shown. If it's one of your own, take that track out in rekordbox and press **Settings > Look again**.

## A track can't be read

The file is damaged or isn't really audio. Click it to see why, and try to play it. If it doesn't play, press **Upgrade**.

## A track wasn't upgraded

Click the track, and the right side says why. [When there is no better one](replacing-tracks.md#when-there-is-no-better-one) explains the short texts in the row.

- **Close rekordbox, then it goes on by itself:** it's still open. After a few seconds DJ Helper sees that it's closed.
- **Another program uses your rekordbox library:** open rekordbox, close it and try again. It may not have closed properly.
- **Your rekordbox library looks different than expected:** a rekordbox update may have changed how it gets saved. Nothing was changed, and DJ Helper needs an update before it can upgrade or add tracks.
- **Another program uses it:** the new file may be playing in a music player. Close it there and try again.

## A new track wasn't added

The row says **Not added**. Put the mouse on it to see why, and press **Add** to try again. The reasons are mostly the same as for [upgrades](#a-track-wasnt-upgraded). The file isn't downloaded again.

## A playlist doesn't get gig-ready

- **There is not enough space on the disk:** the new files go to your Music folder, so make space on that drive and press **Try again**.
- **This playlist was only checked in part:** you stopped the check. Press **Settings > Look again** and let it finish.
- **DJ Helper is getting another playlist ready:** it does one at a time. Wait for it, or stop it.
- **It says Almost:** some tracks need your answer. [Almost](copies.md#almost) says what to do.
- **Some files stay after Delete this copy:** [What DJ Helper deletes](copies.md#what-dj-helper-deletes) says why.

## Get the old library back

DJ Helper copies your rekordbox library before it changes it. The newest five copies are in `%APPDATA%\DJ Helper\Library copies`, with the date and time in their names. For a single track, [Undo](replacing-tracks.md#your-old-tracks-and-undo) is easier. To go back to a copy:

1. Close rekordbox.
2. Open `%APPDATA%\Pioneer\rekordbox`. If there is a file `master.db-wal`, rekordbox didn't close properly. Open it and close it once more.
3. Move `master.db` to another folder, so you still have it. Everything you did in rekordbox since the copy was made is only in there.
4. Copy the newest file from `Library copies` over, and rename it to `master.db`.
5. Open rekordbox.

If you moved the library in the settings of rekordbox, `master.db` is in the folder you chose. The new files stay where they are. If you want them, import them into rekordbox.

## Soulseek closed the connection, and it waits

This can happen when Soulseek blocks you for a while, or when your internet is gone. DJ Helper waits for 35 minutes and goes on by itself. The bar at the top says so. If it's lost again right away, it waits 70 minutes, and after that it gives up. Closing the app doesn't make the wait shorter. Don't log in with another program in the meantime, because that can make a block longer.

## The account was logged in somewhere else

An account can only be logged in once at a time. Close the other program, like SoulseekQt, or use a second account: press **Settings > Soulseek**, then **Log out**, and start again.

## Start over with the settings

Close the app and delete `%APPDATA%\DJ Helper\settings.json`. It holds what you chose for each playlist in **Get gig-ready**, the folder you share, and the library if you chose one by hand.

`soulseek.json` next to it holds what was searched for and found. Leave it there, because it also remembers how long to wait. `replaced.json` holds which tracks you upgraded, and which old versions you deleted. Without it, the old ones show up again. `undo.json` holds what **Undo** needs to put them back, so leave it there. `activity.json` holds what the app did in the last week, and what you can still undo. You can delete it, and **Undo** still works. `answers.json` holds what your last searches for new tracks found, and you can delete it. `checked.json` holds the results of the checks. If you delete it while the app is closed, the next check looks at every track again. `said.json` holds which tracks you called good or fake. You can delete it, and then the app asks you again. `versions.json` holds which files sound the same. You can delete it, and then the app compares them again. `copies.json` holds which files belong to your [copies](copies.md). Leave it there: without it, DJ Helper can't delete them, and copies that you imported show up as playlists. `gig.json` holds which files were found or converted for which track, so that nothing is made twice. It also holds which tracks **Upgrade** leaves out, because nobody had better or you kept yours. You can delete it.

## Something else is wrong

[Report it on GitHub](https://github.com/SofaLab24/dj-helper/issues/new?template=problem.yml). You need a free account there. Say what you clicked, what happened, and what should have happened.

Everybody can read the report. Cover the names of tracks and folders in a picture if you want to keep them to yourself, and don't attach your rekordbox library or anything from `%APPDATA%\DJ Helper`.

If it's a security problem, [report it privately](../SECURITY.md).
