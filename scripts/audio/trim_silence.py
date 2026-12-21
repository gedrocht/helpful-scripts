#!/usr/bin/env python3
"""Shorten long pauses in audio recordings, such as lectures, interviews and voice memos."""
import argparse
import math
import subprocess

from audio_common import find_pauses, open_audio, pause_level
from level_audio import COVER_ART, KEEP
from video_common import (FILL_GAPS, VideoError, add_file_arguments, audio_codec, check_length, choose_output, clock,
                          note, number, report, run_each, safe_output)


def plan_cuts(pauses, keep):
    """Return the (start, end) parts to remove, so that keep seconds are left of each longer pause.

    What is left is half from the start of the pause and half from its end, so words aren't clipped.
    """
    cuts = []
    for start, end in pauses:
        if end - start > keep:
            # At the very start and end of a recording there is only one word to protect.
            cuts.append((start + keep / 2 if start > 0 else 0.0, end - keep / 2 if end < math.inf else end))
    return cuts


def copy_without(source, sink, cuts, rate, frame):
    """Copy raw sound from source to sink without the cuts, which must be in order.

    rate is samples per second and frame is the size in bytes of one sample for all channels.
    Return how many bytes were read and written.
    """
    position = written = 0
    keeping = True
    for edge in [edge for cut in cuts for edge in cut] + [math.inf]:
        # Cut between whole frames, or the channels would swap.
        stop = math.inf if edge == math.inf else round(edge * rate) * frame
        while position < stop:
            block = source.read(int(min(1 << 20, stop - position)))
            if not block:
                return position, written
            position += len(block)
            if keeping:
                sink.write(block)
                written += len(block)
        keeping = not keeping
    return position, written


def shorten(media, cuts, kind, target):
    """Write the sound without the cuts to target. Return its old and new length in seconds."""
    track = media.audio[0]
    rate, channels = int(track["sample_rate"]), track["channels"]
    codec, bitrate = audio_codec(kind, channels)
    options = ["-c:a", codec] + (["-b:a", bitrate] if bitrate else [])
    if codec == "flac" and track.get("bits_per_raw_sample", "16") == "16":
        options += ["-sample_fmt", "s16"]  # otherwise CD-quality sound would be stored as 24-bit
    if kind in COVER_ART:
        options += ["-map", "1:v?", "-c:v", "copy"]
    base = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]
    raw = ["-f", "s32le", "-ar", str(rate), "-ac", str(channels)]
    # The sound goes through this script, because ffmpeg's own filters for this differ between versions.
    decoder = subprocess.Popen([*base, "-i", media.source, "-map", "0:a:0", "-af", FILL_GAPS, *raw, "pipe:1"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    encoder = subprocess.Popen([*base, *raw, "-i", "pipe:0", "-i", media.source, "-map", "0:a", *options,
                                "-map_metadata", "1", "-map_metadata:s:a:0", "1:s:a:0", "-map_chapters", "-1",
                                str(target)], stdin=subprocess.PIPE)
    try:
        before, after = copy_without(decoder.stdout, encoder.stdin, cuts, rate, 4 * channels)
        encoder.stdin.close()
    except BrokenPipeError:
        before = after = 0  # the encoder gave up, and its exit code says so below
    except BaseException:
        encoder.kill()
        raise
    finally:
        # Closing the pipe also ends the decoder if it is still running.
        decoder.stdout.close()
        failed = [process.wait() for process in (encoder, decoder)]
    if any(failed):
        raise VideoError("ffmpeg failed (see the messages above)")
    return before / rate / channels / 4, after / rate / channels / 4


def trim(path, args):
    """Save a copy of one recording with its long pauses shortened."""
    media = open_audio(path)
    if len(media.audio) > 1:
        note("Note: only the first audio track is used.")
    extension = media.path.suffix.lower()
    target = choose_output(path, args.output, "-trimmed", extension if extension in KEEP else ".m4a")
    kind = target.suffix.lower()
    if kind not in KEEP:
        raise VideoError(f"can't write {kind} files; use .mp3, .m4a, .opus, .flac or .wav")
    note("Looking for pauses...")
    level = pause_level(media) if args.threshold is None else args.threshold
    if level is None:
        raise VideoError("the whole recording is silent")
    # ffmpeg wants a minimum above zero, and shorter gaps are only the space between words.
    cuts = plan_cuts(find_pauses(media, level, max(args.pause, 0.1)), args.pause)
    if not cuts:
        note(f"{path}: no pauses longer than {args.pause:g} s; nothing saved.")
        return
    with safe_output(target, args.inputs, args.overwrite) as partial:
        before, after = shorten(media, cuts, kind, partial)
        if not after:
            raise VideoError("nothing would be left; try a lower --threshold, such as -60")
    report(target, f", {len(cuts)} pause{'s' if len(cuts) > 1 else ''} shortened, {clock(before)} to {clock(after)}")
    check_length(target, after)
    if media.duration and before < media.duration - max(1.5, media.duration * 0.02):
        raise VideoError(f"{target} was saved, but the original ends after {before:.1f} s instead of "
                         f"{media.duration:.1f} s. It may be damaged, so check the result before you rely on it")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--pause", type=number(0, 60), default=0.7, metavar="SECONDS",
                        help="longer pauses are cut down to this (default: 0.7)")
    parser.add_argument("--threshold", type=number(-90, -10), metavar="DB",
                        help="what counts as quiet, such as -45 (default: chosen to suit each recording)")
    run_each(parser.parse_args(), trim, label="-trimmed")


if __name__ == "__main__":
    main()
