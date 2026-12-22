#!/usr/bin/env python3
"""Make pictures narrower, wider, lower or taller without squeezing what is in them (content-aware scaling)."""
import argparse

from pillow_common import open_picture, save_picture
from video_common import VideoError, add_file_arguments, note, number, run_each


def find_seam(gray):
    """Return the column in each row of the path from top to bottom that is missed least when it is cut out.

    It counts how much the picture jumps where the two sides meet afterwards (forward energy).
    """
    import numpy as np
    height, width = gray.shape
    left = np.empty_like(gray)
    left[:, 1:], left[:, 0] = gray[:, :-1], gray[:, 0]
    right = np.empty_like(gray)
    right[:, :-1], right[:, -1] = gray[:, 1:], gray[:, -1]
    straight = np.abs(right - left)
    from_left = straight[1:] + np.abs(gray[:-1] - left[1:])
    from_right = straight[1:] + np.abs(gray[:-1] - right[1:])
    came_from = np.zeros((height, width), np.int8)
    total = straight[0].copy()
    padded = np.full(width + 2, np.inf, gray.dtype)
    for row in range(1, height):
        padded[1:-1] = total
        a = padded[:-2] + from_left[row - 1]
        b = padded[1:-1] + straight[row]
        c = padded[2:] + from_right[row - 1]
        total = np.minimum(np.minimum(a, b), c)
        came_from[row] = np.where(total == b, 0, np.where(total == a, -1, 1))
    seam = np.empty(height, np.intp)
    seam[-1] = np.argmin(total)
    for row in range(height - 1, 0, -1):
        seam[row - 1] = seam[row] + came_from[row, seam[row]]
    return seam


def seams(gray, count):
    """Return the columns of the original that belong to the first seams, as an array of (rows, count)."""
    import numpy as np
    height, width = gray.shape
    rows = np.arange(height)
    places = np.tile(np.arange(width), (height, 1))
    found = np.empty((height, count), np.intp)
    for index in range(count):
        seam = find_seam(gray)
        found[:, index] = places[rows, seam]
        keep = np.ones(gray.shape, bool)
        keep[rows, seam] = False
        gray, places = (table[keep].reshape(height, -1) for table in (gray, places))
        if index and index % 100 == 0:
            note(f"  {index} of {count} pixels...")
    return found


def set_width(pixels, width):
    """Return the pixels, an array of (rows, columns, colors), with another number of columns."""
    import numpy as np
    while pixels.shape[1] != width:
        height, old = pixels.shape[:2]
        # At most half of the picture is doubled at once, or the same dull stripe would be repeated over and over.
        count = old - width if width < old else min(width - old, max(1, old // 2))
        gray = pixels[:, :, :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
        copies = np.ones((height, old), np.intp)
        copies[np.arange(height)[:, None], seams(gray, count)] = 0 if width < old else 2
        pixels = np.repeat(pixels.reshape(height * old, -1), copies.ravel(), axis=0).reshape(height, -1, pixels.shape[2])
    return pixels


def carve(path, args):
    """Save one picture with another width, height or both."""
    try:
        import numpy as np
    except ImportError:
        raise VideoError("NumPy is not installed. On Ubuntu: sudo apt install python3-numpy") from None
    picture = open_picture(path)
    from PIL import Image
    width, height = args.width or picture.width, args.height or picture.height
    if (width, height) == picture.size:
        raise VideoError(f"this picture is {width}x{height} already")
    if width > picture.width * 2 or height > picture.height * 2:
        raise VideoError(f"at most twice the size works, which is {picture.width * 2}x{picture.height * 2} here")
    steps = abs(width - picture.width) * picture.height + abs(height - picture.height) * width
    if steps * max(picture.size) > 1e9:
        note("This is a big change for a big picture, so it can take minutes. shrink_images.py can make it smaller first.")
    pixels = np.asarray(picture)
    pixels = set_width(pixels, width)
    if height != picture.height:
        pixels = set_width(pixels.swapaxes(0, 1), height).swapaxes(0, 1)
    result = Image.fromarray(np.ascontiguousarray(pixels), picture.mode)
    result.info = picture.info
    save_picture(result, path, f"-{width}x{height}", args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--width", type=number(8, 20000, int), metavar="PIXELS", help="new width (default: as it is)")
    parser.add_argument("--height", type=number(8, 20000, int), metavar="PIXELS", help="new height (default: as it is)")
    args = parser.parse_args()
    if not (args.width or args.height):
        parser.error("give --width, --height or both")
    run_each(args, carve, label=r"-\d+x\d+")


if __name__ == "__main__":
    main()
