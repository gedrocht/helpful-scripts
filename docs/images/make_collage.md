# make_collage.py

Puts several pictures into one, as a grid or in rows. Needs Pillow: `sudo apt install python3-pil`.

```sh
python3 scripts/images/make_collage.py ~/Pictures/trip/*.jpg -o trip.jpg
python3 scripts/images/make_collage.py a.jpg b.jpg c.jpg --layout rows --gap 0 -o row.jpg
```

The pictures are placed in the order in which you give them.

| Option | What it does | Default |
| --- | --- | --- |
| `picture` | One or more pictures | |
| `--layout` | `grid` crops every picture to a square. `rows` shows them whole, and gives each row the height that fills the width. | `grid` |
| `--columns` | Pictures in each row | About as many as rows |
| `--width` | Width of the result in pixels, 100 to 20000 | 2000 |
| `--gap` | Space between and around the pictures, in pixels | 10 |
| `--background` | `white`, `black` or `gray` | `white` |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Without `-o`, the result is named after the first picture, such as `a-collage.jpg`.

## Good to know

- In `rows`, pictures are spread evenly, so rows can hold one picture fewer than `--columns`.
- To see many frames of a video in one picture, use [preview_sheet](../video/preview_sheet.md).
