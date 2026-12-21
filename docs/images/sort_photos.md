# sort_photos.py

Sorts photos into folders by the date they were taken. It shows a preview unless you add `--apply`.

```sh
python3 scripts/images/sort_photos.py ~/Unsorted ~/Pictures
python3 scripts/images/sort_photos.py ~/Unsorted ~/Pictures --apply
```

```
IMG_1234.HEIC -> 2021/2021-03/IMG_1234.HEIC
IMG_1234.MOV -> 2021/2021-03/IMG_1234.MOV
left alone, no date found: scan.jpg
Preview only: 2 file(s) would be moved. Add --apply to do it.
```

| Option | What it does | Default |
| --- | --- | --- |
| `source` | The folder with the photos. Its subfolders are included. | |
| `destination` | The folder to sort them into. It can be the same one. | |
| `--by` | `year` (`2021`), `month` (`2021/2021-03`) or `day` (`2021/2021-03-04`) | `month` |
| `--copy` | Copies the files instead of moving them, such as from a camera card | Off |
| `--apply` | Does it | Off |

## Where the date comes from

1. The date that the camera stored in the photo.
2. If there is none, a date in the file name, such as `IMG_20210304_120000.jpg` or `2021-03-04.png`.

A date in the future doesn't count. Without a usable date, the file stays where it is. The date of the file itself isn't used, because copying often changes it.

## Good to know

- It never replaces a file. If another photo has the same name, the new one becomes `IMG_1234 (1).jpg`.
- An exact copy of a photo that is already in its place stays where it is and is listed. So you can run it again with `--copy` to add only what is new.
- Files with the same name in the same folder stay together, such as an iPhone photo, its short video, and its editing file (`.aae` or `.xmp`). Other videos are sorted only if their name has a date.
- It reads the date in JPEG, PNG, WebP, HEIC and TIFF, and in raw photos such as DNG, CR2, NEF and ARW.
- Links, hidden files and other types stay where they are. Empty folders are not deleted.
- There is no undo. Use `--copy` if you want to be sure.
