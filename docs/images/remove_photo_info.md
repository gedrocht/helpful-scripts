# remove_photo_info.py

Removes hidden details from photos, such as where they were taken. Use it before you post or send photos. The picture itself stays exactly the same, without any loss of quality.

```sh
python3 scripts/images/remove_photo_info.py photo.jpg --check
python3 scripts/images/remove_photo_info.py ~/Pictures/for-sale/*.jpg
```

```
photo.jpg: location, camera, date taken
```

The result is `photo-clean.jpg`, beside the original. Share that one.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more JPEG, PNG or WebP pictures | |
| `--check` | Only lists what is hidden in each photo, and saves nothing | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## What goes and what stays

- **Removed:** location, date, camera and serial number, author, captions, comments, editing details, small previews, and anything after the end of the picture, such as the video in a motion photo.
- **Kept:** the picture, its color profile, and which way up it goes.

## Good to know

- It can't convert, so with `-o` the name has to end like the original's type.
- It can't hide what is in the picture, such as a street sign, or in the file name.
- Some phones store extra brightness for HDR screens behind the picture. That goes too, so the photo looks like it does on a normal screen.
- It can't do iPhone photos in HEIC. Save them as JPEG first.
