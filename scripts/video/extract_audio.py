#!/usr/bin/env python3
"""Save the sound of videos as audio files."""
import argparse

from video_common import (Media, VideoError, add_file_arguments, audio_codec, check_length, choose_output,
                          ffmpeg, number, report, require_type, run_each, safe_output)

# The file type that suits each codec when the sound is copied. Anything else goes into .mka, which takes them all.
ORIGINAL = {"aac": ".m4a", "alac": ".m4a", "mp3": ".mp3", "opus": ".opus", "vorbis": ".ogg", "flac": ".flac",
            "ac3": ".ac3", "eac3": ".eac3", "pcm_s16le": ".wav"}


def extract(path, args):
    """Save one audio track of a file."""
    media = Media(path)
    media.need_audio()
    if args.track > len(media.audio):
        raise VideoError(f"there is no audio track {args.track}; this file has {len(media.audio)}")
    track = media.audio[args.track - 1]
    channels = track.get("channels", 2)
    if args.format == "original":
        extension = ORIGINAL.get(track.get("codec_name"), ".mka")
        options = ["-c:a", "copy"]
    else:
        extension = "." + args.format
        if extension in (".mp3", ".opus"):
            channels = min(channels, 2)  # surround sound isn't reliable in these
        codec, bitrate = audio_codec(extension, channels)
        options = ["-c:a", codec, "-ac", channels] + (["-b:a", bitrate] if bitrate else [])
    target = choose_output(path, args.output, "", extension)
    require_type(target, extension)
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg("-i", media.source, "-map", f"0:a:{args.track - 1}", *options, "-map_chapters", "-1", partial)
    report(target)
    check_length(target, media.length([track]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--format", choices=["mp3", "m4a", "opus", "flac", "wav", "original"], default="mp3",
                        help="original copies the sound without quality loss (default: mp3)")
    parser.add_argument("--track", type=number(1, 99, int), default=1, help="which audio track (default: 1)")
    run_each(parser.parse_args(), extract)


if __name__ == "__main__":
    main()
