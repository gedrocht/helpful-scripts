# change_speed.py

Speeds up or slows down videos. Voices keep their normal pitch. Needs ffmpeg.

```sh
python3 scripts/video/change_speed.py 1.5 talk.mp4
python3 scripts/video/change_speed.py 20 clouds.mp4 --mute
```

The speed comes before the files. The result is named after it, such as `talk-1.5x.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `speed` | 2 is twice as fast and 0.5 is half speed. From 0.1 to 100. | |
| `file` | One or more videos | |
| `--mute` | Drops the sound, such as for a time-lapse | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share). The name can end in `.mp4`, `.mkv` or `.mov`. | An MP4 beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- The frame rate stays the same. Speeding up leaves frames out, and slowing down repeats them, so very slow video looks choppy.
- All audio tracks are kept. Subtitles and chapters are not, because their times would be wrong.
- Speech is usually easy to follow up to about 2.
