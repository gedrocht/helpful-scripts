# stabilize_video.py

Calms down shaky videos. Needs ffmpeg.

```sh
python3 scripts/video/stabilize_video.py walk.mp4
python3 scripts/video/stabilize_video.py walk.mp4 --strength strong
```

The result is `walk-steady.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--strength` | `light`, `medium` or `strong`. Strong makes even walking look like floating, but follows quick turns late. | `medium` |
| `--keep-edges` | Doesn't zoom in, so the moving edges of the picture show in black | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- It reads the video twice: first to measure the movement, and then to undo it.
- The picture is moved against the shaking, so its edges move. It zooms in just enough to hide them. The more a video shakes, the more is lost at the sides.
- It can't remove the blur of a fast movement.
- "built without vid.stab" means that this ffmpeg lacks a part. The one from Ubuntu has it.
- All audio tracks are kept. Subtitles are not.
