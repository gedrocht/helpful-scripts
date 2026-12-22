# add_watermark.py

Puts a logo or a line of text on videos. Needs ffmpeg.

```sh
python3 scripts/video/add_watermark.py clip.mp4 --image logo.png
python3 scripts/video/add_watermark.py *.mp4 --text "© Jane Doe" --position bottom-left --opacity 50
```

The result is `clip-marked.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--image` | A picture, such as a PNG that is see-through | |
| `--text` | A line of text instead | |
| `--position` | `top-left`, `top-right`, `bottom-left`, `bottom-right` or `center` | `bottom-right` |
| `--size` | How much of the video's width it takes, in percent. For text this is a rough guess. | 20 |
| `--opacity` | How solid it is in percent. 100 hides what is behind it. | 70 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give either `--image` or `--text`.

## Good to know

- For text that appears only for a while, use [add_captions](add_captions.md) with `--text`.
- Someone can still crop or paint over a watermark. One in the center is the hardest to remove.
- All audio tracks are kept. Subtitles are not.
