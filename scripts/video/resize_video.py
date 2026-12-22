#!/usr/bin/env python3
"""Resize videos to a standard resolution such as 720p or 4K, or to a shape such as 9:16 for phones."""
import argparse

from video_common import (Media, VideoError, add_file_arguments, choose_output, even, even_size, note, number, redraw,
                          run_each)

SIZES = {"240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "1440p": 1440, "4k": 2160, "8k": 4320}
SHAPES = ["16:9", "9:16", "1:1", "4:5", "4:3", "3:4", "21:9"]


def new_size(width, height, args):
    """Return the width and height of the result."""
    if args.width and args.height:
        return even(args.width), even(args.height)
    if args.shape:
        across, down = map(int, args.shape.split(":"))
        shape = across / down
    else:
        shape = width / height
    if args.width:
        return even(args.width), even(args.width / shape)
    if args.height:
        return even(args.height * shape), even(args.height)
    if args.size:
        short = SIZES[args.size]
        return (even(short * shape), short) if shape >= 1 else (short, even(short / shape))
    # Only a shape: the biggest one that fits into the picture, so that nothing is enlarged.
    return (even(height * shape), even(height)) if width / height > shape else (even(width), even(width / shape))


def fitting(width, height, how):
    """Return the filter graph that puts [in] into a picture of this size."""
    size = f"{width}:{height}"
    inside, around = (f"scale={size}:force_original_aspect_ratio={way}" for way in ("decrease", "increase"))
    if how == "stretch":
        return f"[in]scale={size}[out]"
    if how == "crop":
        return f"[in]{around},crop={size}[out]"
    if how == "bars":
        return f"[in]{inside},pad={size}:(ow-iw)/2:(oh-ih)/2[out]"
    return (f"[in]split[back][front];[back]{around},crop={size},gblur=sigma={max(width, height) / 50:.2f},eq=brightness=-0.1"
            f"[soft];[front]{inside}[whole];[soft][whole]overlay=(W-w)/2:(H-h)/2[out]")


def resize(path, args):
    """Save one video in another size."""
    media = Media(path)
    media.need_video()
    old = even_size(media)
    width, height = new_size(*old, args)
    if (width, height) == old:
        raise VideoError(f"this video is {width}x{height} already")
    if max(width, height) > 8192:
        raise VideoError(f"{width}x{height} is too big; most players stop at 8192 pixels")
    if width * height > old[0] * old[1] * 1.05:
        note(f"Note: this enlarges the picture from {old[0]}x{old[1]}. That adds no detail.")
    target = choose_output(path, args.output, f"-{width}x{height}", ".mp4")
    # A pixel more or less from rounding isn't worth a black line.
    same_shape = abs(width / height - old[0] / old[1]) < 2 / min(height, old[1])
    redraw(media, target, fitting(width, height, "stretch" if same_shape else args.fit), args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--size", choices=list(SIZES), help="a standard resolution. It counts the shorter side, so 720p "
                                                            "also works for videos that are taller than wide")
    parser.add_argument("--shape", choices=SHAPES, help="width to height, such as 9:16 for a phone or 1:1 for a square "
                                                        "(default: as it is)")
    parser.add_argument("--width", type=number(16, 8192, int), metavar="PIXELS", help="an exact width instead of --size")
    parser.add_argument("--height", type=number(16, 8192, int), metavar="PIXELS", help="an exact height instead of --size")
    parser.add_argument("--fit", choices=["bars", "blur", "crop", "stretch"], default="bars",
                        help="what to do if the shape changes: add black bars, fill them with a blurred copy, cut off the "
                             "sides, or distort the picture (default: bars)")
    args = parser.parse_args()
    if args.size and (args.width or args.height):
        parser.error("use either --size, or --width and --height")
    if args.shape and args.width and args.height:
        parser.error("--width and --height already give the shape")
    if not (args.size or args.shape or args.width or args.height):
        parser.error("give --size, --shape, --width or --height")
    run_each(args, resize, label=r"-\d+x\d+")


if __name__ == "__main__":
    main()
