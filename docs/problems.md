# When something doesn't work

[Back to the guide](README.md)

## Windows says it protected your PC

Click **More info > Run anyway**. Windows says this about small programs that few people have downloaded.

## It can't find my rekordbox library

The app finds it by itself, also when you moved it in the settings of rekordbox. If it doesn't, click the small text at the bottom of the start screen and choose the file `master.db`. It's usually in `%APPDATA%\Pioneer\rekordbox`.

## It can't read my rekordbox library

It has to be the library of rekordbox 6 or 7. If it is, a rekordbox update may have changed how it gets saved, and DJ Helper needs an update too. **Choose a folder** still works.

## Missing tracks

rekordbox knows these, but the file isn't where it was. If they are on an external drive, plug it in and check again. If you moved the files, open **File > Display All Missing Files** in rekordbox and use **Relocate**.

## A playlist or track isn't there

- Intelligent playlists aren't shown, because rekordbox only saves their rules.
- Tracks from streaming services aren't shown, because there is no file to check.

## A track couldn't be read

The file is damaged or isn't really audio. Click it to see why, and try to play it. If it doesn't play, download it again.

## Start over with the settings

Close the app and delete `%APPDATA%\DJ Helper\settings.json`. It holds the quality and player you chose, and the library if you chose one by hand.
