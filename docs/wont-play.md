# What the players play

[Back to the guide](README.md)

A track can sound perfect and still refuse to load on the player. The list doesn't show that, because it only matters for a gig. **Get gig-ready** takes care of it.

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

Click the playlist, press [**Get gig-ready**](copies.md) and choose your player. It converts what won't or might not play there:

- **WAV, AIFF, FLAC and Apple Lossless** become AIFF, which plays on all of these players and sounds the same. If you choose **MP3 320**, they become MP3s.
- **OGG, Opus, WMA, or an MP3 that is called .wav:** it looks for a better version first, because converting makes these a little worse. If nobody has one, they become MP3s.

Some CDJs show error E-8305 for a WAV that was saved oddly. As AIFF it plays.

A track can also fail because of the USB stick, for example how it was formatted or exported. The app can't see that.
