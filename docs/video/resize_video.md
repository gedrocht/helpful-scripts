# resize_video.py

Resizes videos to a standard resolution, or to another shape, such as upright for phones. Needs ffmpeg.

```sh
python3 scripts/video/resize_video.py clip.mp4 --size 720p
python3 scripts/video/resize_video.py clip.mp4 --size 1080p --shape 9:16 --fit blur
python3 scripts/video/resize_video.py clip.mp4 --width 800
```

The result is named after its size, such as `clip-1280x720.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--size` | `240p`, `360p`, `480p`, `720p`, `1080p`, `1440p`, `4k` or `8k`. It counts the shorter side, so it also works for upright videos. | As it is |
| `--shape` | Width to height: `16:9`, `9:16`, `1:1`, `4:5`, `4:3`, `3:4` or `21:9` | As it is |
| `--width`, `--height` | An exact number of pixels instead of `--size`, 16 to 8192. With one of them, the other follows. | |
| `--fit` | What happens when the shape changes, see below | `bars` |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## When the shape changes

| `--fit` | What it does |
| --- | --- |
| `bars` | Shows the whole picture, with black bars beside it |
| `blur` | Shows the whole picture, in front of a blurred and bigger copy of itself |
| `crop` | Fills everything, and cuts off what sticks out |
| `stretch` | Fills everything, and distorts the picture |

![A wide picture made upright in the four ways: with black bars, with a blurred copy behind it, cropped, and stretched.](../pictures/shapes.jpg)

## Good to know

- With only `--shape`, the result is as big as fits into the original, so nothing is enlarged.
- Enlarging adds no detail. It tells you when it does that.
- Sizes are rounded to even numbers, because video needs them.
- If you only want a smaller file, [compress_video](compress_video.md) with `--size` does both in one step.
- All audio tracks are kept. Subtitles are not. Name the output `.mkv` or `.mov` for another file type.
