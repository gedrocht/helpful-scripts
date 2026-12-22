# rotate_video.py

Turns or mirrors videos, such as one that was filmed sideways. Needs ffmpeg.

```sh
python3 scripts/video/rotate_video.py right clip.mp4
```

The result is `clip-right.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `turn` | `right` or `left` for a quarter turn, `around` for a half turn, `mirror` to swap left and right, or `flip` to swap top and bottom | |
| `file` | One or more videos | |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- It starts from what a player shows you.
- The picture is really turned, and not only marked as turned, so it is right in every player and website.
- All audio tracks are kept. Subtitles are not. Name the output `.mkv` or `.mov` for another file type.
