#!/usr/bin/env python3
"""Calm down shaky videos."""
import argparse
import tempfile
from pathlib import Path

from video_common import (CrashError, Media, VideoError, add_file_arguments, choose_output, even_size, ffmpeg, filter_value,
                          has_filter, note, redraw, run_each)

# How many frames before and after are averaged, and how far the picture may be moved back.
STRENGTHS = {"light": (8, 4), "medium": (15, 6), "strong": (40, 9)}


def stabilize(path, args):
    """Save one video with less shaking. It is read twice: first to measure the movement, and then to undo it."""
    media = Media(path)
    media.need_video()
    if not has_filter("vidstabdetect"):
        raise VideoError("this ffmpeg was built without vid.stab, which this needs. The one from Ubuntu has it")
    smoothing, shakiness = STRENGTHS[args.strength]
    width, height = even_size(media)
    target = choose_output(path, args.output, "-steady", ".mp4")
    # Both filters take colors apart in planes. A GIF has none, and crashes version 1.1.0 of vid.stab.
    planes = "format=yuv420p"
    with tempfile.TemporaryDirectory() as folder:
        moves = filter_value(Path(folder, "moves.trf").as_posix())
        note("Step 1 of 2: measuring the movement...")
        ffmpeg("-i", media.source, "-map", "0:V:0", "-vf",
               f"scale={width}:{height},setsar=1,{planes},vidstabdetect=shakiness={shakiness}:result={moves}",
               "-f", "null", "-")
        note("Step 2 of 2: undoing it...")
        edges = "optzoom=0:crop=black" if args.keep_edges else "optzoom=1"
        graph = (f"[in]{planes},vidstabtransform=input={moves}:smoothing={smoothing}:{edges}:interpol=bicubic,"
                 "unsharp=5:5:0.4:3:3:0[out]")
        try:
            redraw(media, target, graph, args, args.inputs)
        except CrashError:
            # On Windows, ffmpeg 8 crashes in this filter about once in a few hundred times, and then works again.
            note("ffmpeg crashed. Trying once more...")
            redraw(media, target, graph, args, args.inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--strength", choices=list(STRENGTHS), default="medium",
                        help="strong makes even walking look like floating, but follows quick turns late (default: medium)")
    parser.add_argument("--keep-edges", action="store_true",
                        help="don't zoom in to hide the moving edges, but show them in black")
    run_each(parser.parse_args(), stabilize, label="-steady")


if __name__ == "__main__":
    main()
