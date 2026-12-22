#!/usr/bin/env python3
"""Cut off the black bars around videos."""
import argparse
import re
import subprocess

from video_common import (Media, VideoError, add_file_arguments, choose_output, even_size, note, number, option, redraw,
                          run_each)

LOOKS = 12  # places in the video at which the bars are measured


def find_picture(media, limit):
    """Return (width, height, x, y) of the part that isn't black at any of several times."""
    width, height = even_size(media)
    length = media.need_duration()
    left, top, right, bottom = width, height, 0, 0
    measured = False
    for index in range(LOOKS):
        start = length * (index + 0.5) / LOOKS
        # metadata prints to stdout in a fixed form. The log on stderr isn't the same in every version.
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-ss", option(start), "-i", media.source, "-map",
             "0:V:0", "-frames:v", "4", "-vf", f"scale={width}:{height},setsar=1,cropdetect={limit}:2:0,metadata=print:file=-",
             "-f", "null", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        text = result.stdout.decode("utf-8", "replace")
        found = {side: [int(value) for value in re.findall(rf"^lavfi\.cropdetect\.{side}=(\d+)", text, re.M)]
                 for side in ("x1", "x2", "y1", "y2")}
        measured = measured or all(found.values())
        # A black moment has its sides the wrong way around.
        if all(found.values()) and found["x2"][-1] > found["x1"][-1] and found["y2"][-1] > found["y1"][-1]:
            left, right = min(left, found["x1"][-1]), max(right, found["x2"][-1])
            top, bottom = min(top, found["y1"][-1]), max(bottom, found["y2"][-1])
    if not measured:
        raise VideoError("this video is too short to measure the bars")
    if right <= left or bottom <= top:
        raise VideoError("the whole picture is black")
    left, top = left + left % 2, top + top % 2
    return (right + 1 - left) // 2 * 2, (bottom + 1 - top) // 2 * 2, left, top


def cut(path, args):
    """Save one video without its bars."""
    media = Media(path)
    media.need_video()
    width, height, x, y = find_picture(media, args.darkness)
    old = even_size(media)
    # A few dark lines at the edge are normal, and not worth encoding everything again.
    if old[0] - width < 8 and old[1] - height < 8:
        raise VideoError("there are no black bars")
    if width < 16 or height < 16:
        raise VideoError("almost everything is black; try a lower --darkness")
    note(f"The picture is {width}x{height} of {old[0]}x{old[1]}.")
    redraw(media, choose_output(path, args.output, "-cropped", ".mp4"), f"[in]crop={width}:{height}:{x}:{y}[out]", args,
           args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--darkness", type=number(1, 100, int), default=24,
                        help="how bright the bars may be, of 255. Raise it if bars that aren't quite black stay "
                             "(default: 24)")
    run_each(parser.parse_args(), cut, label="-cropped")


if __name__ == "__main__":
    main()
