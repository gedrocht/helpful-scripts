#!/usr/bin/env python3
"""Make one picture with frames from across a video, to see what is in it."""
import argparse
import shutil
import tempfile
from pathlib import Path

from video_common import (Media, VideoError, add_file_arguments, choose_output, clock, ffmpeg, note,
                          number, report, require_type, run_each, safe_output)

LARGEST_JPEG = 65500  # the most pixels ffmpeg writes for one side


def save_frame(media, moment, width, frame):
    """Save one frame as a small picture. Leaves no file if there is no frame at that time."""
    picture = ["-map", "0:V:0", "-frames:v", 1,
               "-vf", f"scale=w={width}:h='trunc({width}*ih/(iw*sar)/2)*2',setsar=1", frame]
    # Seeking to each frame is much faster than reading the whole video.
    ffmpeg("-ss", moment, "-i", media.source, *picture)
    if not frame.exists():
        # Some files can't be searched precisely near the end, so start earlier and read forward.
        lead = min(moment, 15)
        ffmpeg("-ss", moment - lead, "-i", media.source, "-ss", lead, *picture)


def sheet(path, args):
    """Save the preview picture of one video and print the time of every frame."""
    media = Media(path)
    media.need_video()
    media.warn_if_hdr()
    duration = media.need_duration()
    target = choose_output(path, args.output, "-preview", ".jpg")
    require_type(target, ".jpg", ".jpeg", ".png")
    count = args.columns * args.rows
    width, height = media.display_size()
    size = args.columns * (args.width + 6) + 6, args.rows * (args.width * height // max(1, width) + 6) + 6
    if target.suffix.lower() != ".png" and max(size) > LARGEST_JPEG:
        raise VideoError(f"the sheet would be {size[0]} x {size[1]} pixels, and JPEG allows {LARGEST_JPEG}. "
                         "Use a smaller --width or fewer --rows")
    # The middle of each part, which avoids the often black first and last frames.
    times = [duration * (index + 0.5) / count for index in range(count)]
    with safe_output(target, args.inputs, args.overwrite) as partial, tempfile.TemporaryDirectory() as folder:
        for index, moment in enumerate(times):
            frame = Path(folder, f"{index:04}.png")
            save_frame(media, moment, args.width, frame)
            if not frame.exists():
                if not index:
                    raise VideoError("no picture found in this file")
                note(f"Note: the picture ends before {clock(moment)}, so the last frame is repeated.")
                shutil.copyfile(str(Path(folder, f"{index - 1:04}.png")), str(frame))
        ffmpeg("-i", Path(folder, "%04d.png"), "-vf", f"tile={args.columns}x{args.rows}:padding=6:margin=6",
               "-frames:v", 1, "-q:v", 3, "-update", 1, partial)
    report(target)
    # In short videos, whole seconds would show several frames at the same time.
    labels = [clock(t) if duration > 2 * count else f"{t:.1f}s" for t in times]
    for row in range(args.rows):
        print("  Row", row + 1, *labels[row * args.columns:(row + 1) * args.columns])


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Prints the time of every frame, for trim_video.py.")
    add_file_arguments(parser)
    parser.add_argument("--columns", type=number(1, 12, int), default=4, help="default: 4")
    parser.add_argument("--rows", type=number(1, 20, int), default=4, help="default: 4")
    parser.add_argument("--width", type=number(64, 1920, int), default=320, help="width of each frame (default: 320)")
    run_each(parser.parse_args(), sheet)


if __name__ == "__main__":
    main()
