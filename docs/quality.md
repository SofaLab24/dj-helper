# Fakes and quality

[Back to the guide](README.md)

A track is fake when the file claims more than it has. The usual case is a low quality MP3 or a YouTube rip that somebody saved again as MP3 320 or WAV. The file gets bigger, but the lost sound doesn't come back.

A file that stops in the middle is a fake too. It says how long the track is, but the end is missing because a download or a copy broke off.

## The marks

| Mark | What it means | What to do |
|---|---|---|
| Green check | Good. It's what it says, and 320 or better | Play it |
| Grey check | It's honest, but below 320 | [Upgrade it](replacing-tracks.md) if you want more |
| Orange **?** | Not sure. It may be a fake, or it's too short, too quiet or too unusual to judge | Listen, and [say what it is](#when-you-know-better) |
| Red **x** | Fake. It isn't what it says, or it stops in the middle | [Upgrade it](replacing-tracks.md) |
| Red **!** | Broken. The file is [gone](problems.md#missing-tracks) or [can't be read](problems.md#a-track-cant-be-read) | Find the file, or upgrade it |

Above the list are **All**, **Fake**, **Not sure**, **Below 320**, **Broken**, **320** and **Lossless**, each with its number. Click one to see only those tracks. Each track is in exactly one of them, apart from **All**. When a better version of a track [needs your answer](replacing-tracks.md#when-it-asks-you), the track is under **Not sure** until you decide.

On the left, the red number next to a playlist counts its fakes, and the orange one the tracks under **Not sure**.

## When you know better

Click **Not sure** above the list, play a track and press **Good** or **Fake** next to it. The same buttons are on the right side. A good one goes into a gig as it is, and a fake can be upgraded. An MP3 below 320 that you call good gets the grey check.

If the app calls a track fake and you know it's fine, click it and press **No, it's good** on the right. A track that stops in the middle or can't be read can't be marked.

DJ Helper remembers your answer until the file changes. Another program that edits the tags changes the file too, so it asks again after that. To take an answer back, click the track and press **Undo**.

## Quality, format and bit rate

The bars under **Quality** are what a track is really worth:

- three green bars: lossless
- two white or black bars: 320
- one red bar: below 320
- hollow orange bars: not sure

**Format** and **Bit rate** are what the file says. The bit rate of a fake is red. A WAV that only sounds like a 320 has a red x and two bars. The right side says "Says lossless, sounds like 320". It still sounds good, so [Get gig-ready](copies.md) only looks for a better one if you choose **Lossless**.

## When lossless is worth it

A good MP3 320 is fine for most gigs. Lossless can make a difference on a big system, or when you slow a track down a lot. For that, [press **Upgrade** under **320**](replacing-tracks.md#get-a-lossless-version-of-an-mp3-320), or choose **Lossless** in [Get gig-ready](copies.md). Do it for one playlist at a time:

- A lossless track is about four times as large as an MP3 320.
- Searching for 100 MP3s takes about 35 minutes, and longer if many of them are by several artists. The downloads come on top of that, with 40 to 80 MB for each track.
- Many tracks were only ever sold as MP3, so nobody has them lossless.
- Your cues don't come along, because every better version is new for rekordbox. In a new copy you set them again. In your own playlists, the app asks you about each track that has cues.

The FLACs and WAVs it downloads become AIFFs, whatever player you have. The app doesn't keep the FLAC or WAV. If you already have good WAVs or FLACs in your playlists and want them as AIFFs, you can [convert them with one press](replacing-tracks.md#turn-your-wavs-and-flacs-into-aiff).

Saving an MP3 as WAV or AIFF doesn't make it better. The file gets larger, sounds the same and looks like a fake, so DJ Helper never does that.

## Reading the picture

Click a track to see its picture on the right. Time goes from left to right, and high sounds are at the top. The louder the sound, the darker it is. With Windows set to dark it's the other way around.

![The right side with a fake MP3 320, and dots in its picture where the sound is missing](pictures/track.png)

When the quality is fake, everything above one height is missing, as if cut with a ruler. The dots show that part. Hold the mouse over the picture to see at how many kHz the sound stops. It's missing for the whole track, also in the loudest parts. A real MP3 320 reaches about 20 kHz, and a real WAV goes to the top.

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
- **Old or quiet recordings** with little treble are hard to judge, and can end up under **Not sure**.
