# animate_images.py

Turns pictures into an animated GIF or WebP. Needs Pillow: `sudo apt install python3-pil`.

```sh
python3 scripts/images/animate_images.py step1.png step2.png step3.png
python3 scripts/images/animate_images.py *.jpg --seconds 0.1 --bounce -o wave.webp
```

The result is `step1-animated.gif`. Use `-o` with a name that ends in `.webp` for a WebP, which is smaller and has more colors.

| Option | What it does | Default |
| --- | --- | --- |
| `picture` | Two or more pictures, in their order | |
| `--seconds` | How long each picture stays, 0.02 to 60 | 0.5 |
| `--width` | The most pixels wide | 600 |
| `--bounce` | Plays it forward and then backward | Off |
| `--loop` | `forever` or `once` | `forever` |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- All pictures get the size of the first one. Others are shown whole, on white.
- For a video with music, use [make_slideshow](../video/make_slideshow.md). For a GIF from a video, use [video_to_gif](../video/video_to_gif.md).
