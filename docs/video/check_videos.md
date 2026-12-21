# check_videos.py

Finds damaged or cut-off videos by playing them through without showing them. Use it after copying a collection, or before you delete the originals. It changes nothing. Needs ffmpeg.

```sh
python3 scripts/video/check_videos.py ~/videos
python3 scripts/video/check_videos.py ~/videos --quick
```

```
DAMAGED /home/you/videos/trip.mkv: stops at 0:12:41, but should last 0:31:05
48 video(s) checked, 1 damaged.
```

| Option | What it does | Default |
| --- | --- | --- |
| `path` | Videos, or folders to look through with their subfolders | |
| `--quick` | Plays only the last 10 seconds. It finds cut-off files, but not damage in the middle. | Off |
| `--all` | Also lists the videos that are fine | Off |

A file that isn't a video, or that you have no permission to read, is listed as `SKIPPED`. The script exits with code 1 if any video is damaged or skipped.

## Good to know

- A full check of a long video can take many minutes. For a big collection, start with `--quick`, or [run it in tmux](../getting-started.md#long-jobs-on-a-server).
- "Damaged" means that ffmpeg reported an error. Some of these videos still play with a short glitch, so watch one before you throw it away.
- Recordings from TV often start with a few errors, because they begin in the middle of the broadcast.
- Folders are searched for common video types. A file that you name yourself is checked whatever it is called.
