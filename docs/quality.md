# Fakes and quality

[Back to the guide](README.md)

A track is fake when the file claims more than it has. The usual case is a low quality MP3 or a YouTube rip that somebody saved again as MP3 320 or WAV. The file gets bigger, but the lost sound doesn't come back.

| Tab | What it means | What to do |
|---|---|---|
| **Fake** | The sound stops where a much smaller file would stop | Replace it |
| **Not sure** | Suspicious, but it could be real | Look at the picture and listen |
| **Fine** | Nothing suspicious found | Play it |
| **Won't play** | A CDJ or XDJ can refuse it. This has nothing to do with quality | See [Won't play](wont-play.md) |
| **Missing** | rekordbox knows the track, but the file is gone | See [Missing tracks](problems.md#missing-tracks) |
| **Couldn't read** | The file is damaged, or it isn't really audio | Try to play it, or download it again |

The last two only show up when there are such tracks.

## Reading a row

Under **Really** you see what the track sounds like, and below it what the file claims. The bar shows how high the sound goes. The striped part is what's missing compared to a real file.

These are the usual heights:

| Sound stops at about | Typical for |
|---|---|
| 16 kHz | MP3 128 |
| 17 kHz | MP3 160 |
| 19 kHz | MP3 192 |
| 20 kHz | MP3 320, or Opus from YouTube |
| 22 kHz | WAV, FLAC, AIFF: the whole range |

Hardly anyone hears 20 kHz. It matters because it shows that the track was squeezed before, and that also hurts the parts you do hear, like cymbals and claps on a big system.

## Reading the picture

Click a track to open the picture. Time goes from left to right, and high sounds are at the top. Bright means loud.

![A fake MP3 320, black above a dashed line at 16.8 kHz](pictures/track.png)

In a fake, everything above one height is black, as if cut with a ruler. That holds for the whole track, also in the loudest parts. A real MP3 320 reaches about 20 kHz, and a real WAV goes to the top.

## Showing only what's worth replacing

The list next to the search box goes by what a track is really worth. Choose **Below 320k**, for example:

- a WAV that is only as good as MP3 320 isn't shown, because it still sounds good
- an honest MP3 128 is shown, although it isn't fake
- missing tracks, and ones that can't be judged, always stay

The app remembers your choice. Set it to **Any quality** to see everything again.

## When not to trust it

- **YouTube to MP3 320 can look fine.** YouTube's own sound (Opus) goes up to 20 kHz, just like a real MP3 320. Saved as WAV or FLAC, it usually gets caught.
- **Edits and bootlegs** made from MP3 samples can be marked, even when no better version exists.
- **Old or quiet recordings** with little treble are hard to judge, and can end up in **Not sure**.
