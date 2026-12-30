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

For one gig, [make a copy of the playlist](copies.md) for that player. DJ Helper converts what won't play, and you delete the copy after the export.

To fix a track for good, do it yourself:

| The app says | What helps |
|---|---|
| FLAC or Apple Lossless doesn't play | Convert it to AIFF. It sounds the same, and AIFF can hold the artist and title |
| 32-bit WAV doesn't play | Convert it to 24 bit |
| 96 kHz is too high | Convert it to 48 or 44.1 kHz |
| Some players refuse the way this WAV was saved | Convert it to AIFF. Some CDJs show error E-8305 for these |
| MP3 called .wav | The file has the wrong ending. Rename it to what it really is |
| OGG, Opus or WMA doesn't play | Look for another version. Converting it makes it a little worse |

rekordbox sees a converted or renamed file as a new track, so set your cue points after that.

A track can also fail because of the USB stick, for example how it was formatted or exported. The app can't see that.
