#!/usr/bin/env python3
"""Put a logo or a line of text on videos."""
import argparse
import tempfile
from pathlib import Path

from video_common import (Media, VideoError, add_file_arguments, choose_output, even_size, filter_value, has_filter,
                          number, plain_copy, redraw, run_each)

# Where the logo goes. W, H are the size of the video, w, h that of the logo, and M is the margin.
PLACES = {"top-left": ("M", "M"), "top-right": ("W-w-M", "M"), "bottom-left": ("M", "H-h-M"),
          "bottom-right": ("W-w-M", "H-h-M"), "center": ("(W-w)/2", "(H-h)/2")}


def mark(path, args):
    """Save one video with a logo or text on it."""
    if args.text is not None and not args.text.strip():
        raise VideoError("the text is empty")
    media = Media(path)
    media.need_video()
    width, height = even_size(media)
    margin = round(min(width, height) * 0.03)
    x, y = (place.replace("M", str(margin)) for place in PLACES[args.position])
    visible = args.opacity / 100
    target = choose_output(path, args.output, "-marked", ".mp4")
    with tempfile.TemporaryDirectory() as folder:
        if args.image:
            copy = plain_copy(args.image, folder)
            if not Media(copy).video:
                raise VideoError(f"{args.image} isn't a picture")
            graph = (f"[1:v]format=rgba,scale={max(2, round(width * args.size / 100))}:-1,"
                     f"colorchannelmixer=aa={visible:.3f}[logo];[in][logo]overlay={x}:{y}[out]")
            redraw(media, target, graph, args, [*args.inputs, args.image], ["-i", copy])
            return
        if not has_filter("drawtext"):
            raise VideoError("this ffmpeg was built without the drawtext filter. Use a picture with --image")
        file = Path(folder, "text.txt")
        file.write_bytes(args.text.encode("utf-8"))
        x, y = (place.replace("W", "w").replace("H", "h") for place in (x.replace("w", "text_w"), y.replace("h", "text_h")))
        # The width of a letter is about half its height.
        letters = max(8, round(width * args.size / 100 / max(1, len(args.text)) * 1.9))
        redraw(media, target, f"[in]drawtext=textfile={filter_value(file.as_posix())}:expansion=none:fontsize={letters}:"
               f"fontcolor=white@{visible:.3f}:borderw={max(1, letters // 16)}:bordercolor=black@{visible / 2:.3f}:"
               f"x={x}:y={y}[out]", args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--image", type=Path, metavar="FILE", help="a picture, such as a PNG that is see-through")
    what.add_argument("--text", help="a line of text, such as your name")
    parser.add_argument("--position", choices=list(PLACES), default="bottom-right", help="default: bottom-right")
    parser.add_argument("--size", type=number(1, 100, int), default=20, metavar="PERCENT",
                        help="how much of the video's width it takes (default: 20)")
    parser.add_argument("--opacity", type=number(1, 100, int), default=70, metavar="PERCENT",
                        help="100 hides what is behind it (default: 70)")
    run_each(parser.parse_args(), mark, label="-marked")


if __name__ == "__main__":
    main()
