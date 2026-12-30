# Copying a playlist for one export

[Back to the guide](README.md)

Sometimes a playlist needs another form for one gig. The club may have an older CDJ that doesn't play FLAC, or the WAVs don't fit on your stick. DJ Helper can make a copy of the playlist for that export, and delete it when you're done. Your own tracks and the original playlist stay as they are. If you always play on that CDJ, [change the playlist itself](wont-play.md#what-to-do-about-it) instead.

## Make a copy

1. Click the playlist and press **Make a copy** at the bottom. It takes the whole playlist, also when some tracks are ticked.
2. Choose which copy you want. The size is what the whole playlist will take on the stick.
   - **Small, as MP3 320** converts everything lossless, and OGG, Opus and WMA. MP3 and AAC stay as they are, because converting them again only makes them worse. The converted tracks play on every CDJ and XDJ.
   - **For the CDJ-2000**, or whichever player you chose at the top, converts only what won't or might not play there. It makes AIFF files. 24-bit tracks stay 24-bit, and anything above 48 kHz comes down to 44.1 or 48 kHz. Nothing else is lost.
3. Wait until it's done. 24 lossless tracks took about half a minute as MP3. You can keep using DJ Helper. Only **Replace** and **Undo** wait until the copy is ready. **Stop** deletes what was converted so far. Closing the app does the same.
4. In rekordbox, choose **File > Import > Import Playlist** and open the file that DJ Helper shows. With **Auto Analysis** on, rekordbox starts to analyze the new tracks by itself.
5. Export the playlist to your USB stick as usual.

You only see the choices that would change something. If there is nothing to convert, the button isn't there. It also isn't there while better versions are ready, so put those in first with **Change this playlist**, or your copy has the old ones. If something is being searched, it can be hidden until that ends.

![The list Copies, with a copy that is ready, how to import it, and the buttons Show in folder and Delete](pictures/copies.png)

The copy is in its own folder in `DJ Helper` in your Downloads, like `Friday (MP3 320)`. Only the converted tracks are in there, with the playlist file. For all other tracks, the playlist uses the files you have. The order is the same as in rekordbox.

Title, artist, album, genre, year, label, key, BPM, comment and cover come along. Cues don't: a converted track is new for rekordbox, so it starts without them, and it gets a new beat grid. A fake FLAC is still a fake after converting.

When the copy is ready, it also names the tracks that need a look:

- A track that can't be converted is in the copy with its original file.
- A track that stops in the middle is in the copy too. Your own file is cut off, so [replace it](replacing-tracks.md) and make the copy again.
- A track whose file is gone isn't in the copy.

## Delete it after the export

1. Click **Copies** on the left. It's there while you have at least one copy, and shows how much space they take.
2. Press **Delete** next to the copy. The converted files are gone for good, and not in the Recycle Bin. You can always make the copy again.
3. In rekordbox, delete the playlist of the copy.
4. Plug in all drives that have music on them.
5. Choose **File > Display All Missing Files** in rekordbox and delete what's listed there.

> **Never select the whole copied playlist and remove its tracks from the collection.** Your own tracks that didn't need converting are in it too. They would leave the collection with their cues. **Display All Missing Files** only lists tracks whose file is gone.

If a drive isn't plugged in, its tracks are missing for rekordbox too. Don't delete those. If you see a track of yours that is missing for another reason, use **Relocate** when you still have the file.

### What DJ Helper deletes

DJ Helper only deletes files that it converted itself, from the folder of that copy, and only while the original is there. Anything you put into the folder yourself stays.

A file whose original is gone stays, because it may be the only one you have. It also stays when the original is on a drive that isn't plugged in. A file that another program is using stays too. Close it there and press **Delete** again.

## Make the same copy again

Press **Make a copy** in the same playlist and choose the same kind. It only converts tracks that are new or changed, and deletes the converted files of tracks that left the playlist. In rekordbox, delete the old playlist of the copy, then import the file again.

## Copies in DJ Helper

DJ Helper doesn't show a copy that you imported as another playlist, and doesn't check its tracks. If you put a converted track into a playlist of your own, DJ Helper leaves out that track and still shows the playlist. Deleting the copy deletes the file of that track too.
