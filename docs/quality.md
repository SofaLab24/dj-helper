# Fakes and quality

[Back to the guide](README.md)

A track is fake when the file claims more than it has. The usual case is a low quality MP3 or a YouTube rip that somebody saved again as MP3 320 or WAV. The file gets bigger, but the lost sound doesn't come back.

A file that stops in the middle is a fake too. It says how long the track is, but the end is missing because a download or a copy broke off.

## Choosing what is good enough

The sentence at the top says what a good track is. Choose **320k or better**, for example, and every track goes by what it's really worth:

- a WAV that is only as good as MP3 320 is fine, because it still sounds good
- an honest MP3 128 needs fixing, although it isn't fake

With **as good as it says**, only tracks that claim too much need fixing. The second part of the sentence is about [your player](wont-play.md). The app remembers both.

## What the tabs mean

| Tab | What is in it | What to do |
|---|---|---|
| **To fix** | Worse than you want, stops in the middle, won't play on your player, gone, or can't be read | [Replace or convert it](replacing-tracks.md), or see below |
| **Not sure** | May be worse than you want, or might not play | Look at the picture and listen |
| **Good** | Everything else | Play it |

A track can have more than one problem. The list shows the worst one, and the right side shows all of them.

| Problem | What it means |
|---|---|
| **Sounds like 160k** | It's a fake. The sound stops where a much smaller file would stop |
| **Only 192k** | It's honest about it, but you want more |
| **Maybe 160k** | Suspicious, but it could be real |
| **Hard to tell** | Too short, too quiet or too unusual to judge |
| **Stops after 3:21** | The rest of the file is missing, and below it you see how long it should be. Until then it can sound fine, so look for a better version, or download it again |
| **Won't play**, **Might not play** | A CDJ or XDJ can refuse it. This has nothing to do with quality. See [Won't play](wont-play.md) |
| **File is gone** | rekordbox knows the track, but the file isn't there. See [Missing tracks](problems.md#missing-tracks) |
| **Can't be read** | The file is damaged, or it isn't really audio. See [A track can't be read](problems.md#a-track-cant-be-read) |

## Reading the picture

Click a track, and the right side shows its picture. Time goes from left to right, and high sounds are at the top. The louder the sound, the darker it is. With Windows set to dark it's the other way around.

![A fake MP3 320, with dots above 16.8 kHz where the sound is missing](pictures/track.png)

When the quality is fake, everything above one height is missing, as if cut with a ruler. The dots show that part. It's missing for the whole track, also in the loudest parts. A real MP3 320 reaches about 20 kHz, and a real WAV goes to the top.

These are the usual heights:

| Sound stops at about | Typical for |
|---|---|
| 16 kHz | MP3 128 |
| 17 kHz | MP3 160 |
| 19 kHz | MP3 192 |
| 20 kHz | MP3 320, or Opus from YouTube |
| 22 kHz | WAV, FLAC, AIFF: the whole range |

Hardly anyone hears 20 kHz. It matters because it shows that the track was squeezed before, and that also hurts the parts you do hear, like cymbals and claps on a big system.

## When not to trust it

- **YouTube to MP3 320 can look fine.** YouTube's own sound (Opus) goes up to 20 kHz, just like a real MP3 320. Saved as WAV or FLAC, it usually gets caught.
- **Edits and bootlegs** made from MP3 samples can be marked, even when no better version exists.
- **Some MP3s don't say how long they should be.** If one of those stops in the middle, DJ Helper can't tell.
- **Old or quiet recordings** with little treble are hard to judge, and can end up in **Not sure**.
