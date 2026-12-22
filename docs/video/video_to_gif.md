# video_to_gif.py

Turns a video, or part of one, into a GIF. Needs ffmpeg.

```sh
python3 scripts/video/video_to_gif.py talk.mp4 --start 1:30 --end 1:35
python3 scripts/video/video_to_gif.py talk.mp4 --start 1:30 --end 1:35 --max-mb 8
```

The result is `talk.gif`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--start` | Where to begin, such as `1:30` | The beginning |
| `--end` | Where to stop | The end |
| `--width` | The most pixels wide, 16 to 4096. Smaller videos aren't enlarged. | 480 |
| `--fps` | Frames per second, 1 to 50 | 12 |
| `--max-mb` | Makes the picture smaller until the GIF is under this size | No limit |
| `--lossy N` | Squeezes harder with gifsicle, 1 to 200. 30 is mild and 100 is strong. | Off |
| `--colors` | How many colors it uses, 4 to 256. Fewer make a smaller GIF with a retro look. | 256 |
| `--dither` | How missing colors are imitated with dots: `pattern`, `smooth`, which looks better but makes bigger files, or `none` | `pattern` |
| `--speed` | 2 is twice as fast, 0.5 is half. From 0.1 to 20. | 1 |
| `--bounce` | Plays it forward and then backward, so that it repeats without a jump | Off |
| `--loop` | `forever` or `once` | `forever` |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- GIFs get big quickly. A few seconds is best, and it warns you above 30.
- To make one smaller, shorten it first, then lower `--width`, then `--fps`, then `--colors`.
- `--max-mb` makes the GIF again at each size it tries, so it takes longer. It stops at 80 pixels wide.
- `--bounce` needs a lot of memory, so it refuses long parts.
- `--lossy` needs `sudo apt install gifsicle`.
