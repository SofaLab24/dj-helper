# How the window is designed

[Back to the guide](README.md) | [For developers](development.md)

Read this before you change the window or plan a feature that shows up in it. It says where things go and how they look, so that the window doesn't fill up again.

This is the window as it is now. [#44](https://github.com/SofaLab24/dj-helper/issues/44) plans a new one, made around the two things that DJ Helper is for, with icons and pictures in the place of sentences. This page changes together with it.

## Every part has one job

| Part | Job |
|---|---|
| Left | **Where you look:** the whole library, a playlist, a folder, the tracks it found better versions for, **New tracks**, which are your own searches on Soulseek, or **Copies** of playlists for an export. What you set up once is at the bottom |
| Top | **What is good enough:** the quality and the player, in one sentence. Then how many tracks there are, how much space they take, and how many need fixing |
| Middle | **The tracks:** one problem each, and what is happening to it |
| Right | **One track:** everything about the one you clicked |
| Bottom | **What you can do** with the ticked tracks, or with the whole list when nothing is ticked. **Download** needs ticks, because nobody wants all versions |

## Where a new feature goes

- **Something that can be wrong with a track** is a new text in **Problem**. It makes the track **To fix** or **Not sure**.
- **Something you can do with tracks** is a button at the bottom. It says what it does, and it works for one track and for a thousand. Only buttons that make sense right now are there, three at most. **Change this playlist** does everything that is ready: better versions that were found, and tracks to convert. It's called **Change these playlists** in a folder, **Change all playlists** in **Whole library**, and **Change 2 tracks** when some are ticked. **Make a copy** is only there for a playlist and always takes all of it. It isn't there while better versions are ready, because those come first, or when there are three other buttons.
- **A choice that a button needs** takes the place of the buttons, in the same bar, with **Back** and Esc as the way out. Each choice says what comes out, and one that changes nothing isn't there.
- **What happens to a track** is a short text in the column **What happens**: how far the search is, or **Convert to AIFF**. The column is only there when there is something in it.
- **Something that has nothing to do with fixing tracks**, like **Save list**, is a link in the line with the tabs.
- **Something to know about one track** is a new part on the right.
- **Another place to look for tracks**, like a USB stick, is a new line on the left.
- **A track that isn't there yet** starts in **Search tracks**. The line with **Look on Soulseek** is under the list, and stays at the bottom when the list is long. The versions are in **New tracks**.
- **Something that takes long** shows its progress in the row of each track and in a few words at the bottom. The rest keeps working, and there is a **Stop**. When two things run at once, it stops the one that the bar talks about.
- **A choice** belongs in the sentence at the top if it changes what is good enough. If it's made only once, it goes to the bottom left.

If a feature fits nowhere here, think about the feature again before you add a place. There are no new tabs, no screens on top of the list, no settings page and no window that asks "Are you sure?". Offer **Undo** instead.

## To fix, Not sure, Good

Every track is in exactly one of them. The sentence at the top decides.

- **To fix:** worse than you want, stops in the middle, won't play on the player, gone, or can't be read.
- **Not sure:** it may be worse than you want, or it might not play.
- **Good:** everything else. A WAV that is really worth 320k is good when you asked for 320k. The right side still says that it isn't lossless.

A track with several problems shows the worst one in its row: gone, can't be read, stops in the middle, won't play, quality, might not play. The right side shows all of them.

## New tracks

- Each search is a part of the list, with what was typed as its heading. The newest one is at the top. A grey line under the heading says what is going on, why there is nothing, or that you already have the track.
- A row is one version: name, length, best file and how many people have it, then how far the download is.
- When another search starts, the older ones only keep what was downloaded. Until then no row goes away.
- There are no tabs, no pink and no **Replace** in here, because nothing is to fix.

## Copies

- The line on the left is only there while there is a copy, with the space that all of them take.
- A row is one copy, with its own **Show in folder** and **Delete**. They are in the row because there are few copies, and picking one first would be a click more.
- Above the rows it says what to do next: how to import a copy that is ready, and what to clean up in rekordbox after deleting. It stays there until you go somewhere else.
- **Delete** has no **Undo**, because the copy can be made again.

## The look

It's a photocopied rave flyer: black on white, with one fluorescent ink.

- **The ink is a highlighter.** It only marks what is **To fix**: the problem in a row, the counts, the place in the picture where the sound stops (black on white if the track isn't to fix). Never use it for buttons, links, the mouse or decoration. The text on it is always black.
- **Everything else is black, white and grey.** **Not sure** has a dotted line under it. Good tracks have nothing.
- **Black blocks** show where you are: the chosen playlist, the chosen tab, the bar at the bottom.
- **Dots,** like in a coarse print, stand for sound that is missing.
- No round corners, shadows, gradients, icons, emoji or cards. Lines separate things. A thick black line is between two parts of the window, a thin grey one between two rows.
- **Light and dark** follow Windows. Dark is the negative: white on black with the same ink.

| Name in `ui.html` | Light | Dark | For |
|---|---|---|---|
| `--paper` | `#f6f6f6` | `#121212` | behind everything |
| `--toner` | `#111` | `#f3f3f3` | text, thick lines, black blocks |
| `--grey` | `#646464` | `#a0a0a0` | text that matters less |
| `--line` | `#c9c9c9` | `#3b3b3b` | thin lines |
| `--hover` | `#e9e9e9` | `#222` | under the mouse, and the row you clicked |
| `--ink` | `#ff4fa0` | `#ff4fa0` | to fix, and nothing else |

## Letters

Everything is set in Bahnschrift, which is part of Windows. It has a narrow cut, so there is no second font.

- **Narrow, bold capitals** (`font-stretch: 75%`) for names of playlists, tabs, buttons and headings.
- **Normal letters** for tracks and sentences. Names of tracks and files are never in capitals, because the owner has to recognize them.
- Sizes: 46 for the playlist, 23 for a heading, 16 for tracks and buttons, 15 for text, 13 for the second line. No others.
- The number of tracks and their size are at 13 next to the name of the playlist. A long name gets cut off, they don't.
- Long names end in `...` and show all of it under the mouse. In **New tracks** they have two lines, because the end says which version it is.

## Words

- Plain words that a DJ knows. "Sounds like 160k", and not "cutoff at 16.8 kHz". The numbers are on the right side.
- A button says what happens: **Change this playlist**, **Find better versions**. A text says what is going on, and what to do if something went wrong.
- Names of files and tracks come from strangers. They go in as text, never as HTML.

## How it behaves

- Clicking a track shows it on the right. The list never jumps or opens up.
- Ticking picks tracks for the buttons: one by one, a range with Shift, or all of them. Going to another list or tab takes the ticks away, and so does another quality or player. Searching keeps them, so you can search for one track, tick it, and search for the next.
- Each file is a row of its own, with the playlists it's in. After replacing, the new track takes the row of the old one until you go somewhere else or change the sentence at the top, so that **Undo** is still there. The counts change right away.
- The app answers in small letters at the bottom, like "3 tracks replaced". Nothing pops up over the list.
- Up and Down go through the list, Space ticks, Enter shows the track on the right in a small window, Ctrl+A ticks all, Ctrl+F searches, Esc closes what is open.
- The day a track was added makes room for **What happens** when the list is narrow.
- Below 1100 pixels the right side lies over the list and can be closed. The smallest window is 860 by 560, and everything has to work there.
- Things only move when they show progress.

## Before a change is finished

1. Look at the real window in light and dark, at the normal and at the smallest size, with a long playlist name, a list of 1000 tracks and an empty one.
2. Use it with the keyboard only.
3. Count the clicks for the steps in the ticket.
4. Draw the pictures of the guide again with `docs\pictures.py` and look at them.
5. If a rule here had to change, change it here in the same pull request.
