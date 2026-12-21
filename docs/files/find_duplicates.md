# find_duplicates.py

Lists files with identical contents in a folder and its subfolders. It never deletes anything.

```sh
python3 scripts/files/find_duplicates.py ~/Pictures
python3 scripts/files/find_duplicates.py ~/Videos --min-size 1000000
```

```
2 copies, 22,764 bytes each:
  /home/you/Pictures/IMG_1.jpg
  /home/you/Pictures/old/IMG_1 (1).jpg
1 set(s) of duplicates found.
```

The sets that waste the most space come first.

| Option | What it does |
| --- | --- |
| `folder` | The folder to search |
| `--min-size BYTES` | Ignores files smaller than this. The default is 1, which leaves out empty files. |

## Good to know

- It compares contents, so names and dates don't matter. Two versions of a photo at different sizes are not duplicates.
- It reads in full only the files that have the same size as another file.
- Links are left out. Hard links are one file under several names, so they count once.
- Files and folders that can't be read are listed as `skipped`.
