#!/usr/bin/env python3
"""Even out loud and quiet sound in videos. The picture is copied untouched."""
import argparse
import json
import math
import re
import subprocess

from video_common import (FILL_GAPS, MP4_TYPES, Media, VideoError, add_file_arguments, audio_codec, check_length,
                          choose_output, ffmpeg, note, number, report, run_each, safe_output, subtitle_options,
                          track_names)

# Compressor settings. Sound is first brought to REFERENCE, so the thresholds suit any recording.
REFERENCE = -20
STRENGTH = {
    "light": "acompressor=threshold=-22dB:ratio=2:attack=20:release=300:knee=6",
    "medium": "acompressor=threshold=-28dB:ratio=3:attack=15:release=300:knee=6",
    "strong": "acompressor=threshold=-34dB:ratio=6:attack=8:release=250:knee=6",
}
COVER_ART = (*MP4_TYPES, ".mp3", ".m4a", ".flac")  # types that ffmpeg can copy a cover picture into
# Types that can be written as they are. Others become .mkv.
KEEP = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus"}


def measure(media, track, filters):
    """Return ffmpeg's loudness figures for one audio track, or None if it is silent or too short to measure."""
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-i", media.source, "-map", f"0:a:{track}",
         "-af", f"{filters}loudnorm=print_format=json", "-f", "null", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    text = result.stderr.decode("utf-8", "replace")
    found = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", text)
    if result.returncode or not found:
        raise VideoError("ffmpeg could not measure the sound")
    figures = {key: float(value) for key, value in json.loads(found[-1]).items() if key != "normalization_type"}
    needed = ("input_i", "input_tp", "input_lra", "input_thresh")
    return figures if all(math.isfinite(figures[key]) for key in needed) and figures["input_i"] > -70 else None


def layout(track):
    """The speaker layout to write, in a form ffmpeg accepts."""
    channels = track.get("channels", 2)
    usual = {1: "mono", 2: "stereo", 6: "5.1", 8: "7.1"}
    return usual.get(channels) or track.get("channel_layout") or f"{channels}c"


def level(path, args):
    """Save a copy of one file with every audio track leveled.

    Each track is measured, compressed, measured again, and then set to the final loudness.
    """
    media = Media(path)
    media.need_audio()
    extension = media.path.suffix.lower()
    target = choose_output(path, args.output, "-leveled", extension if extension in KEEP else ".mkv")
    kind = target.suffix.lower()
    if kind not in KEEP:
        raise VideoError(f"can't write {kind} files; use .mp4 or .mkv")
    with safe_output(target, args.inputs, args.overwrite) as partial:
        graph, options, summary = [], track_names(media.audio), []
        for index, track in enumerate(media.audio):
            note(f"Measuring audio track {index + 1} of {len(media.audio)}...")
            filters = f"{FILL_GAPS},"
            before = measure(media, index, filters)
            if before:
                filters += f"volume={REFERENCE - before['input_i']:.2f}dB,{STRENGTH[args.strength]},"
            after = before and measure(media, index, filters)
            if not after:
                options += ["-map", f"0:a:{index}"]
                note(f"Audio track {index + 1} is silent or shorter than 0.4 seconds, so it is left alone.")
                continue
            # A range target at or above the measured one keeps loudnorm to a plain volume change.
            spread = min(20, max(11, math.ceil(after["input_lra"])))
            filters += (f"loudnorm=I={args.loudness:g}:TP=-1.5:LRA={spread}:linear=true"
                        f":measured_I={after['input_i']}:measured_TP={after['input_tp']}"
                        f":measured_LRA={after['input_lra']}:measured_thresh={after['input_thresh']}"
                        # loudnorm can raise the rate to 192 kHz. Naming the layout avoids a crash in ffmpeg 4.2.
                        f",aresample=48000,aformat=channel_layouts={layout(track)}")
            graph.append(f"[0:a:{index}]{filters}[a{index}]")
            codec, bitrate = audio_codec(kind, track.get("channels", 2))
            options += ["-map", f"[a{index}]", f"-c:a:{index}", codec]
            options += [f"-b:a:{index}", bitrate] if bitrate else []
            summary.append(f"loudness range {before['input_lra']:.1f} to {after['input_lra']:.1f} LU")
        extras = subtitle_options(media, kind) + (["-map", "0:t?"] if kind == ".mkv" else [])
        if kind in MP4_TYPES:
            extras += ["-movflags", "+faststart"]
        if graph:
            graph = ["-filter_complex", ";".join(graph)]
        ffmpeg("-i", media.source, *graph, "-map", "0:v?" if kind in COVER_ART else "0:V?", "-c", "copy", *options, *extras, partial)
    report(target, "".join(f", {text}" for text in summary))
    check_length(target, media.length(media.audio + ([media.video] if media.video else [])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--strength", choices=list(STRENGTH), default="medium",
                        help="strong suits late-night listening (default: medium)")
    parser.add_argument("--loudness", type=number(-40, -8), default=-16, metavar="LUFS",
                        help="overall volume; higher is louder (default: -16, broadcast TV is about -23)")
    run_each(parser.parse_args(), level, label="-leveled")


if __name__ == "__main__":
    main()
