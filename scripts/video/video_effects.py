#!/usr/bin/env python3
"""Change the look of videos, with effects such as posterize, dither, fisheye, cartoon and VHS."""
import argparse

from effects_common import EFFECTS, describe
from video_common import (Media, VideoError, add_file_arguments, choose_output, clock, even_size, ffmpeg, number,
                          redraw, report, require_type, run_each, safe_output, timestamp)


def add_effect(path, args):
    """Save one video with an effect, or with --try-at only one picture of it."""
    media = Media(path)
    media.need_video()
    graph = EFFECTS[args.effect](*even_size(media), args.strength / 100)
    label = f"-{args.effect.replace('_', '-')}"
    if args.try_at is None:
        redraw(media, choose_output(path, args.output, label, ".mp4"), graph, args, args.inputs)
        return
    target = choose_output(path, args.output, label, ".jpg")
    require_type(target, ".jpg", ".jpeg", ".png")
    width, height = even_size(media)
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg("-ss", args.try_at, "-i", media.source, "-filter_complex",
               f"[0:V:0]scale={width}:{height},setsar=1[in];{graph}", "-map", "[out]", "-frames:v", 1, "-q:v", 2, partial)
        if not partial.exists():
            raise VideoError(f"there is no picture at {clock(args.try_at)}")
    report(target)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="effects:\n" + "\n".join(f"  {name:13} {describe(name)}" for name in EFFECTS))
    parser.add_argument("effect", choices=list(EFFECTS), metavar="effect", help="one of the names below")
    add_file_arguments(parser)
    parser.add_argument("--strength", type=number(1, 100, int), default=50, help="1 is subtle, 100 is extreme (default: 50)")
    parser.add_argument("--try-at", type=timestamp, metavar="TIME",
                        help="save only one picture from this time, such as 0:10, to see what it will look like")
    names = "|".join(name.replace("_", "-") for name in EFFECTS)
    run_each(parser.parse_args(), add_effect, label=f"-(?:{names})")


if __name__ == "__main__":
    main()
