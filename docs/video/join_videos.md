# join_videos.py

Joins videos end to end, even if their sizes and formats differ. Needs ffmpeg.

```sh
python3 scripts/video/join_videos.py intro.mp4 talk.mp4 -o full.mp4
```

```
full.mp4 (1.9 MB, 2 videos, 640x360)
```

| Option | What it does | Default |
| --- | --- | --- |
| `file` | Two or more videos, in order | |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share). The name can end in `.mp4`, `.mkv` or `.mov`. | An MP4 beside the first video, such as `intro-joined.mp4` |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- The first video sets the size and frame rate. Others are fitted inside that size, with black bars if their shape differs. Put the video with the size you want first.
- With `*.mp4`, the order is alphabetical, so `10.mp4` comes before `2.mp4`.
- A video without sound gets silence, so the rest stays in step.
- Only the first audio track of each video is used, in stereo. Subtitles and chapters are not kept.
- Everything is encoded again, so long videos take a while.
