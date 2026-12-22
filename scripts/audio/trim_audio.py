#!/usr/bin/env python3
"""Keep one part of an audio file, and fade it in and out."""
import argparse
from pathlib import Path

from audio_common import open_audio
from level_audio import COVER_ART, KEEP
from video_common import (FILL_GAPS, VideoError, add_output_arguments, audio_codec, check_length, choose_output, clock,
                          ffmpeg, number, report, run, safe_output, timestamp)


def trim(args):
    """Save the part between --start and --end. It is encoded again, so it is exact."""
    media = open_audio(args.input)
    duration = media.need_duration()
    end = duration if args.end is None else min(args.end, duration)
    if args.start >= duration:
        raise VideoError(f"--start is past the end of the recording ({clock(duration)})")
    if end <= args.start:
        raise VideoError("--end must be after --start")
    length = end - args.start
    if length < 0.01:
        raise VideoError("that part is too short; it must last at least 0.01 seconds")
    if args.fade_in + args.fade_out > length:
        raise VideoError(f"the fades are longer than the part, which lasts {length:.1f} s")
    kind = media.path.suffix.lower()
    target = choose_output(args.input, args.output, "-trimmed", kind if kind in KEEP else ".m4a")
    kind = target.suffix.lower()
    if kind not in KEEP:
        raise VideoError(f"can't write {kind} files; use .mp3, .m4a, .opus, .flac or .wav")
    filters = f"{FILL_GAPS},atrim=start={args.start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS"
    if args.fade_in:
        filters += f",afade=t=in:d={args.fade_in:.3f}"
    if args.fade_out:
        filters += f",afade=t=out:st={length - args.fade_out:.3f}:d={args.fade_out:.3f}"
    codec, bitrate = audio_codec(kind, media.audio[0].get("channels", 2))
    with safe_output(target, [args.input], args.overwrite) as partial:
        ffmpeg("-i", media.source, "-map", "0:a:0", *(["-map", "0:v?", "-c:v", "copy"] if kind in COVER_ART else []), "-af",
               filters, "-c:a", codec, *(["-b:a", bitrate] if bitrate else []), "-map_chapters", "-1", partial)
    report(target, f", {clock(args.start)} to {clock(end)}")
    check_length(target, length)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, metavar="file")
    add_output_arguments(parser)
    parser.add_argument("--start", type=timestamp, default=0, help="where to begin, such as 1:30")
    parser.add_argument("--end", type=timestamp, help="where to stop, such as 2:45")
    parser.add_argument("--fade-in", type=number(0, 60), default=0, metavar="SECONDS", help="start softly (default: 0)")
    parser.add_argument("--fade-out", type=number(0, 60), default=0, metavar="SECONDS", help="end softly (default: 0)")
    args = parser.parse_args()
    if not (args.start or args.end is not None or args.fade_in or args.fade_out):
        parser.error("give --start, --end, --fade-in or --fade-out")
    run(lambda: trim(args))


if __name__ == "__main__":
    main()
