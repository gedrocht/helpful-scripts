# Getting started

## What you need

- Python 3.8 or newer. Ubuntu 20.04 comes with 3.8. Only the image scripts need Python packages: `sudo apt install python3-pil python3-numpy`.
- For the video and audio scripts, ffmpeg: `sudo apt install ffmpeg`. They work with version 4.2, the one in Ubuntu 20.04, and with newer ones.
- Only for `video_to_gif.py --lossy`, gifsicle: `sudo apt install gifsicle`.

## Get the scripts

```sh
git clone https://github.com/gedrocht/helpful-scripts.git
cd helpful-scripts
```

You don't need a GitHub account. To get later changes, run `git pull` in the folder.

Then check what else this computer needs, and make the scripts work from any folder:

```sh
python3 helpful.py doctor
python3 helpful.py install
```

[The helpful command](command.md) explains both.

To copy a script somewhere else, take the shared code in its folder along: `files_common.py` for the file scripts and `video_common.py` for the video scripts. The audio, image and data scripts also need the `video` and `files` folders beside their own. The system scripts work by themselves.

## Run a script

```sh
python3 scripts/files/find_duplicates.py ~/Pictures
```

If you installed the command, `helpful find_duplicates ~/Pictures` does the same. The other pages show the longer way, because that always works.

On Windows, use `python` instead of `python3`. Every script lists its options with `--help`.

[Common tasks](recipes.md) shows which scripts to use for what, and how to combine them.

## What the scripts do to your files

- `bulk_rename.py`, `tidy_folder.py`, `sort_photos.py` and `prune_backups.py` only show what they would do. Add `--apply` to do it. There is no undo, so read the preview first.
- `find_duplicates.py`, `compare_folders.py` and `summarize_table.py` only list things. `verify_files.py` only adds a hidden list to the folder.
- `backup_folder.py` only adds a zip file.
- `check_videos.py` and the system scripts only look. They change nothing.
- The other video, audio, image and data scripts save a new file and never replace the original, even with `--overwrite`.

## Options that the video scripts share

So do all other scripts that save a new file: the audio scripts, the image scripts except `sort_photos.py`, and `convert_table.py` and `clean_table.py`. `split_audio.py` and `check_videos.py` are different, as their pages explain.

| Option | What it does |
| --- | --- |
| `-o`, `--output` | The output file, or an existing folder to put it in. Without it, the result goes beside the original with a name such as `talk-compressed.mp4`. |
| `--overwrite` | Replaces an earlier result. Without it, the script stops if the output file exists. |

Most of them take several files at once, such as `*.mov`. If one fails, the others still run. With several files, `-o` has to be an existing folder, unless the script makes one result from all of them, such as `join_videos.py` or `make_collage.py`.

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

Old backups are never deleted by this. For that, or anything else that takes more than one script, make [a job](jobs.md).

## Exit codes

For use in your own shell scripts:

| Code | Meaning |
| --- | --- |
| 0 | Everything worked |
| 1 | Something failed. The message says what. With several files, at least one failed. `check_server.py`, `check_videos.py`, `compare_folders.py` and `verify_files.py` also use it when they find a problem. |
| 2 | The command was typed wrong, such as an unknown option or a folder that doesn't exist |

`find_duplicates.py` and `backup_folder.py` can return 0 and still print warnings about files that they skipped.
