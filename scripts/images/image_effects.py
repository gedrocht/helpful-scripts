#!/usr/bin/env python3
"""Change the look of pictures, with effects such as posterize, dither, fisheye, cartoon and VHS."""
import argparse
import tempfile

from image_common import upright_filter
from effects_common import EFFECTS, add_effect_arguments
from video_common import (Media, VideoError, add_file_arguments, choose_output, even, ffmpeg, plain_copy, report, require_type,
                          run_each, safe_output)

# How each type is written.
FORMATS = {".jpg": ["-pix_fmt", "yuvj444p", "-q:v", 2], ".jpeg": ["-pix_fmt", "yuvj444p", "-q:v", 2],
           ".png": ["-pix_fmt", "rgb24"], ".webp": ["-c:v", "libwebp", "-quality", 90]}


def add_effect(path, args):
    """Save one picture with an effect."""
    with tempfile.TemporaryDirectory() as folder:
        copy = plain_copy(path, folder)
        picture = Media(copy)
        if not picture.video:
            raise VideoError("this isn't a picture")
        if not picture.video.get("width"):
            raise VideoError("can't read this picture. It may be damaged")
        if picture.duration and picture.duration > 0.1:
            raise VideoError("this moves; use scripts/video/video_effects.py")
        turn = upright_filter(path)
        width, height = picture.video["width"], picture.video["height"]
        if "transpose" in turn:
            width, height = height, width
        width, height = even(width), even(height)
        kind = path.suffix.lower() if path.suffix.lower() in FORMATS else ".jpg"
        target = choose_output(path, args.output, f"-{args.effect.replace('_', '-')}", kind)
        require_type(target, *FORMATS)
        # What is see-through becomes white, because most effects can't keep it.
        graph = (f"[0:v]{turn}scale={width}:{height},setsar=1,format=rgba,split[back][front];"
                 "[back]lutrgb=r=255:g=255:b=255:a=255[white];[white][front]overlay=format=rgb[in];"
                 + EFFECTS[args.effect](width, height, args.strength / 100))
        with safe_output(target, args.inputs, args.overwrite) as partial:
            # -noautorotate, because newer versions of ffmpeg would turn the photo a second time.
            ffmpeg("-noautorotate", "-i", copy, "-filter_complex", graph, "-map", "[out]", "-frames:v", 1,
                   *FORMATS[target.suffix.lower()], partial)
    report(target, f", {width}x{height}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_effect_arguments(parser)
    add_file_arguments(parser)
    names = "|".join(name.replace("_", "-") for name in EFFECTS)
    run_each(parser.parse_args(), add_effect, label=f"-(?:{names})")


if __name__ == "__main__":
    main()
