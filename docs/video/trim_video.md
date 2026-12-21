# trim_video.py

Cuts a part out of a video and saves it as a new file. Needs ffmpeg.

```sh
python3 scripts/video/trim_video.py talk.mp4 --start 2:00 --end 10:00
python3 scripts/video/trim_video.py talk.mp4 --start 2:00 --end 10:00 --exact
```

The result is `talk-trimmed.mp4`. It holds the part between the two times.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One video | |
| `--start` | Where to begin, such as `1:30` | The beginning |
| `--end` | Where to stop | The end |
| `--exact` | Cuts at the exact frame | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give `--start`, `--end` or both.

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
- To remove a part from the middle, trim the two parts you want to keep and join them with [join_videos.py](join_videos.md).
- Chapters are not kept.
