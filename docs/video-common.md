# How the video scripts work

`video_common.py` holds the code that the video scripts share. This page is for changing them or writing a new one.

## The path of one file

1. `run_each` calls the script's own function for each input, without those that `label` marks as earlier results, or `run` calls it once. Both turn a `VideoError` into a one-line message.
2. `Media` asks ffprobe what is in the file.
3. `choose_output` picks the output name, and `require_type` checks its extension.
4. `safe_output` gives the script a temporary path beside the output.
5. `ffmpeg` writes to the temporary path.
6. `safe_output` renames it to the real name. If anything failed, it deletes it instead.
7. `report` prints the result, and `check_length` checks that nothing is missing at the end.

A minimal video script:

```python
#!/usr/bin/env python3
"""Flip videos left to right."""
import argparse

from video_common import (Media, add_file_arguments, check_length, choose_output, ffmpeg, h264, report,
                          require_type, run_each, safe_output)


def flip(path, args):
    """Save a mirrored copy of one video."""
    media = Media(path)
    media.need_video()
    target = choose_output(path, args.output, "-flipped", ".mp4")
    require_type(target, ".mp4")
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg("-i", media.source, "-vf", "hflip,scale=trunc(iw/2)*2:trunc(ih/2)*2", *h264(), "-c:a", "aac", partial)
    report(target)
    check_length(target, media.length([media.video, *media.audio]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    run_each(parser.parse_args(), flip)


if __name__ == "__main__":
    main()
```

A script that changes only the picture can leave most of this to `redraw`. It takes a filter graph from `[in]` to `[out]`, and gives it a picture that is upright, with square pixels and even sides, whatever the original is like. `rotate_video.py` is the shortest example. Use `filter_value` for a path or text inside a filter graph, because ffmpeg gives many characters a meaning there.

## Effects

`effects_common.py` holds one function for each effect. Its name is the name that people type, and the first line of its docstring is the description that they see. It gets the size of the picture and a strength from 0 to 1, and returns a filter graph for `redraw`. A new function with `@effect` above it appears in the script, the web app and the API by itself. Add it to the table in [video_effects](video/video_effects.md), run `python3 website/pictures.py` to add it to the picture there, and look at its result at strengths 1, 50 and 100: the tests only notice if it fails or changes nothing.

## Rules that keep files safe

- Write only through `safe_output`. Give it `args.inputs`, not only the current file, because it can only protect the originals it knows about. It then refuses to replace any input of the run, or a result that the same run just made.
- `safe_output` also tells the web app about the finished file, so that it can show it. It does that only if the web app has set `HELPFUL_RESULTS` to the name of a list.
- Pass `media.source` to ffmpeg, not the path that was typed. It is absolute, so a name that starts with a dash isn't taken for an option.
- Call `check_length` at the end. ffmpeg reports success when a damaged input ends early.

## Problems with ffmpeg 4.2

Ubuntu 20.04 has ffmpeg 4.2.7. These lines look unnecessary on a newer version, but they aren't:

| Code | What goes wrong without it |
| --- | --- |
| `FILL_GAPS` (`aresample=async=1:first_pts=0`) | Gaps in the sound are closed, so everything after them plays too early |
| `-max_muxing_queue_size 9999` in `ffmpeg` | "Too many packets buffered" when one track starts much later than another |
| `aformat=channel_layouts=...` after `loudnorm` | A crash |
| `-r` instead of the `fps` filter in `change_speed.py` | The last frame freezes until the old end time |
| `remap` in the lens effects, instead of `v360` or `lenscorrection` | 4.2 doesn't have the first one, and the second one gives jagged edges |
| `-strict experimental` for AV1 | It refuses to encode AV1 |
| `afifo` before `acrossfade` in `join_audio.py` | A short blend loses the whole first file, or crashes, if a file isn't at 48000 Hz |
| Silence before `vibrato` in `audio_effects.py`, cut off after it | A loud crack at the start, because it plays what was left in memory |
| `format=yuv420p` before the vid.stab filters | A crash on every GIF |
| One `-filter_complex` instead of `-vf` with `-af` | A false warning |

The automatic checks run the tests on Ubuntu 20.04 for this reason. Passing on a newer ffmpeg isn't enough.
