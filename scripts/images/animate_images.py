#!/usr/bin/env python3
"""Turn pictures into an animated GIF or WebP."""
import argparse
from pathlib import Path

from pillow_common import on_background, open_picture
from video_common import (VideoError, add_output_arguments, choose_output, number, report, require_type, run, safe_output)


def frames(args):
    """Return the pictures, all in the size of the first one. Others are centered on white."""
    from PIL import Image
    size, result = None, []
    for path in args.inputs:
        try:
            picture = on_background(open_picture(path))
        except VideoError as error:
            raise VideoError(f"{path}: {error}") from None
        if not size:
            scale = min(1, args.width / picture.width)
            size = tuple(max(1, round(side * scale)) for side in picture.size)
        scale = min(size[0] / picture.width, size[1] / picture.height)
        inside = tuple(max(1, round(side * scale)) for side in picture.size)
        frame = Image.new("RGB", size, "white")
        frame.paste(picture.resize(inside, Image.LANCZOS), ((size[0] - inside[0]) // 2, (size[1] - inside[1]) // 2))
        result.append(frame)
    return result


def animate(args):
    """Save all the pictures as one animation."""
    if len(args.inputs) < 2:
        raise VideoError("an animation needs at least two pictures")
    target = choose_output(args.inputs[0], args.output, "-animated", ".gif")
    require_type(target, ".gif", ".webp")
    pictures = frames(args)
    if args.bounce:
        pictures += pictures[-2:0:-1]
    options = {"duration": round(args.seconds * 1000)}
    if target.suffix.lower() == ".gif":
        # Older versions of Pillow give every picture but the first one a fixed set of colors, unless they have their own.
        pictures = [picture.quantize(256, dither=1) for picture in pictures]
        if args.loop == "forever":
            options["loop"] = 0
    else:
        options.update(loop=int(args.loop == "once"), quality=85)
    with safe_output(target, args.inputs, args.overwrite) as partial:
        try:
            pictures[0].save(str(partial), save_all=True, append_images=pictures[1:], **options)
        except (ValueError, OSError) as error:
            raise VideoError(f"can't save the animation ({error})") from None
    report(target, f", {pictures[0].width}x{pictures[0].height}, {len(pictures)} pictures")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, metavar="picture", help="pictures, in the order they are shown")
    add_output_arguments(parser)
    parser.add_argument("--seconds", type=number(0.02, 60), default=0.5, help="how long each picture stays (default: 0.5)")
    parser.add_argument("--width", type=number(16, 4096, int), default=600, help="most pixels wide (default: 600)")
    parser.add_argument("--bounce", action="store_true", help="play it forward and then backward")
    parser.add_argument("--loop", choices=["forever", "once"], default="forever")
    args = parser.parse_args()
    run(lambda: animate(args))


if __name__ == "__main__":
    main()
