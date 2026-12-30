# Won't play

[Back to the guide](README.md)

A track can sound perfect and still refuse to load on the player. Choose your player in the sentence at the top. The app remembers it. If you leave it at **every CDJ and XDJ**, a track is only good when all of them play it.

- **Won't play** tracks are in the tab **To fix**.
- **Might not play** tracks are in **Not sure**. It depends on the player and its firmware, so try them before the gig.

Click a track to see which players refuse it, and why.

![The tab To fix with the CDJ-2000NXS chosen, a track that stops in the middle, and two that won't play](pictures/wont-play.png)

## What the players play

All of them play MP3, AAC, WAV and AIFF. WAV and AIFF have to be 16 or 24 bit. None of them play OGG, Opus or WMA.

| Player | FLAC | Apple Lossless | Highest sample rate |
|---|---|---|---|
| CDJ-3000X | yes | yes | 96 kHz |
| CDJ-3000 | yes | yes | 96 kHz |
| CDJ-2000NXS2 | yes | yes | 96 kHz |
| CDJ-1500X | yes | yes | 48 kHz |
| CDJ-2000NXS | no | no | 48 kHz |
| CDJ-900NXS | no | no | 48 kHz |
| CDJ-2000 | no | no | 48 kHz |
| CDJ-900 | no | no | 48 kHz |
| CDJ-850 | no | no | 48 kHz |
| CDJ-350 | no | no | 48 kHz |
| OPUS-QUAD | yes | yes | 96 kHz |
| OMNIS-DUO | yes | yes | 48 kHz |
| XDJ-AZ | yes | yes | 96 kHz |
| XDJ-1000MK2 | yes | yes | 48 kHz |
| XDJ-1000 | no | no | 48 kHz |
| XDJ-700 | no | no | 48 kHz |
| XDJ-XZ | yes | no | 48 kHz |
| XDJ-RX3 | yes | no | 48 kHz |
| XDJ-RX2 | no | no | 48 kHz |
| XDJ-RX | no | no | 48 kHz |
| XDJ-RR | no | no | 48 kHz |
| XDJ-R1 | no | no | 48 kHz |

For MP3 and AAC it's 48 kHz on every player. The XDJ-XZ needs firmware 1.10 or newer for FLAC.

This comes from the manuals. For the CDJ-2000, XDJ-700 and XDJ-1000MK2 it comes from other sources, because their manuals couldn't be opened.

## What to do about it

A WAV, AIFF, FLAC or Apple Lossless track that is good enough and complete only has to be converted. DJ Helper doesn't look for a better version of it. Its row says **Convert to AIFF**.

1. Click the playlist, and tick the tracks if you don't want all of them.
2. Choose at the bottom:
   - **Change this playlist** puts the converted tracks in place of the old ones, only in this playlist. Close rekordbox first. [Replacing tracks](replacing-tracks.md#put-the-new-track-in-place-of-the-old-one) says more about it.
   - [**Make a copy**](copies.md) leaves this playlist alone and makes a second one, which you can delete after the export.
3. Open rekordbox, select the new tracks and choose **Analyze Track**.

As AIFF a track plays on all of these players and sounds the same. 24 bits stay 24, 32 bits become 24, and anything above 48 kHz comes down to 44.1 or 48 kHz. Title, artist and cover come along. Cues don't.

When you checked a folder there is no playlist to change, so the row only says what is wrong.

Two kinds of files need something else:

- **OGG, Opus or WMA:** look for [a better version](replacing-tracks.md#find-better-versions). Converting it makes it a little worse.
- **MP3 called .wav:** the file has the wrong ending. Rename it to what it really is.

rekordbox sees a converted or renamed file as a new track, so set your cue points after that. Some CDJs show error E-8305 for a WAV that was saved oddly. As AIFF it plays.

A track can also fail because of the USB stick, for example how it was formatted or exported. The app can't see that.
