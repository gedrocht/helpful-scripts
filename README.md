# Helpful scripts

Small command-line scripts for everyday file chores. They need Python 3.8 or newer (the version that comes with Ubuntu 20.04) and nothing else.

| Script | What it does | Changes your files? |
| --- | --- | --- |
| `find_duplicates.py` | Lists files with identical contents | No |
| `bulk_rename.py` | Finds and replaces text in file names | Only with `--apply` |
| `tidy_folder.py` | Sorts loose files into subfolders by type | Only with `--apply` |
| `backup_folder.py` | Saves a folder as a dated zip file | Only adds the zip |

## Examples

```sh
python3 scripts/find_duplicates.py ~/Pictures
python3 scripts/bulk_rename.py ~/Pictures/trip IMG_ rome-
python3 scripts/tidy_folder.py ~/Downloads
python3 scripts/backup_folder.py ~/Documents /path/to/backups
```

On Windows, use `python` instead of `python3`. Run any script with `--help` to see its options.

`bulk_rename.py` and `tidy_folder.py` show a preview first. Run the same command with `--apply` at the end to make the changes.

If the text to find starts with a dash, put `--` before the folder, and any options before that: `bulk_rename.py --apply -- ~/Pictures/trip -copy ""`.

`backup_folder.py` stops with an error if it can't read something. It doesn't follow links to other folders, and lists any that it leaves out.

## Adding a script

Put it in `scripts/`, start it with a one-line description, and give it a `--help` option. A script that changes or moves files should preview by default. Add a test in `tests/` and a row to the table above, then run:

```sh
python3 -m unittest discover -s tests
```
