#!/usr/bin/env python3
"""Reduce background noise, rumble and hum in recordings. Works on audio files and videos."""
import argparse
import re
import subprocess

import audio_common  # noqa: F401  (makes the video helpers importable)
from level_audio import COVER_ART, KEEP, layout
from video_common import (FILL_GAPS, MP4_TYPES, Media, VideoError, add_file_arguments, audio_codec, check_length,
                          choose_output, ffmpeg, note, number, report, run_each, safe_output, subtitle_options,
                          track_names)

STRENGTH = {"light": 8, "medium": 14, "strong": 24}  # how many dB quieter the noise gets, at most


def noise_level(media, track, filters):
    """Return the level in dB of the steady noise in one audio track, or None if it is silent.

    That is how loud the quietest half seconds are, because between words only the noise is left.
    """
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-loglevel", "error", "-i", media.source,
         "-map", f"0:a:{track}", "-af", f"{filters},aresample=48000,asetnsamples=n=24000:p=0,"
         "astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    if result.returncode:
        raise VideoError("ffmpeg could not measure the sound")
    levels = [float(value) for value in re.findall(r"RMS_level=(-?[\d.]+)", result.stdout.decode())]
    levels = sorted(level for level in levels if level > -90)  # lower is digital silence, not a room's noise
    if not levels:
        return None
    # Without any pauses, as in music, the quietest moments are not noise. So stay well below the loud ones.
    return min(levels[len(levels) // 20], levels[len(levels) * 9 // 10] - 20)


def tone_filters(args):
    """Return the ffmpeg filters that remove rumble and hum."""
    filters = [FILL_GAPS]
    if args.low_cut:
        filters.append(f"highpass=f={args.low_cut:g}")
    if args.hum:
        # Hum also sounds at multiples of the mains frequency.
        filters += [f"bandreject=f={args.hum * step}:width_type=q:width=20" for step in (1, 2, 3, 4)]
    return ",".join(filters)


def noise_filter(level, reduction):
    """Return the ffmpeg filter that makes steady noise at level dB quieter by up to reduction dB."""
    # The filter's own noise tracking (tn=1) works in ffmpeg 4.2 but hardly does anything in 6.1, so tell it the
    # level. 8 dB more than measured gave the best results in both. It accepts -80 to -20.
    # It swallows the last 25 ms, so give it a bit of silence to swallow instead.
    return f"apad=pad_dur=0.05,afftdn=nr={reduction}:nf={min(-20, max(-80, level + 8)):.1f}"


def clean(path, args):
    """Save a copy of one file with less noise. Pictures and subtitles are copied untouched."""
    media = Media(path)
    media.need_audio()
    extension = media.path.suffix.lower()
    target = choose_output(path, args.output, "-clean", extension if extension in KEEP else ".mkv")
    kind = target.suffix.lower()
    if kind not in KEEP:
        raise VideoError(f"can't write {kind} files; use .mp4 or .mkv")
    graph, options = [], track_names(media.audio)
    for index, track in enumerate(media.audio):
        note(f"Measuring audio track {index + 1} of {len(media.audio)}...")
        filters = tone_filters(args)
        level = noise_level(media, index, filters)
        if level is not None:
            filters += "," + noise_filter(level, STRENGTH[args.strength])
        graph.append(f"[0:a:{index}]{filters},aformat=channel_layouts={layout(track)}[a{index}]")
        codec, bitrate = audio_codec(kind, track.get("channels", 2))
        options += ["-map", f"[a{index}]", f"-c:a:{index}", codec]
        options += [f"-b:a:{index}", bitrate] if bitrate else []
    options += subtitle_options(media, kind) + (["-map", "0:t?"] if kind == ".mkv" else [])
    if kind in MP4_TYPES:
        options += ["-movflags", "+faststart"]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg("-i", media.source, "-filter_complex", ";".join(graph),
               "-map", "0:v?" if kind in COVER_ART else "0:V?", "-c", "copy", *options, partial)
    report(target)
    check_length(target, media.length(media.audio + ([media.video] if media.video else [])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--strength", choices=list(STRENGTH), default="medium",
                        help="strong removes more, but voices can sound watery (default: medium)")
    parser.add_argument("--hum", type=int, choices=[50, 60],
                        help="also remove mains hum: 60 in North America, 50 in most other places")
    parser.add_argument("--low-cut", type=number(0, 500), default=80, metavar="HZ",
                        help="remove rumble below this pitch; 0 keeps it, for music (default: 80)")
    run_each(parser.parse_args(), clean, label="-clean")


if __name__ == "__main__":
    main()
