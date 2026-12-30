# When something doesn't work

[Back to the guide](README.md)

## Windows says it protected your PC

Click **More info > Run anyway**. Windows says this about small programs that few people have downloaded.

## It can't find my rekordbox library

The app finds it by itself, also when you moved it in the settings of rekordbox. If it doesn't, click the underlined text at the bottom of the start screen and choose the file `master.db`. It's usually in `%APPDATA%\Pioneer\rekordbox`.

## It can't read my rekordbox library

It has to be the library of rekordbox 6 or 7. If it is, a rekordbox update may have changed how it gets saved, and DJ Helper needs an update too. Checking a folder still works.

## Missing tracks

rekordbox knows these, but the file isn't where it was. If they are on an external drive, plug it in and press **Again** at the top left. If you moved the files, open **File > Display All Missing Files** in rekordbox and use **Relocate**.

## A playlist or track isn't there

- Intelligent playlists aren't shown, because rekordbox only saves their rules.
- Tracks from streaming services aren't shown, because there is no file to check.

## A track can't be read

The file is damaged or isn't really audio. Click it to see why, and try to play it. If it doesn't play, download it again.

## A track wasn't replaced

Click the track, and the right side says why. [When it doesn't replace a track](replacing-tracks.md#when-it-doesnt-replace-a-track) says what to do about it. If the file may be read-only, right-click it, open **Properties** and take the tick away at **Read-only**.

If the PC went off in the middle of replacing, the track can be damaged. The old file is in `DJ Helper\Old files` in your Downloads. Copy it back over the track.

## Soulseek closed the connection, and it waits

This can happen when Soulseek blocks you for a while, or when your internet is gone. DJ Helper waits for 35 minutes and goes on by itself. The text at the bottom says at what time. If it's lost again right away, it waits 70 minutes, and after that it gives up. Closing the app doesn't make the wait shorter. Don't log in with another program in the meantime, because that can make a block longer.

## The account was logged in somewhere else

An account can only be logged in once at a time. Close the other program, like SoulseekQt, or use a second account: click your name at the bottom left, press **Log out**, then **Find better versions**.

## Already searched for today

DJ Helper sends the same search only once in 24 hours, and forgets the answers when you close it. If it was closed in the middle of a track, that one has to wait. Click the track to see until when.

## Start over with the settings

Close the app and delete `%APPDATA%\DJ Helper\settings.json`. It holds the quality and player you chose, the folder you share, and the library if you chose one by hand.

`soulseek.json` next to it holds what was searched for and found. Leave it there, because it also remembers how long to wait.
