# Helpful scripts

[![Tests](https://github.com/gedrocht/helpful-scripts/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/gedrocht/helpful-scripts/actions/workflows/test.yml)
[![Coverage](https://gedrocht.github.io/helpful-scripts/coverage/badge.svg)](https://gedrocht.github.io/helpful-scripts/coverage/)
[![Security scan](https://github.com/gedrocht/helpful-scripts/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/gedrocht/helpful-scripts/actions/workflows/codeql.yml)
[![Website](https://github.com/gedrocht/helpful-scripts/actions/workflows/website.yml/badge.svg?branch=main)](https://gedrocht.github.io/helpful-scripts/)

A toolkit for everyday chores with files, video, audio, images, tables and servers. It is made of small scripts that each do one job, and one command that finds them, runs them, and combines them into jobs. The scripts need Python 3.8 or newer, the version that comes with Ubuntu 20.04. The video and audio scripts also need ffmpeg.

**The documentation is easiest to read on [its website](https://gedrocht.github.io/helpful-scripts/).**

## Start here

```sh
python3 helpful.py                       # list every script
python3 helpful.py find photos date      # find one by what it does
python3 helpful.py sort_photos --help    # see its options
python3 helpful.py doctor                # check what this computer is missing
python3 helpful.py install               # from now on, "helpful" works from any folder
```

- [The helpful command](docs/command.md) explains the rest of what it can do.
- [Common tasks](docs/recipes.md) shows which scripts to use for what, and how to combine them.
- [Jobs](docs/jobs.md) run several scripts in order, by hand or every night: a backup, then deleting old backups, then checking the server.

To run the scripts from a web browser instead, also from other computers on your network, see [The web app](docs/web-app.md). Your own programs can use [its API](docs/api.md), which comes with a Swagger page and a Postman collection.

## The scripts

Each one also works by itself, without the `helpful` command.

### File scripts

These are in `scripts/files/`.

| Script | What it does | Changes your files? |
| --- | --- | --- |
| [`find_duplicates.py`](docs/files/find_duplicates.md) | Lists files with identical contents | No |
| [`bulk_rename.py`](docs/files/bulk_rename.md) | Finds and replaces text in file names | Only with `--apply` |
| [`tidy_folder.py`](docs/files/tidy_folder.md) | Sorts loose files into subfolders by type | Only with `--apply` |
| [`backup_folder.py`](docs/files/backup_folder.md) | Saves a folder as a dated zip file | Only adds the zip |
| [`prune_backups.py`](docs/files/prune_backups.md) | Deletes old backups, keeping some of each age | Only with `--apply` |
| [`compare_folders.py`](docs/files/compare_folders.md) | Lists what is missing or different between two folders | No |
| [`verify_files.py`](docs/files/verify_files.md) | Notices files that get damaged or disappear over the years | Only adds a hidden list |

`files_common.py` holds the code they share. Keep it in the same folder.

### Video scripts

These are in `scripts/video/`. They need ffmpeg and Python 3.8 or newer, so they run on Ubuntu 20.04 as it comes: `sudo apt install ffmpeg`. They never change the original. The result is saved beside it, or wherever `-o` says.

| Script | What it does |
| --- | --- |
| [`video_to_gif.py`](docs/video/video_to_gif.md) | Turns a video, or part of one, into a GIF |
| [`compress_video.py`](docs/video/compress_video.md) | Makes videos smaller, by quality or to fit a size in MB |
| [`level_audio.py`](docs/video/level_audio.md) | Evens out loud and quiet sound (dynamic range compression) |
| [`change_speed.py`](docs/video/change_speed.md) | Speeds up or slows down videos, keeping voices at normal pitch |
| [`trim_video.py`](docs/video/trim_video.md) | Keeps one part of a video, or removes parts from it |
| [`join_videos.py`](docs/video/join_videos.md) | Joins videos end to end, even with different sizes |
| [`extract_audio.py`](docs/video/extract_audio.md) | Saves the sound as MP3, M4A, Opus, FLAC or WAV |
| [`preview_sheet.py`](docs/video/preview_sheet.md) | Makes one picture with frames from across a video |
| [`check_videos.py`](docs/video/check_videos.md) | Finds damaged or cut-off videos |
| [`convert_video.py`](docs/video/convert_video.md) | Converts videos to another file type or codec, such as WebM, H.265 or ProRes |
| [`resize_video.py`](docs/video/resize_video.md) | Resizes videos to a standard resolution, or to a shape such as 9:16 |
| [`add_captions.py`](docs/video/add_captions.md) | Adds captions from a subtitle file or as a text |
| [`video_effects.py`](docs/video/video_effects.md) | Changes the look with 35 effects, such as posterize, dither, fisheye and VHS |
| [`change_sound.py`](docs/video/change_sound.md) | Removes or replaces the sound, or puts music under it |
| [`rotate_video.py`](docs/video/rotate_video.md) | Turns or mirrors videos |
| [`stabilize_video.py`](docs/video/stabilize_video.md) | Calms down shaky videos |
| [`add_watermark.py`](docs/video/add_watermark.md) | Puts a logo or a line of text on videos |
| [`remove_black_bars.py`](docs/video/remove_black_bars.md) | Cuts off the black bars around videos |
| [`make_slideshow.py`](docs/video/make_slideshow.md) | Makes a video from pictures, with music |

`video_common.py` holds the code they share, and `effects_common.py` the effects. Keep both in the same folder. `make_slideshow.py` also uses the image scripts' code.

### Audio scripts

These are in `scripts/audio/`. They need ffmpeg too, and never change the original.

| Script | What it does |
| --- | --- |
| [`clean_audio.py`](docs/audio/clean_audio.md) | Reduces background noise, rumble and hum, also in videos |
| [`trim_silence.py`](docs/audio/trim_silence.md) | Shortens long pauses in recordings |
| [`split_audio.py`](docs/audio/split_audio.md) | Splits long recordings by length or chapter, cutting in pauses |
| [`audio_effects.py`](docs/audio/audio_effects.md) | Changes the sound with 27 effects, such as echo, robot and nightcore |
| [`trim_audio.py`](docs/audio/trim_audio.md) | Keeps one part, and fades it in and out |
| [`join_audio.py`](docs/audio/join_audio.md) | Joins files one after the other, or mixes them |
| [`draw_audio.py`](docs/audio/draw_audio.md) | Draws sound as a waveform, or as a video that moves with it |

`audio_common.py` holds the code they share. They also use the video scripts' code, so keep the two folders together.

### Image scripts

These are in `scripts/images/`. Most need Pillow: `sudo apt install python3-pil`. `carve_images.py` also needs `python3-numpy`, and `image_effects.py` needs only ffmpeg.

| Script | What it does | Changes your files? |
| --- | --- | --- |
| [`shrink_images.py`](docs/images/shrink_images.md) | Makes pictures smaller, and converts JPEG, PNG and WebP | Only adds a copy |
| [`remove_photo_info.py`](docs/images/remove_photo_info.md) | Removes hidden details such as the location, without touching the picture | Only adds a copy |
| [`sort_photos.py`](docs/images/sort_photos.md) | Sorts photos into folders by the date they were taken | Only with `--apply` |
| [`image_effects.py`](docs/images/image_effects.md) | Changes the look with the same 35 effects as for videos | Only adds a copy |
| [`carve_images.py`](docs/images/carve_images.md) | Makes pictures narrower or wider without squeezing what is in them | Only adds a copy |
| [`adjust_images.py`](docs/images/adjust_images.md) | Turns, crops and mirrors, and changes brightness, contrast and color | Only adds a copy |
| [`make_collage.py`](docs/images/make_collage.md) | Puts several pictures into one | Only adds a new file |
| [`animate_images.py`](docs/images/animate_images.md) | Turns pictures into an animated GIF or WebP | Only adds a new file |

`image_common.py` and `pillow_common.py` hold the code they share. They also use `video_common.py`, so keep the two folders together.

### Data scripts

These are in `scripts/data/`, for tables in CSV, TSV and JSON files. They never change the original.

| Script | What it does |
| --- | --- |
| [`convert_table.py`](docs/data/convert_table.md) | Converts between CSV, TSV and JSON, or into a Markdown table |
| [`clean_table.py`](docs/data/clean_table.md) | Removes duplicate rows, empty rows and stray spaces, and sorts |
| [`summarize_table.py`](docs/data/summarize_table.md) | Shows the columns, with their lowest, highest and most common values |

`table_common.py` holds the code they share. They also use the code of the video and file scripts, so keep the three folders together. They don't need ffmpeg.

### System scripts

These are in `scripts/system/`, for Linux servers. They change nothing.

| Script | What it does |
| --- | --- |
| [`check_server.py`](docs/system/check_server.md) | Checks for full disks, low memory, high load, failed services and needed restarts |
| [`find_space.py`](docs/system/find_space.md) | Shows what fills a disk, including deleted files that still take up space |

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
python3 scripts/video/convert_video.py talk.mov --to mp4
python3 scripts/video/resize_video.py talk.mp4 --size 1080p --shape 9:16 --fit blur
python3 scripts/video/add_captions.py talk.mp4 --captions talk.srt
python3 scripts/video/video_effects.py cartoon talk.mp4 --try-at 0:10
```

Audio, image, data and system examples:

```sh
python3 scripts/audio/clean_audio.py interview.mp3 --strength strong
python3 scripts/audio/trim_silence.py lecture.mp3
python3 scripts/audio/split_audio.py book.m4b --chapters
python3 scripts/images/shrink_images.py *.jpg --max-size 1600
python3 scripts/images/remove_photo_info.py photo.jpg
python3 scripts/images/sort_photos.py ~/Unsorted ~/Pictures
python3 scripts/data/convert_table.py sales.csv --to json
python3 scripts/data/clean_table.py contacts.csv --unique email
python3 scripts/system/check_server.py --service nginx
sudo python3 scripts/system/find_space.py
```

Long jobs stop when an SSH session drops. Run them inside `tmux`, and put `nice` in front to leave the server responsive. `video_to_gif.py --lossy` also needs `sudo apt install gifsicle`.

## Adding a script

1. Put it in the folder in `scripts/` that fits, or add a folder for a new category. Start it with a one-line description, and give it a `--help` option. A script that changes or moves files should preview by default.
2. Put its tests in the folder with the same name in `tests/`. For `scripts/files/tidy_folder.py`, that is `tests/files/test_tidy_folder.py`.
3. Add a page for it in the folder with the same name in `docs/`, and a row in the table above. The tests fail if the page is missing or leaves out an option. See [Adding a script](docs/adding-a-script.md).
4. Run `python3 -m unittest discover`, then open a pull request. GitHub runs the tests on Ubuntu 20.04, current Ubuntu and Windows. See [Testing](docs/testing.md).
