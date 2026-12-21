# Getting started

## What you need

- Python 3.8 or newer. Ubuntu 20.04 comes with 3.8. Only `shrink_images.py` needs a Python package: `sudo apt install python3-pil`.
- For the video and audio scripts, ffmpeg: `sudo apt install ffmpeg`. They work with version 4.2, the one in Ubuntu 20.04, and with newer ones.
- Only for `video_to_gif.py --lossy`, gifsicle: `sudo apt install gifsicle`.

## Get the scripts

```sh
git clone https://github.com/gedrocht/helpful-scripts.git
cd helpful-scripts
```

The repository is private, so git asks for your GitHub user name and password. GitHub doesn't accept your normal password there: paste a [personal access token](https://github.com/settings/tokens) that can read this repository instead. To get later changes, run `git pull` in the folder.

To copy a script somewhere else, take the shared code in its folder along: `files_common.py` for the file scripts and `video_common.py` for the video scripts. The audio and image scripts also need the `video` and `files` folders beside their own. The system scripts work by themselves.

## Run a script

```sh
python3 scripts/files/find_duplicates.py ~/Pictures
```

On Windows, use `python` instead of `python3`. Every script lists its options with `--help`.

## What the scripts do to your files

- `bulk_rename.py`, `tidy_folder.py`, `sort_photos.py` and `prune_backups.py` only show what they would do. Add `--apply` to do it. There is no undo, so read the preview first.
- `find_duplicates.py` only lists files. `backup_folder.py` only adds a zip file.
- `check_videos.py` and the system scripts only look. They change nothing.
- The other video, audio and image scripts save a new file and never replace the original, even with `--overwrite`.

## Options that the video scripts share

The audio scripts, `shrink_images.py` and `remove_photo_info.py` have them too. `split_audio.py` and `check_videos.py` are different, as their pages explain.

| Option | What it does |
| --- | --- |
| `-o`, `--output` | The output file, or an existing folder to put it in. Without it, the result goes beside the original with a name such as `talk-compressed.mp4`. |
| `--overwrite` | Replaces an earlier result. Without it, the script stops if the output file exists. |

Most of them take several files at once, such as `*.mov`. If one fails, the others still run. With several files, `-o` has to be an existing folder.

Times can be seconds (`90`), minutes and seconds (`1:30`) or hours, minutes and seconds (`0:01:30.5`).

A result gets its real name only when it is complete. Until then it is called `.partial-` and a number, and it is removed if the script fails or is stopped.

## Long jobs on a server

A job stops when its SSH session drops. Run it inside `tmux` to keep it going, and put `nice` in front so the server stays responsive:

```sh
tmux
nice python3 scripts/video/compress_video.py ~/videos/*.mov --size 720
```

Press Ctrl+B and then D to leave it running. `tmux attach` brings it back.

## Run one on a schedule

Open your schedule with `crontab -e` and use full paths. This makes a backup every night at 2:30:

```
30 2 * * * python3 /home/you/helpful-scripts/scripts/files/backup_folder.py /home/you/Documents /mnt/backups >> /home/you/backup.log 2>&1
```

Old backups are never deleted by this. To keep only some of each age, add [prune_backups](files/prune_backups.md#clean-up-after-every-backup).

## Exit codes

For use in your own shell scripts:

| Code | Meaning |
| --- | --- |
| 0 | Everything worked |
| 1 | Something failed. The message says what. With several videos, at least one failed. |
| 2 | The command was typed wrong, such as an unknown option or a folder that doesn't exist |

`find_duplicates.py` and `backup_folder.py` can return 0 and still print warnings about files that they skipped.
