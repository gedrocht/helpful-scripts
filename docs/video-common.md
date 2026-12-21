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

## Rules that keep files safe

- Write only through `safe_output`. Give it `args.inputs`, not only the current file, because it can only protect the originals it knows about. It then refuses to replace any input of the run, or a result that the same run just made.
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
| One `-filter_complex` instead of `-vf` with `-af` | A false warning |

The automatic checks run the tests on Ubuntu 20.04 for this reason. Passing on a newer ffmpeg isn't enough.
