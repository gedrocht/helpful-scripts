# adjust_images.py

Turns, crops and mirrors pictures, and changes their brightness, contrast, color and sharpness. Needs Pillow: `sudo apt install python3-pil`.

```sh
python3 scripts/images/adjust_images.py scan.jpg --turn right --auto
python3 scripts/images/adjust_images.py *.jpg --crop 1:1 --brightness 15 --color 20
```

The result is `scan-adjusted.jpg`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more pictures | |
| `--turn` | `left`, `right` or `around` | |
| `--mirror` | Swaps left and right | Off |
| `--flip` | Swaps top and bottom | Off |
| `--crop` | Cuts to this shape, width to height, from the middle: `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `4:5`, `16:9` or `9:16` | |
| `--auto` | Uses the full range from dark to bright, for dull pictures | Off |
| `--brightness`, `--contrast`, `--color`, `--sharpness` | From -100 to 100. Above 0 is more, below 0 is less. | 0 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give at least one of them. They happen in the order of the table, so `--crop` counts after turning.

## Good to know

- `--color -100` makes black and white, and `--sharpness -100` blurs a little.
- Hidden details, such as the date and place, are not kept.
- See-through parts stay see-through, except in JPEG.
