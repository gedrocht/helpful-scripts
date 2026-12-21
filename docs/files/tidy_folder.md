# tidy_folder.py

Sorts the loose files in a folder into subfolders by type. It shows a preview unless you add `--apply`.

```sh
python3 scripts/files/tidy_folder.py ~/Downloads
python3 scripts/files/tidy_folder.py ~/Downloads --apply
```

```
invoice.pdf -> Documents/invoice.pdf
photo.jpg -> Images/photo.jpg
Preview only: 2 file(s) would be moved. Add --apply to do it.
```

| Option | What it does |
| --- | --- |
| `folder` | The folder to tidy |
| `--apply` | Moves the files |

## Where files go

| Subfolder | Extensions |
| --- | --- |
| Images | jpg, jpeg, png, gif, webp, heic, svg, bmp, tif, tiff |
| Documents | pdf, doc, docx, odt, rtf, txt, md, epub |
| Spreadsheets | xls, xlsx, csv, tsv, ods |
| Presentations | ppt, pptx, odp |
| Audio | mp3, wav, flac, m4a, ogg, opus, aac, wma |
| Video | mp4, m4v, mov, mkv, avi, webm, wmv, mpg, mpeg |
| Archives | zip, tar, gz, bz2, xz, 7z, rar |
| Installers | exe, msi, dmg, pkg, deb, rpm, appimage |
| Other | Everything else |

Apple Keynote files end in `.key`, but so do the private keys of servers, so they go to Other.

To change this, edit `CATEGORIES` at the top of the script.

## Good to know

- It never replaces a file. If `Images/photo.jpg` exists, the new one becomes `photo (1).jpg`.
- It leaves these where they are: folders and what is in them, links, hidden files, unfinished downloads, and Windows' own `desktop.ini` and `thumbs.db`.
- It refuses to tidy the top folder of a disk, such as `/`.
- If you stop it with Ctrl+C, it says how many files are done.
- There is no undo.
