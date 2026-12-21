#!/usr/bin/env python3
"""Turn a video, or part of one, into a GIF."""
import argparse
import subprocess
import tempfile
from pathlib import Path

from video_common import (Media, VideoError, add_file_arguments, check_length, choose_output, clock, ffmpeg,
                          megabytes, note, number, report, require, require_type, run_each,
                          safe_output, timestamp)


def make_gif(media, target, fps, width, start, length, loop, lossy, folder):
    """Write one GIF to target. folder holds the temporary files."""
    clip = ["-ss", start, "-t", length, "-i", media.source]
    frames = f"fps={fps},scale=w='min({width},iw*sar)':h='max(1,ow*ih/(iw*sar))':flags=lanczos,setsar=1"
    palette = Path(folder, "palette.png")
    # Two runs instead of one filter graph: one graph holds every frame in memory.
    ffmpeg(*clip, "-map", "0:V:0", "-vf", f"{frames},palettegen=stats_mode=diff", palette)
    if not palette.exists():
        raise VideoError("there is no picture in that part of the video")
    ffmpeg(*clip, "-i", palette, "-filter_complex",
           f"[0:V:0]{frames}[v];[v][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
           "-loop", {"forever": 0, "once": -1}[loop], target)
    if lossy:
        smaller = Path(folder, "smaller.gif")
        result = subprocess.run(["gifsicle", "-O3", f"--lossy={lossy}", str(target), "-o", str(smaller)])
        if result.returncode:
            raise VideoError("gifsicle failed (see the messages above)")
        target.write_bytes(smaller.read_bytes())


def convert(path, args):
    """Turn one video into a GIF, making it narrower until it fits --max-mb."""
    media = Media(path)
    media.need_video()
    if args.lossy:
        require("gifsicle")
    duration = media.need_duration()
    if args.start >= duration:
        raise VideoError(f"--start is past the end of the video ({clock(duration)})")
    end = duration if args.end is None else min(args.end, duration)
    if end <= args.start:
        raise VideoError("--end must be after --start")
    length = end - args.start
    if length > 30:
        note(f"Note: {length:.0f} seconds makes a big GIF. Use --start and --end to pick a part.")
    media.warn_if_hdr()
    target = choose_output(path, args.output, "", ".gif")
    require_type(target, ".gif")
    width = min(args.width, media.display_size()[0])
    with safe_output(target, args.inputs, args.overwrite) as partial, tempfile.TemporaryDirectory() as folder:
        while True:
            make_gif(media, partial, args.fps, width, args.start, length, args.loop, args.lossy, folder)
            size = megabytes(partial)
            if not args.max_mb or size <= args.max_mb:
                break
            if width <= 80:
                raise VideoError(f"can't get under {args.max_mb:g} MB; try a shorter part or a lower --fps")
            note(f"{size:.1f} MB at {width} pixels wide is too big. Trying smaller.")
            # Size roughly follows the area, so the width follows its square root. Always shrink by at least 10%.
            shrink = min(0.9, (args.max_mb / size) ** 0.5 * 0.97)
            width = max(80, int(width * shrink))
    report(target, f", {width} pixels wide, {length:.1f} s")
    picture = media.length([media.video]) or end
    check_length(target, min(end, picture) - args.start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--start", type=timestamp, default=0, help="where to begin, such as 1:30")
    parser.add_argument("--end", type=timestamp, help="where to stop, such as 1:35")
    parser.add_argument("--width", type=number(16, 4096, int), default=480, help="most pixels wide (default: 480)")
    parser.add_argument("--fps", type=number(1, 50, int), default=12, help="frames per second (default: 12)")
    parser.add_argument("--max-mb", type=number(0.01, 1000), help="shrink the GIF until it is under this size")
    parser.add_argument("--lossy", type=number(1, 200, int), metavar="N",
                        help="squeeze harder with gifsicle; 30 is mild, 100 is strong")
    parser.add_argument("--loop", choices=["forever", "once"], default="forever")
    run_each(parser.parse_args(), convert)


if __name__ == "__main__":
    main()
