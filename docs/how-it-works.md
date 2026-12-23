# How the project is built

This page is the map for anyone who wants to change the scripts, or is curious how they work.

## The parts

| Folder | What it holds |
| --- | --- |
| `scripts/` | The scripts, in one folder for each category |
| `helpful.py` | [The helpful command](command.md), which only reads what was typed and passes it on. `helpful.cmd` starts it on Windows. |
| `toolkit/` | What that command does: finding and starting scripts, [jobs](jobs.md), and checking and installing |
| `tests/` | Tests that run the scripts and check the results. It has the same folders as `scripts/`. |
| `webapp/` | [The web app](web-app.md), which runs the scripts from a browser, and [its API](api.md) |
| `docs/` | This documentation, as text files. It has the same folders too. |
| `website/` | The programs that turn `docs/` into this website, make its example pictures and the coverage badge, and pack a release |
| `.github/` | The checks that GitHub runs on every change |

## How scripts share code

A script holds only what is special about its own job. Everything that several scripts need is in a file whose name ends in `_common.py`:

| Shared file | What it takes care of | Used by |
| --- | --- | --- |
| `files_common.py` | Folder names that are typed wrong, output that is cut off, stopping halfway | The file scripts, `sort_photos.py`, `summarize_table.py` and the `helpful` command |
| `video_common.py` | Starting ffmpeg, naming results, saving them safely | The video, audio, image and data scripts |
| `effects_common.py` | The effects, each as a filter for ffmpeg | `video_effects.py` and `image_effects.py` |
| `audio_common.py` | Finding the pauses in a recording | The audio scripts |
| `image_common.py` | Reading the hidden details in pictures, and which way up they go | The image scripts, `draw_audio.py` and `make_slideshow.py` |
| `pillow_common.py` | Opening and saving pictures with Pillow | The image scripts that change pictures |
| `table_common.py` | Reading and writing CSV, TSV and JSON | The data scripts |

The system scripts share nothing, so each one works by itself.

## One command on top

The scripts know nothing about the `helpful` command, the jobs or the web app. Those read the scripts from the outside, so a new script appears in all three by itself, and each script keeps working alone.

- **`helpful`** reads the name and the first line of every file in `scripts/`. When it runs a script, the script takes its place completely, so exit codes and Ctrl+C work as always.
- **Jobs** can start only these scripts, never another program. `helpful job check` asks a script for its options in the same way as the web app, with `find_parser` in `webapp/describe.py`.
- **The web app** is a page on top of [an API](api.md). That checks every path first, because it can be reached from the network. Jobs don't, because whoever can write a job can already do everything that it does.

## Two patterns

**Scripts that change files make a plan first.** `tidy_folder.py`, for example, has a function `plan_moves` that returns a list of old and new names. A plan never overwrites a file. Without `--apply` the list is only printed. With `--apply`, the script makes the list again and carries it out, so what you saw is what happens, unless the files changed in between.

**Scripts that make files write to a temporary name.** The result is renamed to its real name when it is complete, and deleted if anything goes wrong. So a file with the right name is a finished file. [How the video scripts work](video-common.md) follows one file through all the steps.

## Choices, and the reasons for them

| Choice | Reason |
| --- | --- |
| Python 3.8 | It comes with Ubuntu 20.04, so a server needs nothing new |
| Only Python's own library | Nothing to install or keep up to date. The exceptions are Pillow, for most image scripts, and NumPy, for `carve_images.py`. |
| ffmpeg as a separate program | It handles nearly every video format, and Ubuntu keeps it updated |
| Preview unless `--apply` is given | A typing mistake costs nothing |
| Messages in one line | They have to make sense to someone who doesn't know Python |

## What keeps it working

Every change is tested on Ubuntu 20.04, on current Ubuntu and on Windows before it is added, and on a Mac afterwards. The tests also fail if a script has no documentation. [Testing](testing.md) has the details.
