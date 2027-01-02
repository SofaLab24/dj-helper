# DJ Helper guide

DJ Helper does two things with your rekordbox playlists.

**Get gig-ready** gets a playlist ready for a gig. It looks for better versions of the bad tracks and converts what your player doesn't take. It can also make the playlist small enough for your USB stick.

**Find new tracks** searches Soulseek for music you don't have yet, checks the file and puts it into your playlist.

It never changes your own music files, and only deletes [old versions](replacing-tracks.md#delete-the-old-versions) that have a better file of the same track, when you press the button for it. It only changes your rekordbox library when you press **Upgrade**, **Use new**, **Undo**, **Convert**, **AIFF everywhere**, **MP3 320 everywhere**, **Same file everywhere**, **Keep both**, or **AIFF**, **MP3 320** or **Add** for a new track, or start a gig with **Change it**, and makes a copy of the library first.

![The window: the playlists on the left, and the tracks of one playlist with their marks, quality, format and bit rate](pictures/window.png)

*The tracks in these pictures are made up.*

- [First check](first-check.md): from opening the app to your first gig-ready playlist
- [Get a playlist ready for a gig](copies.md): the choices, the steps in rekordbox, and how to delete a copy afterwards
- [Upgrade bad tracks](replacing-tracks.md): get better versions into your playlists without preparing a gig
- [Activity](replacing-tracks.md#activity): what is running, what needs you, and how to undo what is finished
- [Find new tracks](new-tracks.md): search Soulseek and add a version to your playlist
- [Fakes and quality](quality.md): what the marks and bars mean, and when not to trust them
- [What the players play](wont-play.md): the files each CDJ and XDJ takes
- [When something doesn't work](problems.md)

## What leaves your PC

DJ Helper collects nothing about you, and doesn't look for updates. It only goes online for Soulseek, when you log in or look for a better version or a new track. It disconnects when it's done, or five minutes after your last search for a new track.

- **Soulseek** gets your Soulseek name and password, and what you search for. The password isn't encrypted on the way, so take one that you use nowhere else.
- **Other people on Soulseek** can see your searches, your Soulseek name and your IP address.
- **The folder you share**, if you chose one, can be seen and downloaded by others while DJ Helper is connected. Nothing else on your PC is shared.

Your rekordbox library and the results of the checks stay on your PC.

Working on the app itself? See [For developers](development.md).
