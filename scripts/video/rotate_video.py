#!/usr/bin/env python3
"""Turn or mirror videos, such as one that was filmed sideways."""
import argparse

from video_common import Media, add_file_arguments, choose_output, redraw, run_each

TURNS = {"right": "transpose=1", "left": "transpose=2", "around": "hflip,vflip", "mirror": "hflip", "flip": "vflip"}


def turn(path, args):
    """Save one video turned or mirrored."""
    media = Media(path)
    media.need_video()
    redraw(media, choose_output(path, args.output, f"-{args.turn}", ".mp4"), f"[in]{TURNS[args.turn]}[out]", args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("turn", choices=list(TURNS), help="right and left are a quarter turn, around is a half turn, "
                                                          "mirror swaps left and right, flip swaps top and bottom")
    add_file_arguments(parser)
    run_each(parser.parse_args(), turn, label="-(?:" + "|".join(TURNS) + ")")


if __name__ == "__main__":
    main()
