# trim_video.py

Keeps one part of a video, or removes parts from it, and saves the result as a new file. Needs ffmpeg.

```sh
python3 scripts/video/trim_video.py talk.mp4 --start 2:00 --end 10:00
python3 scripts/video/trim_video.py talk.mp4 --start 2:00 --end 10:00 --exact
python3 scripts/video/trim_video.py talk.mp4 --remove 5:00-5:40 --remove 12:10-12:30
```

The result is `talk-trimmed.mp4`. With `--start` and `--end`, it holds the part between the two times. With `--remove`, it holds everything else.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One video | |
| `--start` | Where to begin, such as `1:30` | The beginning |
| `--end` | Where to stop | The end |
| `--remove` | Leaves this part out, such as `1:00-1:30`. Can be repeated, and combined with `--start` and `--end`. | |
| `--exact` | Cuts at the exact frame | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give `--start`, `--end`, `--remove`, or several of them. `--remove` always works as if `--exact` was given.

## With or without `--exact`

| | Without | With `--exact` |
| --- | --- | --- |
| Speed | Almost instant | Slower, because the video is encoded again |
| Quality | Identical to the original | Very slightly lower |
| Start | Can be a few seconds early, because a copy can only begin at certain frames. It tells you how much. | The exact frame |
| Subtitles | Kept if the output type allows them | Not kept |
| File type | Same as the original | MP4, or `.mkv` or `.mov` with `-o` |

## Good to know

- [preview_sheet.py](preview_sheet.md) prints times that help you find the right part.
- All times are those of the original, also for a second `--remove`.
- Chapters are not kept.
