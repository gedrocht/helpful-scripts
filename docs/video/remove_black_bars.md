# remove_black_bars.py

Cuts off the black bars around videos. Needs ffmpeg.

```sh
python3 scripts/video/remove_black_bars.py film.mp4
```

The result is `film-cropped.mp4`, and it says how big the picture inside the bars is.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--darkness` | How bright the bars may be, 1 to 100 of 255. Raise it if bars that aren't quite black stay. | 24 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- It looks at 12 places in the video and keeps everything that isn't black in any of them, so a dark scene doesn't cut off too much.
- If there are no bars, it says so and saves nothing. Up to 7 dark lines at the edges don't count.
- A logo or subtitles inside the bars count as picture, so those bars stay.
- All audio tracks are kept. Subtitles are not.
