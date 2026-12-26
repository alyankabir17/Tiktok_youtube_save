# VideoSave: Remix studio

Covers the Remix studio only. The rest of VideoSave is a public video downloader.

## Who it is for
One person: the owner, who publishes their own songs on YouTube and wants to join two or three of
them into remixes without paying for a service. It runs on their laptop.

## Main tasks
1. Bring songs in from their own YouTube channel, or from files on the laptop when YouTube blocks downloads.
2. Pick 2–3 songs, choose the part of each to use, and set how they blend.
3. Make the remix as a video or MP3, listen to it, and download it.

## What it does
- Reads a channel, playlist, video link or @handle and lists the songs found.
- Adds songs from files on the laptop: MP3, M4A, WAV, FLAC, OGG, MP4, MOV, MKV or WEBM, up to 500 MB each. It works
  on a copy; the original file is never changed or deleted.
- Imports chosen songs in the background and measures length, tempo, loudness and waveform.
- Joins up to 10 sections with crossfades. Songs are levelled to the same loudness.
- Optionally matches tempo, when songs are within 12% of each other.
- Exports a 1080p MP4 or a 320 kbps MP3.

## Limits
- It does not separate vocals from music, line up individual beats, or upload to YouTube.
- Songs over 30 minutes and live streams are not imported.
- Audio and video files are never uploaded. They stay on the laptop and are deleted automatically after
  24 hours (`MEDIA_KEEP_HOURS`), so the owner downloads the ones to keep. Supabase holds only text
  details such as title, length, tempo and the remix settings.
- A laptop song whose copy was deleted needs the same file again. A file of a different length is refused, because
  the chosen parts would no longer fit.
- Only accounts in `REMIX_OWNER_EMAILS` can open it. Visitors who aren't signed in see what it does and a sign-in button.

## Principles
- Never lose work by surprise: edits keep the last finished remix until a new one replaces it, and every
  file shows when it will be deleted. Remix settings are kept, so it can be made again.
- Say what went wrong and what to do next, in plain words.
- Anything that can be dragged can also be done with buttons, number fields or keys.
