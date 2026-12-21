#!/usr/bin/env python3
"""Cut a part out of a video."""
import argparse
from pathlib import Path

from video_common import (MP4_TYPES, Media, VideoError, add_output_arguments, audio_codec, check_length, choose_output,
                          clock, ffmpeg, h264, note, report, require_type, run, safe_output, subtitle_options,
                          timestamp)


def trim(args):
    """Save the part between --start and --end, copied as it is or encoded again with --exact."""
    media = Media(args.input)
    media.need_video()
    duration = media.need_duration()
    end = duration if args.end is None else min(args.end, duration)
    if args.start >= duration:
        raise VideoError(f"--start is past the end of the video ({clock(duration)})")
    if end <= args.start:
        raise VideoError("--end must be after --start")
    target = choose_output(args.input, args.output, "-trimmed", ".mp4" if args.exact else media.path.suffix)
    options = ["-map", "0:V:0", "-map", "0:a?"]
    if args.exact:
        require_type(target, ".mp4", ".mkv", ".mov")
        media.warn_if_hdr()
        media.warn_if_subtitles()
        options += ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", *h264(18)]
        for index, track in enumerate(media.audio):
            codec, bitrate = audio_codec(target.suffix, track.get("channels", 2))
            options += [f"-c:a:{index}", codec, f"-b:a:{index}", bitrate]
    else:
        options += ["-c", "copy", *subtitle_options(media, target.suffix.lower()), "-avoid_negative_ts", "make_zero"]
    if target.suffix.lower() in MP4_TYPES:
        options += ["-movflags", "+faststart"]
    with safe_output(target, [args.input], args.overwrite) as partial:
        ffmpeg("-ss", args.start, "-i", media.source, "-t", end - args.start, *options,
               "-map_chapters", "-1", partial)
        if not Media(partial).video:
            raise VideoError("there is no picture in that part of the video")
    report(target, f", {clock(args.start)} to {clock(end)}")
    tracks = media.length([media.video, *media.audio])
    check_length(target, min(end, tracks or end) - args.start)
    extra = (Media(target).duration or 0) - (end - args.start)
    if not args.exact and extra > 0.5:
        note(f"Note: it begins about {extra:.1f} seconds early. Add --exact to start on the exact frame.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, metavar="file")
    add_output_arguments(parser)
    parser.add_argument("--start", type=timestamp, default=0, help="where to begin, such as 1:30")
    parser.add_argument("--end", type=timestamp, help="where to stop, such as 2:45")
    parser.add_argument("--exact", action="store_true",
                        help="cut at the exact frame. Slower, because it encodes again. Without it, the cut is "
                             "instant and lossless but can begin a few seconds early")
    args = parser.parse_args()
    if not args.start and args.end is None:
        parser.error("give --start, --end or both")
    run(lambda: trim(args))


if __name__ == "__main__":
    main()
