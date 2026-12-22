# join_audio.py

Joins audio files, one after the other or all at the same time. Needs ffmpeg.

```sh
python3 scripts/audio/join_audio.py intro.mp3 talk.wav outro.mp3 -o episode.mp3
python3 scripts/audio/join_audio.py a.mp3 b.mp3 c.mp3 --crossfade 4 -o mix.mp3
python3 scripts/audio/join_audio.py voice.wav music.mp3 --together -o both.mp3
```

Without `-o`, the result is named after the first file, such as `intro-joined.mp3` or `voice-mixed.wav`.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | Two or more audio files, in their order | |
| `--crossfade` | Seconds in which each file blends into the next one, up to 60 | 0 |
| `--together` | Plays them all at the same time | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- The files can have different types, speeds and numbers of channels. The result is mono only if all of them are.
- With `--together`, each file is as loud as before, and the result as long as the longest one. To make music softer first, use [level_audio](../video/level_audio.md) with a lower `--loudness`.
- Titles, covers and chapters are not kept.
- For videos, use [join_videos](../video/join_videos.md), or [change_sound](../video/change_sound.md) to put music under one.
