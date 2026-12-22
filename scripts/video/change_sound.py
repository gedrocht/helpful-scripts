#!/usr/bin/env python3
"""Remove the sound of videos, replace it, or put music under it. The picture is copied without loss."""
import argparse
from pathlib import Path

from video_common import (FILL_GAPS, MP4_TYPES, Media, VideoError, add_file_arguments, audio_codec, check_length,
                          choose_output, ffmpeg, number, report, require_type, run_each, safe_output, subtitle_options)


def new_sound(media, sound, args, seconds):
    """Return the filter graph that makes [a] from the new sound, and from the old one if that is kept."""
    same = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    graph = f"[1:a:0]{FILL_GAPS},{same},volume={args.volume / 100:.3f},apad,atrim=duration={seconds:.3f}"
    if args.fade:
        length = min(3, seconds / 2)
        graph += f",afade=t=out:st={seconds - length:.3f}:d={length:.3f}"
    if not (args.keep and media.audio):
        return f"{graph}[a]"
    # amix makes everything softer, so that the sum can't be too loud. The limiter does that job here.
    return (f"{graph}[new];[0:a:0]{FILL_GAPS},{same},apad,atrim=duration={seconds:.3f}[old];"
            "[old][new]amix=inputs=2,volume=2,alimiter=limit=0.95[a]")


def change(path, args):
    """Save one video with other sound, or with none."""
    media = Media(path)
    media.need_video()
    if args.mute and not media.audio:
        raise VideoError("this video has no sound already")
    kind = path.suffix.lower() if path.suffix.lower() in (*MP4_TYPES, ".mkv", ".webm") else ".mkv"
    target = choose_output(path, args.output, "-muted" if args.mute else "-sound", kind)
    require_type(target, *MP4_TYPES, ".mkv", ".webm")
    options = ["-map", "0:V:0", "-c:v", "copy"]
    inputs, sources = [], [*args.inputs]
    if args.sound:
        sound = Media(args.sound)
        sound.need_audio()
        sources.append(args.sound)
        seconds = media.length([media.video]) or media.need_duration()
        if args.loop:
            inputs += ["-stream_loop", -1]
        inputs += ["-i", sound.source]
        codec, bitrate = audio_codec(target.suffix, 2)
        options = ["-filter_complex", new_sound(media, sound, args, seconds), *options, "-map", "[a]", "-c:a", codec,
                   "-b:a", bitrate]
    options += subtitle_options(media, target.suffix.lower())
    if target.suffix.lower() in MP4_TYPES:
        options += ["-movflags", "+faststart"]
    with safe_output(target, sources, args.overwrite) as partial:
        ffmpeg("-i", media.source, *inputs, *options, partial)
    report(target)
    check_length(target, media.length([media.video]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--mute", action="store_true", help="remove the sound")
    what.add_argument("--sound", type=Path, metavar="FILE", help="use the sound of this audio file or video instead")
    parser.add_argument("--keep", action="store_true", help="with --sound: keep the old sound too, and mix the two")
    parser.add_argument("--volume", type=number(1, 400, int), default=100, metavar="PERCENT",
                        help="with --sound: how loud the new sound is (default: 100)")
    parser.add_argument("--loop", action="store_true", help="with --sound: repeat it until the video ends")
    parser.add_argument("--fade", action="store_true", help="with --sound: fade it out in the last 3 seconds")
    run_each(parser.parse_args(), change, label="-muted|-sound")


if __name__ == "__main__":
    main()
