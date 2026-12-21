#!/usr/bin/env python3
"""Join videos end to end, even if their sizes and formats differ."""
import argparse
from pathlib import Path

from video_common import (Media, VideoError, check_length, choose_output, ffmpeg, h264, report, require_type, run,
                          safe_output)


def build_filter(clips, width, height, fps):
    """Give every clip the same size, frame rate and sound format, then join them."""
    parts, labels = [], ""
    for index, clip in enumerate(clips):
        parts.append(f"[{index}:V:0]fps={fps},scale=w='iw*sar':h=ih,"
                     f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                     f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[v{index}]")
        if clip.audio:
            sound = f"[{index}:a:0]aresample=48000:async=1:first_pts=0,"
        else:
            sound = f"anullsrc=r=48000:cl=stereo,atrim=duration={clip.need_duration()},"
        parts.append(f"{sound}aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[a{index}]")
        labels += f"[v{index}][a{index}]"
    parts.append(f"{labels}concat=n={len(clips)}:v=1:a=1[v][a]")
    return ";".join(parts)


def join(args):
    """Join all the inputs into one file, sized like the first."""
    if len(args.inputs) < 2:
        raise VideoError("give at least two videos")
    clips = []
    for path in args.inputs:
        try:
            clips.append(Media(path))
        except VideoError as error:
            raise VideoError(f"{path}: {error}") from None
    for clip in clips:
        if not clip.video:
            raise VideoError(f"there is no video in {clip.path}")
    if any(clip.subtitles for clip in clips):
        clips[0].subtitles = [True]  # so that one warning covers all the clips
        clips[0].warn_if_subtitles()
    for clip in clips:
        clip.warn_if_hdr()
    target = choose_output(args.inputs[0], args.output, "-joined", ".mp4")
    require_type(target, ".mp4", ".mkv", ".mov")
    width, height = (max(2, side // 2 * 2) for side in clips[0].display_size())
    sources = [part for clip in clips for part in ("-i", clip.source)]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg(*sources, "-filter_complex", build_filter(clips, width, height, clips[0].fps()),
               "-map", "[v]", "-map", "[a]", *h264(), "-c:a", "aac", "-b:a", "192k",
               "-map_chapters", "-1", "-movflags", "+faststart", partial)
    report(target, f", {len(clips)} videos, {width}x{height}")
    check_length(target, sum(clip.length([clip.video, *clip.audio[:1]]) or 0 for clip in clips))


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="The first video sets the size and frame rate.")
    parser.add_argument("inputs", nargs="+", type=Path, metavar="file", help="videos, in order")
    parser.add_argument("-o", "--output", type=Path, help="output file (default: beside the first video)")
    parser.add_argument("--overwrite", action="store_true", help="replace the output file if it exists")
    args = parser.parse_args()
    run(lambda: join(args))


if __name__ == "__main__":
    main()
