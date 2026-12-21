#!/usr/bin/env python3
"""Make videos smaller, by quality or to fit a size in MB."""
import argparse
import tempfile
from pathlib import Path

from video_common import (Media, VideoError, add_file_arguments, audio_codec, check_length, choose_output, ffmpeg,
                          megabytes, note, number, report, require_type, run_each, safe_output)

# CRF values: lower is better quality and a bigger file. The two codecs use different scales.
QUALITY = {"h264": {"high": 20, "medium": 24, "low": 29}, "h265": {"high": 23, "medium": 27, "low": 32}}


def shrink_filter(size):
    """Limit the shorter side, so 720 means 720p for portrait video too. Sides must be even."""
    if not size:
        return "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    return (f"scale=w='if(gt(iw,ih),-2,trunc(min({size},iw)/2)*2)'"
            f":h='if(gt(iw,ih),trunc(min({size},ih)/2)*2,-2)'")


def encoder(codec, preset):
    """ffmpeg options for the video encoder, without the quality or bitrate."""
    options = ["-c:v", {"h264": "libx264", "h265": "libx265"}[codec], "-preset", preset, "-pix_fmt", "yuv420p"]
    return options + (["-tag:v", "hvc1"] if codec == "h265" else [])  # Apple players need hvc1


def fit_size(media, partial, args, common, audio):
    """Encode in two passes, aiming at a file size.

    Tries lower bitrates if the file is too big. Raises VideoError if it can't be made to fit.
    """
    limit = args.target_mb
    audio_kbps = sum(int(audio_codec(".mp4", t.get("channels", 2))[1][:-1]) for t in media.audio)
    # 1 MB is 8000 kilobits. The 3% held back is for the file's own bookkeeping.
    kbps = limit * 8000 / media.need_duration() * 0.97 - audio_kbps
    for _ in range(4):
        if kbps < 50:
            raise VideoError(f"{limit:g} MB is too small for a video this long")
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder, "pass")
            for step in (1, 2):
                if args.codec == "h265":
                    # Quoted, because a colon starts the next setting, and Windows paths have one.
                    stats = str(log).replace("'", "'\\''")
                    passes = ["-x265-params", f"log-level=error:pass={step}:stats='{stats}'"]
                else:
                    passes = ["-pass", step, "-passlogfile", log]
                note(f"Pass {step} of 2...")
                end = ["-an", "-f", "null", "-"] if step == 1 else [*audio, "-movflags", "+faststart", partial]
                ffmpeg(*common, "-b:v", f"{kbps:.0f}k", *passes, *end)
        size = megabytes(partial)
        if size <= limit:
            return
        note(f"{size:.2f} MB is over the limit. Trying a lower bitrate.")
        kbps = (kbps + audio_kbps) * limit / size * 0.97 - audio_kbps
    raise VideoError(f"can't get under {limit:g} MB; try a smaller --size")


def compress(path, args):
    """Save a smaller copy of one video, or raise VideoError if it wouldn't be smaller."""
    media = Media(path)
    media.need_video()
    media.warn_if_hdr()
    media.warn_if_subtitles()
    target = choose_output(path, args.output, "-compressed", ".mp4")
    require_type(target, ".mp4")
    before = megabytes(path)
    if args.target_mb and before <= args.target_mb:
        raise VideoError(f"already under {args.target_mb:g} MB")
    common = ["-i", media.source, "-map", "0:V:0", "-vf", shrink_filter(args.size), *encoder(args.codec, args.preset)]
    audio = ["-map", "0:a?"]
    for index, track in enumerate(media.audio):
        codec, bitrate = audio_codec(".mp4", track.get("channels", 2))
        audio += [f"-c:a:{index}", codec, f"-b:a:{index}", bitrate]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        if args.target_mb:
            fit_size(media, partial, args, common, audio)
        else:
            quiet = ["-x265-params", "log-level=error"] if args.codec == "h265" else []
            ffmpeg(*common, "-crf", QUALITY[args.codec][args.quality], *quiet, *audio,
                   "-movflags", "+faststart", partial)
        if megabytes(partial) >= before:
            raise VideoError("already well compressed; nothing saved. Try --quality low or --size 720")
    after = megabytes(target)
    report(target, f", was {before:.1f} MB, {100 - 100 * after / before:.0f}% smaller")
    check_length(target, media.length([media.video, *media.audio]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--quality", choices=["high", "medium", "low"], default="medium", help="default: medium")
    how.add_argument("--target-mb", type=number(0.05, 1e6), help="make the file fit under this size")
    parser.add_argument("--size", type=number(64, 4320, int), metavar="PIXELS",
                        help="shrink the picture so its shorter side is at most this, such as 720")
    parser.add_argument("--codec", choices=["h264", "h265"], default="h264",
                        help="h265 is smaller but slower, and old devices can't play it (default: h264)")
    parser.add_argument("--preset", choices=["veryfast", "fast", "medium", "slow", "veryslow"], default="medium",
                        help="slower makes smaller files (default: medium)")
    run_each(parser.parse_args(), compress, label="-compressed")


if __name__ == "__main__":
    main()
