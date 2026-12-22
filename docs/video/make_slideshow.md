# make_slideshow.py

Makes a video from pictures, with music if you like. Needs ffmpeg.

```sh
python3 scripts/video/make_slideshow.py ~/Pictures/trip/*.jpg -o trip.mp4
python3 scripts/video/make_slideshow.py *.jpg --seconds 6 --zoom --music song.mp3 -o trip.mp4
```

The pictures are shown in the order in which you give them. `*.jpg` sorts them by name.

| Option | What it does | Default |
| --- | --- | --- |
| `picture` | One or more pictures | |
| `--seconds` | How long each picture stays, 0.5 to 600 | 4 |
| `--fade` | How many seconds a picture takes to appear and to go. `0` turns it off. | 0.5 |
| `--zoom` | Moves slowly into each picture | Off |
| `--music` | An audio file. It is repeated until the end, where it fades out. | |
| `--size` | `720p`, `1080p` or `4k` | `1080p` |
| `--tall` | Makes the video taller than wide, for phones | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Without `-o`, the result is named after the first picture, such as `IMG_1-slideshow.mp4`.

## Good to know

- Pictures with another shape than the video get a blurred background instead of black bars.
- Phone photos are shown the right way up.
- iPhone photos in HEIC may not work. Save them as JPEG first.
- `--zoom` and `4k` take much longer.
