# How the window is designed

[Back to the guide](README.md) | [For developers](development.md)

Read this before you change the window or plan a feature that shows up in it. It says where things go and how they look, so that the window doesn't fill up again. `tests/ui/test_design.py` reads the limits and the words from this page, and fails when the window breaks them.

## Every part has one job

| Part | Job |
|---|---|
| Left | **Where you look:** all tracks, a playlist, a folder, or a copy right under its playlist, which only says what it's for, like **CDJ-2000**. Two copies of a playlist for the same thing show their whole name. A red number counts the fakes, and an orange one the tracks that aren't sure. Under the mouse it says so in words. A long name is cut off, but never the numbers. **Activity** shows a wheel and how many tracks are left, or how many need you. **Settings** has what you need once |
| Header | **What you can do with this playlist:** **Find new tracks** and **Get gig-ready** |
| Above the list | **Which tracks you see:** one chip for each kind of track, and the search. A track is in exactly one of them, and one with a question is **Not sure**. Between them is **Upgrade 12**, for the bad ones that you see. Under **320** it's for all of those, and its bars are three green ones, because an MP3 320 only gets better by being lossless. Under **Lossless** it's **Convert 3**, for the good WAV, FLAC, Apple Lossless and refused AIFF files in a playlist. Under **All** they don't count, because they aren't bad. A chip changes its number and nothing else. The chip that is on has a line below it and no fill, because only buttons are filled. How long the upgrade takes at least is under the mouse. All of them are always there, also with a 0, so that the bar is the same in every playlist. **Upgrade 0** and **Convert 0** can't be pressed |
| List | **The tracks,** one row for each, also when there are several files of it. The row is about the file in the playlist, or about the worst one that a playlist there uses. Or the versions that people have while you look for new ones. At the end of a row is what you can do with that track, or what is happening to it |
| Right | **One track:** everything about the one you clicked. It lies over the list. **Versions** has a line for each file of the track, the best one first, with a play button, the size, the playlists and the cues. The file that the row in the list is about has a darker background. While an upgrade asks, and after **Download** in a folder, **The new one** is the first line, and yours is below it. When the file of the row is gone, its playlists stand above **Versions** |
| Activity | **What the app does and did:** in the middle, like a playlist. First what needs you, then what is running, then what is finished, by day. **Stop all** is in the header, and the buttons for **Same file everywhere** and the old versions are next to the chips |
| Bar at the top | **What you have to do,** like closing rekordbox, or why it waits. Most of the time it isn't there |

The window of **Get gig-ready** is the only one over the page, apart from the login. The playlists stay visible next to it, because that's where the copy shows up.

## Where a new feature goes

- **Something that is wrong with a track** gets one of the five marks, and a sentence on the right. A new mark is the last way out.
- **Something you can do with a track** is the button at the end of its row, and on the right. For many tracks it's the button next to the chips, which stays in its place and counts the tracks that you see. Small bars in it show what you get.
- **Something for a gig** is a choice in the window of **Get gig-ready**, as a picture with a word. It has to fit into the three tiles.
- **Something to know about a track** goes to the right side. A new column needs a very good reason.
- **Another place with tracks**, like a USB stick, is a line on the left.
- **Something that takes long** shows its progress in its row and in **Activity**, and can be stopped.
- **Something you set once** goes into **Settings**.

If a feature fits nowhere here, think about the feature again before you add a place. There are no tabs, no settings page and no window that asks "Are you sure?".

## Limits

| What | At most |
|---|---|
| Large buttons in the header | 2 |
| Chips above the list | 7 |
| Buttons at the end of a row | 1 |
| Buttons at the end of a row with a question | 2 |
| Sizes of letters | 40, 28, 20, 16, 14 |

In the window of **Get gig-ready**, a question also has **Old** and **New** to listen to, and in **Activity** it has a button that plays the new one. The choice between **AIFF** and **MP3 320** for a new track counts as a question too, and so does **Add**, **Your MP3** or **Undo** next to one of them. A heading has one line of text under it. A search for new tracks can have a second one, when you have the track already, and the line that counts the files may wrap. The chips, the button and the search are always in one line, also in the smallest window with four digits in three of the chips. That's what the smallest window is made for. Every list of tracks has the same columns in the same order: play, mark, Track, Time, Quality, Format, Bit rate. **Activity** has the name, what it was, the bars before and after, and the button. Only names of playlists, tracks and files may be cut off, and in **Activity** why something didn't work. They show all of it under the mouse.

## Marks, bars and colours

Green is good or starts something, orange needs your ears, red is bad, and everything normal is white (black in light mode). Each one also has its own shape, for people who can't tell red from green.

| Mark | Shape | Bars | Shape |
|---|---|---|---|
| Good | check in a green ring | Lossless | three, green |
| Real, but below 320 | check in a grey ring | 320 | two, white |
| Not sure | **?** in an orange square | Below 320 | one, red |
| Fake | x in a red disc | Not sure | hollow, orange |
| Broken | **!** in a red frame | Not checked yet | grey, with an empty ring as the mark. New tracks have no mark until they are checked |

| Name in `look.css` | Light | Dark | For |
|---|---|---|---|
| `--bg` | `#f4f4f1` | `#151618` | behind the list |
| `--side` | `#e9e9e5` | `#1b1c1f` | the left |
| `--panel` | `#fff` | `#222428` | buttons, the right side, what is chosen |
| `--hover` | `#eaeae6` | `#25272b` | under the mouse |
| `--text` | `#17181a` | `#f3f3ef` | text |
| `--grey` | `#5f6268` | `#a0a3a9` | text that matters less |
| `--off` | `#cbcbc6` | `#44474d` | bars that are off, thin rings |
| `--good` | `#12915a` | `#3ddc84` | good |
| `--bad` | `#d83a2c` | `#ff5c4d` | fake, broken, below 320 |
| `--ear` | `#b96d00` | `#ffae35` | not sure |
| `--go`, `--warn` | `#3ddc84`, `#ffae35` | the same | the button that starts something, and what waits for you. The text on them is `--ink`, `#111` |

Everything is set in Bahnschrift, which is part of Windows. Its narrow bold capitals are for headings and large buttons. Names of tracks are never in capitals. Light and dark follow Windows, and things only move when they show progress.

## Words on buttons

A button says what happens, in words that a DJ knows. The same thing has the same word everywhere. A new word goes into this list first.

| Words | What they mean |
|---|---|
| **Find new tracks**, **Find "..." as a new track**, **Done** | search Soulseek, search it for what you typed, and back to the playlist |
| **Get gig-ready**, **Start** | open the choices for a gig, and begin. In a copy, **Get gig-ready** takes the place of **Gig-ready** when the copy isn't finished or its playlist changed |
| **45%**, **Almost**, **Gig-ready** | in the place of **Get gig-ready**: how far it is, it needs your ears, or the last steps. After **Change it**, **Gig-ready** stays until something else starts, the library is checked again, you undo something or a new track goes in |
| **AIFF**, **MP3 320** | download a new track as this, and put it at the end of the playlist. **AIFF** is only there if somebody has it lossless. In **All tracks** and in a folder of playlists it only goes into the rekordbox library. When you have the track as an MP3 or worse, the new one takes its place in every playlist |
| **Your MP3** | next to **AIFF**: put the MP3 that you have into the playlist, without a download |
| **MP3 320**, **320+**, **Lossless**, **New copy**, **Update copy**, **Change it** | the choices for a gig: small, good, or lossless for a big system, a second playlist or this one. **New copy** says **Update copy** when that copy is already there. With **MP3 320**, **Change it** is grey, because that's always a copy |
| **Open rekordbox**, **Start again**, **Try again** | the first of the last steps, back to the choices after **Change it** or when the playlist changed while a copy was made, and after something went wrong, also in **Activity** |
| **Delete this copy** | delete what was converted for it |
| **All**, **Fake**, **Not sure**, **Below 320**, **Broken**, **320**, **Lossless** | the chips above a playlist: only show these |
| **Activity** | everything that is running, that needs you and that is finished |
| **5 versions** | what a search found, in **Activity**. It goes there |
| **Needs you**, **Now**, **Done**, **Gigs**, **Didn't work** | the chips in **Activity**. **All** is there too |
| **Good or fake**, **Track**, **Time**, **Quality**, **Format**, **Bit rate** | the headings: sort by this, then the other way around, then like before. **Good or fake** is two arrows, because the column is only as wide as a mark. Above **AIFF** and **MP3 320** it says **Add as**, which sorts nothing. While several new tracks are on their way, **Stop all** is there instead |
| **Upgrade** | find a better one and put it into every playlist. For an MP3 320 that's a lossless one, and then the button has three green bars and isn't green itself. Above the list it says how many, like **Upgrade 12** |
| **Convert**, **Convert to AIFF** | turn a good WAV, FLAC, Apple Lossless or refused AIFF in a playlist into an AIFF and put it into every playlist. Above the list under **Lossless** it says how many, like **Convert 3**, and **Convert to AIFF** is on the right |
| **AIFF everywhere**, **MP3 320 everywhere**, **Same file everywhere 7** | put the best file of a track into every playlist that has one of its files. In a row, it takes the place of **Upgrade**. **Same file everywhere 7** is in **Activity**, next to the chips, while playlists use different files |
| **Add** | the same for a track that you have or that is downloaded already. After a download, the other format is next to it |
| **Download** | only when you check a folder, in the place of **Upgrade**: get the file, without a playlist. Its row in **Activity** says **Download** too |
| **Delete 2 old versions**, **Delete the old version** | the files that have a better one of the same track go to the Recycle Bin: in **Activity** those of all tracks, on the right those of this one. How many and how big is in it, or under the mouse when there is less room. "the" is left out then too. One with more cues than the file that stays, or that may not be the same track, only has the button on the right. It says **Deleting** while it reads the files that stay. Why a file has to stay is below its line under **Versions** |
| **Undo**, **Undo all**, **Undo, put the old one back**, **Undo, put the old ones back**, **Undo, take it out again** | the old track goes back into its playlists, and a new one leaves its playlist. **Undo all** is in **Activity**, for a gig with **Change it**. **Undo** also takes back what you said about a track, and a gig that asked about it asks again |
| **Use new**, **Keep old**, **Keep both** | take the new one, stay with yours, or keep both files when one that would leave a playlist has more cues. After **Keep both**, a new AIFF goes right below that one, and **Activity** tells you when it has the cues. Pressing it there ends that |
| **Same track**, **Another track** | your answer in **Activity** when two files may be the same track. It isn't about good or fake, so the track isn't **Not sure** because of it |
| **Good**, **Fake** | your answer when the app isn't sure, in the list and for a gig |
| **No, it's good** | the app calls it a fake, and you know better. Only on the right |
| **Play**, **Play new**, **Old**, **New** | listen to it. **Play new** is in **Activity**, and the short ones are for the window of the gig |
| **Show the file** | open its folder. In **Activity** it's where **Undo** is, for a track from **Download** |
| **Stop**, **Stop all**, **Stopping**, **Close** | end the work that it's next to and keep what is finished. For new tracks, one next to the wheel only ends the search. Everything else goes on. In **Activity**, **Stop all** ends the upgrade or the gig, and all new tracks. What an upgrade asked still waits for the answer. When something else starts or the app closes before that, it goes to **Didn't work** as "Not answered". **Stop** in a row ends only that track, search or gig. **Close** only puts something away |
| **Search again** | next to a search that is over, where **Stop** was. It sends the same words once more, and what is new comes below |
| **Settings**, **Look again**, **My rekordbox library**, **Another library**, **Find my rekordbox library**, **Check a folder**, **Check another folder** | what the app looks at |
| **Skip** | get gig-ready without Soulseek. It's next to **Log in**, and next to **Stop** while Soulseek is down |
| **Soulseek**, **Log in**, **Log out**, **Choose folder**, **Share nothing** | the account, and what others can download |

## Words in a row

After **Keep both**, the row says **Set the cues** until the new file has as many cues and loops as the file with the most. Which file it is and where it is stands under the mouse, and **AIFF everywhere** takes the place of the words there.

While you look for new tracks, these words at the end of a row say how it is. The button for it takes their place under the mouse.

| Words | What they mean |
|---|---|
| **In Friday**, **In rekordbox** | a new track is in this playlist, or in the library if you didn't choose a playlist. The row shows the file that is there. When that is an MP3 and people have it lossless, **AIFF** is under the mouse |
| **You have it** | it's in the library, but not in this playlist. When yours is an MP3 and people have it lossless, the row shows the lossless one, with **AIFF** and **Your MP3** instead of these words |
| **Downloaded** | the file is there, but not in rekordbox |
| **Use new**, **Keep old** | the question of an upgrade is in this row too, for a track with cues. Space and the play button play the new one |
| **May be another version** | next to **Undo**, in the row of the search and in **Activity**: you chose it, but the sound isn't the same for sure. In the playlist it's under the mouse |
| **Not added** | something was in the way. The reason is under the mouse |
| **12 files** | a search that runs, in **Activity**. When it's over, **5 versions** takes its place, or **Nobody has it**, **Only as MP3 192** or **Stopped** |
| **Waiting** | for its turn, until rekordbox is closed, or until a gig is ready |
| **Converting** | the download is good, and becomes an AIFF or an MP3 320 |

## How it behaves

- When the app finds out that two files are the same track, their rows become one. What was open or had the keyboard stays on that track, also when it doesn't fit the chip anymore. It leaves when you go to another list or chip.
- Closing something never stops the work. Only **Stop** does, and closing the app.
- There is **Undo** instead of a question. **Delete this copy** has none, because the copy can be made again. An old version goes to the Recycle Bin, and can be restored there.
- A button that isn't the next step for a track only shows under the mouse, like **Undo** and **Upgrade**. Under its own chip and in **Activity** it always shows, apart from **Try again**.
- What waits for Soulseek shows a wheel. Next to a search it turns from Enter until the search is over.
- The list never jumps. A new track takes the row of the old one until you go to another list. While a search runs, new versions come at the end. In **Activity**, what is under the mouse stays where it is when something else comes or goes.
- Up and Down go through a list, Enter opens or adds, Space plays, Ctrl+F searches. Esc closes what is on top, and the focus goes back to where it was.
- What the app has to say shows up at the bottom for a few seconds, also over the window of **Get gig-ready**. It never covers a button of a question there.
- Names come from strangers. They go in as text, never as HTML.
- The smallest window is 1200 by 600, and everything has to work there.

## Before a change is finished

1. Look at the real window in light and dark, at the normal and at the smallest size, with a long playlist name, a list of 1000 tracks and an empty one.
2. Use it with the keyboard only.
3. Count the clicks for the steps in the ticket.
4. Draw the pictures of the guide again with `docs\pictures.py` and look at them.
5. If a rule here had to change, change it here in the same pull request.
