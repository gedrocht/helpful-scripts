#!/usr/bin/env python3
"""Put several pictures into one, as a grid or in rows."""
import argparse
import math
from pathlib import Path

from pillow_common import on_background, open_picture, save_picture
from video_common import VideoError, add_output_arguments, number, run

COLORS = {"white": "white", "black": "black", "gray": "#808080"}
NO_ROOM = "there is no room left for the pictures; use fewer --columns, a smaller --gap or a bigger --width"
MOST_PIXELS = 400_000_000  # which takes more than 2 GB of memory


def check_size(width, height):
    """Raise VideoError if the result would get too big. Call it before the slow work."""
    if height > 65000 or width * height > MOST_PIXELS:
        raise VideoError("the result would be too big; use more --columns or a smaller --width")


def grid(pictures, width, columns, gap):
    """Return (size, [(picture, x, y)]) with every picture cropped to a square."""
    from PIL import Image, ImageOps
    side = (width - gap * (columns + 1)) // columns
    if side < 1:
        raise VideoError(NO_ROOM)
    size = (gap + columns * (side + gap), gap + math.ceil(len(pictures) / columns) * (side + gap))
    check_size(*size)
    placed = [(ImageOps.fit(picture, (side, side), Image.LANCZOS), gap + index % columns * (side + gap),
               gap + index // columns * (side + gap)) for index, picture in enumerate(pictures)]
    return size, placed


def rows(pictures, width, columns, gap):
    """Return (size, [(picture, x, y)]) with whole pictures, each row as high as it takes to fill the width."""
    from PIL import Image
    placed, y = [], gap
    # The rest is spread over the rows, so that the last one doesn't hold a single huge picture.
    count = math.ceil(len(pictures) / columns)
    starts = [round(index * len(pictures) / count) for index in range(count + 1)]
    for start, end in zip(starts, starts[1:]):
        row = pictures[start:end]
        room = width - gap * (len(row) + 1)
        if room < len(row):
            raise VideoError(NO_ROOM)
        height = max(1, round(room / sum(picture.width / picture.height for picture in row)))
        check_size(width, y + height + gap)
        x = gap
        for index, picture in enumerate(row):
            wide = max(1, round(height * picture.width / picture.height))
            if index == len(row) - 1:
                wide = max(1, width - gap - x)  # takes up what rounding left over
            placed.append((picture.resize((wide, height), Image.LANCZOS), x, y))
            x += wide + gap
        y += height + gap
    return (width, y), placed


def make(args):
    """Save one picture with all the others in it."""
    pictures = []
    for path in args.inputs:
        try:
            picture = on_background(open_picture(path), COLORS[args.background])
        except VideoError as error:
            raise VideoError(f"{path}: {error}") from None
        picture.thumbnail((args.width, args.width * 4))  # so that many big photos fit into memory
        pictures.append(picture)
    from PIL import Image
    columns = min(args.columns or math.ceil(math.sqrt(len(pictures))), len(pictures))
    size, placed = {"grid": grid, "rows": rows}[args.layout](pictures, args.width, columns, args.gap)
    result = Image.new("RGB", size, COLORS[args.background])
    for picture, x, y in placed:
        result.paste(picture, (x, y))
    save_picture(result, args.inputs[0], "-collage", args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, metavar="picture", help="pictures, in the order they are shown")
    add_output_arguments(parser)
    parser.add_argument("--layout", choices=["grid", "rows"], default="grid",
                        help="grid crops every picture to a square, rows shows them whole (default: grid)")
    parser.add_argument("--columns", type=number(1, 100, int), help="pictures in each row (default: as many as rows)")
    parser.add_argument("--width", type=number(100, 20000, int), default=2000, metavar="PIXELS",
                        help="of the result (default: 2000)")
    parser.add_argument("--gap", type=number(0, 500, int), default=10, metavar="PIXELS",
                        help="space between and around them (default: 10)")
    parser.add_argument("--background", choices=list(COLORS), default="white", help="default: white")
    args = parser.parse_args()
    run(lambda: make(args))


if __name__ == "__main__":
    main()
