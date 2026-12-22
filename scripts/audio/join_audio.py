#!/usr/bin/env python3
"""Join audio files, one after the other or all at the same time."""
import argparse
from pathlib import Path

from audio_common import as_stereo, open_audio
from video_common import (FILL_GAPS, VideoError, add_output_arguments, audio_codec, check_length, choose_output, ffmpeg,
                          has_filter, number, report, require_type, run, safe_output)

TYPES = (".mp3", ".m4a", ".opus", ".ogg", ".flac", ".wav")


def after_each_other(lengths, overlap):
    """Return the filter graph that turns [s0], [s1] and so on into [out], and how long the result is."""
    count = len(lengths)
    if not overlap:
        return "".join(f"[s{index}]" for index in range(count)) + f"concat=n={count}:v=0:a=1[out]", sum(lengths)
    # In ffmpeg 4.2, a short blend loses the whole first file or crashes when the sound arrives in big pieces.
    # afifo cures that. Newer versions don't need it, and the newest ones don't have it.
    wait = "afifo" if has_filter("afifo") else "anull"
    graph, last = [f"[s{index}]{wait}[w{index}]" for index in range(count)], "w0"
    for index in range(1, count):
        graph.append(f"[{last}]{wait}[p{index}];[p{index}][w{index}]acrossfade=d={overlap:.3f}:c1=tri:c2=tri[j{index}]")
        last = f"j{index}"
    return ";".join(graph) + f";[{last}]anull[out]", sum(lengths) - overlap * (count - 1)


def join(args):
    """Save all the recordings as one."""
    if len(args.inputs) < 2:
        raise VideoError("give at least two files")
    found = []
    for path in args.inputs:
        try:
            found.append(open_audio(path))
            found[-1].need_duration()
        except VideoError as error:
            raise VideoError(f"{path}: {error}") from None
    lengths = [media.duration for media in found]
    if 0 < args.crossfade < 0.01:
        raise VideoError("--crossfade must be 0, or at least 0.01 seconds")
    if args.crossfade and min(lengths[1:-1], default=99999) < args.crossfade * 2 or min(lengths) < args.crossfade:
        raise VideoError("--crossfade is too long for the shortest file")
    kind = args.inputs[0].suffix.lower()
    target = choose_output(args.inputs[0], args.output, "-mixed" if args.together else "-joined", kind if kind in TYPES else ".mp3")
    require_type(target, *TYPES)
    channels = 2 if any(media.audio[0].get("channels", 2) > 1 for media in found) else 1
    graph = [f"[{index}:a:0]{FILL_GAPS},{as_stereo(media.audio[0]) if channels == 2 else 'anull'},"
             f"aformat=sample_fmts=fltp:sample_rates=48000[s{index}]" for index, media in enumerate(found)]
    if args.together:
        # amix makes each file softer. The volume undoes that, and the limiter catches what gets too loud.
        graph.append("".join(f"[s{index}]" for index in range(len(found)))
                     + f"amix=inputs={len(found)}:dropout_transition=99999,volume={len(found)},alimiter=limit=0.95[out]")
        length = max(lengths)
    else:
        joined, length = after_each_other(lengths, args.crossfade)
        graph.append(joined)
    codec, bitrate = audio_codec(target.suffix, channels)
    sources = [value for media in found for value in ("-i", media.source)]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg(*sources, "-filter_complex", ";".join(graph), "-map", "[out]", "-map_metadata", "-1", "-map_chapters", "-1",
               "-c:a", codec, *(["-b:a", bitrate] if bitrate else []), partial)
    report(target, f", {len(found)} files, {length:.0f} s")
    check_length(target, length)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, metavar="file", help="audio files, in their order")
    add_output_arguments(parser)
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--crossfade", type=number(0, 60), default=0, metavar="SECONDS",
                     help="blend each file into the next one (default: 0)")
    how.add_argument("--together", action="store_true", help="play them all at the same time, such as a voice and music")
    args = parser.parse_args()
    run(lambda: join(args))


if __name__ == "__main__":
    main()
