# Helpful scripts

Small command-line scripts for everyday file and video chores. They need Python 3.8 or newer, the version that comes with Ubuntu 20.04. The video scripts also need ffmpeg.

### File scripts

These are in `scripts/files/`.

| Script | What it does | Changes your files? |
| --- | --- | --- |
| [`find_duplicates.py`](docs/files/find_duplicates.md) | Lists files with identical contents | No |
| [`bulk_rename.py`](docs/files/bulk_rename.md) | Finds and replaces text in file names | Only with `--apply` |
| [`tidy_folder.py`](docs/files/tidy_folder.md) | Sorts loose files into subfolders by type | Only with `--apply` |
| [`backup_folder.py`](docs/files/backup_folder.md) | Saves a folder as a dated zip file | Only adds the zip |

`files_common.py` holds the code they share. Keep it in the same folder.

### Video scripts

These are in `scripts/video/`. They need ffmpeg and Python 3.8 or newer, so they run on Ubuntu 20.04 as it comes: `sudo apt install ffmpeg`. They never change the original. The result is saved beside it, or wherever `-o` says.

| Script | What it does |
| --- | --- |
| [`video_to_gif.py`](docs/video/video_to_gif.md) | Turns a video, or part of one, into a GIF |
| [`compress_video.py`](docs/video/compress_video.md) | Makes videos smaller, by quality or to fit a size in MB |
| [`level_audio.py`](docs/video/level_audio.md) | Evens out loud and quiet sound (dynamic range compression) |
| [`change_speed.py`](docs/video/change_speed.md) | Speeds up or slows down videos, keeping voices at normal pitch |
| [`trim_video.py`](docs/video/trim_video.md) | Cuts a part out of a video |
| [`join_videos.py`](docs/video/join_videos.md) | Joins videos end to end, even with different sizes |
| [`extract_audio.py`](docs/video/extract_audio.md) | Saves the sound as MP3, M4A, Opus, FLAC or WAV |
| [`preview_sheet.py`](docs/video/preview_sheet.md) | Makes one picture with frames from across a video |

`video_common.py` holds the code they share. Keep it in the same folder.

Each name links to a page with all its options and examples. See also [Getting started](docs/getting-started.md), [Problems and fixes](docs/troubleshooting.md), and the [full list of pages](docs/README.md).

## Examples

```sh
python3 scripts/files/find_duplicates.py ~/Pictures
python3 scripts/files/bulk_rename.py ~/Pictures/trip IMG_ rome-
python3 scripts/files/tidy_folder.py ~/Downloads
python3 scripts/files/backup_folder.py ~/Documents /path/to/backups
```

On Windows, use `python` instead of `python3`. Run any script with `--help` to see its options.

`bulk_rename.py` and `tidy_folder.py` show a preview first. Run the same command with `--apply` at the end to make the changes.

If the text to find starts with a dash, put `--` before the folder, and any options before that: `bulk_rename.py --apply -- ~/Pictures/trip -copy ""`.

`backup_folder.py` stops with an error if it can't read something. It doesn't follow links to other folders, and lists any that it leaves out. Only you can read the zip file it makes.

Video examples:

```sh
python3 scripts/video/video_to_gif.py talk.mp4 --start 1:30 --end 1:35 --max-mb 8
python3 scripts/video/compress_video.py *.mov --size 720
python3 scripts/video/compress_video.py talk.mp4 --target-mb 25
python3 scripts/video/level_audio.py movie.mkv --strength strong
python3 scripts/video/change_speed.py 1.5 talk.mp4
python3 scripts/video/trim_video.py talk.mp4 --start 2:00 --end 10:00
python3 scripts/video/join_videos.py intro.mp4 talk.mp4 -o full.mp4
python3 scripts/video/extract_audio.py talk.mp4 --format mp3
python3 scripts/video/preview_sheet.py talk.mp4
```

Long jobs stop when an SSH session drops. Run them inside `tmux`, and put `nice` in front to leave the server responsive. `video_to_gif.py --lossy` also needs `sudo apt install gifsicle`.

## Adding a script

1. Put it in the folder in `scripts/` that fits, or add a folder for a new category. Start it with a one-line description, and give it a `--help` option. A script that changes or moves files should preview by default.
2. Put its tests in the folder with the same name in `tests/`. For `scripts/files/tidy_folder.py`, that is `tests/files/test_tidy_folder.py`.
3. Add a page for it in the folder with the same name in `docs/`, and a row in the table above. The tests fail if the page is missing or leaves out an option. See [Adding a script](docs/adding-a-script.md).
4. Run `python3 -m unittest discover`, then open a pull request. GitHub runs the tests on Ubuntu 20.04, current Ubuntu and Windows. See [Testing](docs/testing.md).
