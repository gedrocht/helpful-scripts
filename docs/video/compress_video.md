# compress_video.py

Makes videos smaller, by quality or to fit a size in MB. Needs ffmpeg.

```sh
python3 scripts/video/compress_video.py talk.mov
python3 scripts/video/compress_video.py *.mov --size 720
python3 scripts/video/compress_video.py talk.mp4 --target-mb 25
```

```
talk-compressed.mp4 (1.9 MB, was 17.0 MB, 89% smaller)
```

The result is always an MP4.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--quality` | `high`, `medium` or `low`. Lower is smaller. | `medium` |
| `--target-mb` | Makes the file fit under this size. Can't be combined with `--quality`. | Off |
| `--size PIXELS` | Shrinks the picture so its shorter side is at most this. 720 means 720p, also for portrait video. | Original size |
| `--codec` | `h264` plays nearly everywhere. `h265` is smaller, but slower, and old devices can't play it. | `h264` |
| `--preset` | `veryfast`, `fast`, `medium`, `slow` or `veryslow`. Slower makes smaller files. | `medium` |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Which to use

- To save space, start with the default. If it's still too big, add `--size 720`.
- For an upload or email limit, use `--target-mb`. It encodes the video twice, so it takes longer. If the video is long, add `--size 720` or `--size 480`, because a small picture looks better at a low bitrate.

## Good to know

- One MB is 1,000,000 bytes.
- If the result isn't smaller than the original, nothing is saved.
- All audio tracks are kept. Subtitles are not.
- HDR videos lose their HDR colors and can look washed out.
