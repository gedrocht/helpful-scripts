#!/usr/bin/env python3
"""Speed up or slow down videos. Voices keep their normal pitch."""
import argparse

from video_common import (FILL_GAPS, Media, add_file_arguments, audio_codec, check_length, choose_output, ffmpeg,
                          h264, number, report, require_type, run_each, safe_output, track_names)


def tempo_filter(speed):
    """Chain steps of 0.5 to 2, because bigger steps skip sound instead of blending it."""
    steps = []
    while speed > 2:
        steps.append(2.0)
        speed /= 2
    while speed < 0.5:
        steps.append(0.5)
        speed /= 0.5
    steps.append(speed)
    return ",".join([FILL_GAPS, *(f"atempo={step:.6f}" for step in steps)])


def change(path, args):
    """Save a faster or slower copy of one video."""
    media = Media(path)
    media.need_video()
    media.warn_if_hdr()
    media.warn_if_subtitles()
    target = choose_output(path, args.output, f"-{args.speed:g}x", ".mp4")
    require_type(target, ".mp4", ".mkv", ".mov")
    picture = f"setpts=PTS/{args.speed},scale=trunc(iw/2)*2:trunc(ih/2)*2"
    # -r keeps the original frame rate. Otherwise 8x of a 30 fps video would be 240 fps.
    # (The fps filter would do too, but in ffmpeg 4.2 it freezes the last frame until the old end time.)
    # One filter graph for everything, because 4.2 also prints a false warning when -vf and -af are combined.
    graph = [f"[0:V:0]{picture}[v]"]
    options = ["-map", "[v]", "-r", media.fps(), *h264()]
    if media.audio and not args.mute:
        options += track_names(media.audio)
        for index, track in enumerate(media.audio):
            codec, bitrate = audio_codec(target.suffix, track.get("channels", 2))
            graph.append(f"[0:a:{index}]{tempo_filter(args.speed)}[a{index}]")
            options += ["-map", f"[a{index}]", f"-c:a:{index}", codec, f"-b:a:{index}", bitrate]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        # Chapter marks would keep their old times, so drop them.
        ffmpeg("-i", media.source, "-filter_complex", ";".join(graph), *options, "-map_chapters", "-1", "-movflags", "+faststart", partial)
    report(target)
    tracks = [media.video] if args.mute else [media.video, *media.audio]
    check_length(target, (media.length(tracks) or 0) / args.speed, slack=max(0.2, 1.5 / args.speed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("speed", type=number(0.1, 100), help="2 is twice as fast, 0.5 is half speed")
    add_file_arguments(parser)
    parser.add_argument("--mute", action="store_true", help="drop the sound, such as for a time-lapse")
    run_each(parser.parse_args(), change, label=r"-[\d.]+x")


if __name__ == "__main__":
    main()
