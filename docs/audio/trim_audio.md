# trim_audio.py

Keeps one part of an audio file, and fades it in and out. Needs ffmpeg.

```sh
python3 scripts/audio/trim_audio.py song.mp3 --start 1:02 --end 1:32 --fade-in 1 --fade-out 3
```

The result is `song-trimmed.mp3`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One audio file | |
| `--start` | Where to begin, such as `1:30` | The beginning |
| `--end` | Where to stop | The end |
| `--fade-in` | Seconds in which it gets louder at the start, up to 60 | 0 |
| `--fade-out` | Seconds in which it gets softer at the end, up to 60 | 0 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give at least one of them.

## Good to know

- It cuts exactly, and encodes the sound again. With FLAC and WAV nothing is lost.
- The cover, the title and the artist are kept. Chapters are not.
- For videos, use [trim_video](../video/trim_video.md). To cut a long recording into parts, use [split_audio](split_audio.md).
