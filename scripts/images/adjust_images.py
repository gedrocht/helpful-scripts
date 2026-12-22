#!/usr/bin/env python3
"""Turn, crop and mirror pictures, and change their brightness, contrast, color and sharpness."""
import argparse

from pillow_common import open_picture, save_picture
from video_common import add_file_arguments, number, run_each

SHAPES = ["1:1", "4:3", "3:4", "3:2", "2:3", "4:5", "16:9", "9:16"]


def crop_to(picture, shape):
    """Return the biggest part from the middle that has a shape such as 16:9."""
    across, down = map(int, shape.split(":"))
    width = min(picture.width, max(1, round(picture.height * across / down)))
    height = min(picture.height, max(1, round(picture.width * down / across)))
    left, top = (picture.width - width) // 2, (picture.height - height) // 2
    return picture.crop((left, top, left + width, top + height))


def adjust(path, args):
    """Save one picture with all the changes."""
    picture = open_picture(path)
    from PIL import Image, ImageEnhance, ImageOps
    info = picture.info
    if args.turn:
        picture = picture.transpose({"left": Image.ROTATE_90, "right": Image.ROTATE_270, "around": Image.ROTATE_180}[args.turn])
    if args.mirror:
        picture = ImageOps.mirror(picture)
    if args.flip:
        picture = ImageOps.flip(picture)
    if args.crop:
        picture = crop_to(picture, args.crop)
    clear = picture.getchannel("A") if picture.mode == "RGBA" else None
    picture = picture.convert("RGB")
    if args.auto:
        # A few very dark and very bright pixels don't count.
        picture = ImageOps.autocontrast(picture, cutoff=0.5)
    for change, how in ((args.brightness, ImageEnhance.Brightness), (args.contrast, ImageEnhance.Contrast),
                        (args.color, ImageEnhance.Color), (args.sharpness, ImageEnhance.Sharpness)):
        if change:
            # Sharpening needs more than the others before one sees it.
            picture = how(picture).enhance(1 + change / 100 * (4 if how is ImageEnhance.Sharpness and change > 0 else 1))
    if clear:
        picture.putalpha(clear)
    picture.info = info
    save_picture(picture, path, "-adjusted", args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--turn", choices=["left", "right", "around"], help="a quarter turn, or a half one")
    parser.add_argument("--mirror", action="store_true", help="swap left and right")
    parser.add_argument("--flip", action="store_true", help="swap top and bottom")
    parser.add_argument("--crop", choices=SHAPES, help="cut to this shape, width to height, from the middle")
    parser.add_argument("--auto", action="store_true", help="use the full range from dark to bright, for dull pictures")
    for name, more in (("brightness", "brighter"), ("contrast", "more contrast"), ("color", "stronger colors"),
                       ("sharpness", "sharper")):
        parser.add_argument(f"--{name}", type=number(-100, 100, int), default=0, metavar="N",
                            help=f"from -100 to 100; above 0 is {more} (default: 0)")
    args = parser.parse_args()
    if not (args.turn or args.mirror or args.flip or args.crop or args.auto or args.brightness or args.contrast
            or args.color or args.sharpness):
        parser.error("say what to change, such as --turn or --brightness")
    run_each(args, adjust, label="-adjusted")


if __name__ == "__main__":
    main()
