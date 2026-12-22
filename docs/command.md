# The helpful command

`helpful` is one command for all the scripts. It lists them, finds the right one, and runs it, so you don't have to remember which folder a script is in.

```sh
python3 helpful.py find photos date
python3 helpful.py sort_photos ~/Unsorted ~/Pictures
```

On Windows, open a terminal in the folder of the scripts and type `helpful` instead of `python3 helpful.py`.

## Use it from any folder

```sh
python3 helpful.py install
```

This puts a link named `helpful` in `~/.local/bin`, for your account only. Ubuntu looks there from the next time you sign in. From then on, `helpful` is enough:

```sh
cd ~/Videos
helpful compress_video *.mov --size 720
```

On Windows, `helpful install` changes nothing. It tells you which folder to add to your Path, and where. Open a new terminal afterwards.

`install --remove` takes the link away again. If you move the folder with the scripts, run `install` once more from its new place.

## What it can do

| Command | What it does |
| --- | --- |
| `helpful` | Lists every script |
| `helpful list video` | Lists the scripts in one category |
| `helpful find WORD` | Finds scripts by what they do. With several words, it looks for scripts that have to do with all of them. |
| `helpful NAME ...` | Runs a script, with everything after its name |
| `helpful NAME --help` | Shows the options of a script. `helpful help NAME` does the same. |
| `helpful docs NAME` | Shows the page about a script in the terminal |
| `helpful job` | Lists your jobs. See [Jobs](jobs.md) for making and running them. |
| `helpful web ...` | Starts [the web app](web-app.md), such as `helpful web --folder ~/Videos` |
| `helpful --version` | Shows the version of the scripts |
| `helpful doctor` | Checks that this computer has what the scripts need |
| `helpful install` | Makes `helpful` work from any folder |

## Check the computer

`helpful doctor` says what is missing, what it is for and how to get it. It installs nothing itself.

```
OK       Python 3.8.10
OK       ffmpeg 4.2.7-0ubuntu0.1
MISSING  Pillow, for most image scripts: sudo apt install python3-pil
optional gifsicle, only for video_to_gif --lossy: sudo apt install gifsicle
OK       helpful works from any folder
1 thing(s) missing. All other scripts work without them.
```

The exit code is 1 if something is missing that a script can't do without.

## Good to know

- `compress-video`, `Compress_Video` and `compress_video.py` all mean `compress_video`.
- A script behaves the same as when you start it by itself, with the same exit codes. The longer way, such as `python3 scripts/video/compress_video.py`, keeps working.
- On Windows, the terminal doesn't turn `*.mov` into the names of your files, so a script says that it can't find `*.mov`. Type the names, or put the line in [a job](jobs.md), where `*` works everywhere.
- The scripts themselves don't need this command. You can still copy one somewhere else, [with its shared code](getting-started.md#get-the-scripts).
