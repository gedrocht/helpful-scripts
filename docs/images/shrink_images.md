# shrink_images.py

Makes pictures smaller for the web or email, and converts between JPEG, PNG and WebP. Needs Pillow: `sudo apt install python3-pil`.

```sh
python3 scripts/images/shrink_images.py ~/Pictures/trip/*.jpg
python3 scripts/images/shrink_images.py logo.png --max-size 400 --format webp
```

```
photo-small.jpg (2000x1500, 412 KB, was 4.8 MB)
```

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more pictures | |
| `--max-size PIXELS` | The longest side. Smaller pictures aren't enlarged. `0` keeps every picture's size. | 2000 |
| `--quality` | From 1 to 95, for JPEG and WebP. Lower is smaller. | 82 |
| `--format` | Converts to `jpg`, `png` or `webp` | The same type |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- Phone photos are saved the right way up.
- The result has no hidden details, such as the date and place. To remove only those, use [remove_photo_info](remove_photo_info.md).
- WebP is usually the smallest, and all current browsers show it. JPEG works everywhere.
- JPEG can't be see-through, so transparent parts become white.
- Other types that Pillow can read, such as BMP and TIFF, become JPEG unless you choose a format.
- It can't handle animated pictures. On Ubuntu 20.04 it can't read iPhone photos (HEIC) either.
