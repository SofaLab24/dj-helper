# Replacing bad tracks

[Back to the guide](README.md)

First choose which tracks you want to replace. Click a playlist, or stay on **Whole library**. Then choose **Below 320k** next to the search box, or whatever is too low for you. You can also open one of the tabs, like **Fake**.

The buttons below the tracks work with exactly the tracks you see. **Find better versions** looks for them on Soulseek by itself. **Save list** makes a list, so you can do it yourself.

## Find better versions

### The first time

1. Press **Find better versions**. It asks for a Soulseek name and password.
2. Use a second account, not the one you use in SoulseekQt. An account can only be logged in once at a time. You can also type a new name and password, and Soulseek makes the account when you log in.
3. Choose a folder to share, if you want. Others can download what is in it, and nothing else. You can leave it empty, but many people refuse those who share nothing.
4. Press **Log in and start**.
5. Windows may ask if DJ Helper can use the network. It's fine to allow it. If you don't, it still works, but it can reach fewer people.

After that, the button starts right away.

### While it looks

It takes one track after the other and skips the ones that are fine already. For each one it searches, downloads the best file that fits and checks it. If that's a fake, it deletes the download and tries the next one, up to five times. If a download hasn't started after 10 seconds, it asks the next person too and takes the file from whoever starts first. If nobody starts, it gives up on that track after 3 minutes at most.

You can keep using the app, and the PC doesn't go to sleep. **Stop** ends it, and **Find better versions** goes on later. If you close the app it stops too. Tracks it was still working on may then have to wait until the next day, because it never sends the same search twice in 24 hours.

It goes slowly on purpose, because Soulseek blocks people who search too much. The searches set the pace: there are at least 20 seconds between two of them, so about 3 tracks a minute. 113 tracks take about 40 minutes. Up to five downloads run next to the searches, and the last ones can take a little longer. When the connection is lost, everything waits for 35 minutes.

### What it found

Press **See results** to see each track:

![The results, with found tracks and one where all files were fake](pictures/better-versions.png)

- **Found**: the new file passed the check. You can play it here or show it in its folder.
- **Only fakes**: there were files, but none were good enough.
- **Not found**: nobody had a file that fits, or it didn't arrive.

The new files are in the folder `DJ Helper` in your Downloads. Your own files are never replaced. Listen to the new ones before you import them into rekordbox, because [some fakes pass the check](quality.md#when-not-to-trust-it).

A new file is never below the quality you chose. With **Any quality**, and in the tab **Won't play**, it looks for 320k or better. It only takes FLAC if you chose a player that plays it. Without a player it takes files that every player plays.

### The shared folder and logging out

Click your Soulseek name below the tracks. There you can change the shared folder, stop sharing, or press **Log out**. That stops the search and removes your name and password from this PC. DJ Helper only connects to Soulseek while it looks for tracks.

## Save list

**Save list** makes a text file with one track per line, like `Artist - Title`. You can copy the lines into a search one by one.

Press the button and choose where to save it. The file opens right away. It has the tracks you see, in the same order. A track that is there twice gets one line.

The names come from the tags in the file. Without tags they come from the file name, and then a line can look odd or miss the artist. Look over those before you search.

After you download something yourself, check it with **Choose a folder** before you import it. A file that says 320 can be a fake again.
