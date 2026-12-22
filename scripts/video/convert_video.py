#!/usr/bin/env python3
"""Convert videos to another file type or codec, such as MP4, WebM, H.265, AV1 or ProRes."""
import argparse
import subprocess

from video_common import (FILL_GAPS, MP4_TYPES, Media, VideoError, add_file_arguments, audio_codec, check_length,
                          choose_output, ffmpeg, note, report, require, require_type, run_each, safe_output, subtitle_options,
                          track_names)

# Encoder options for each codec, and the options for each quality.
CODECS = {
    "h264": (["libx264", "-pix_fmt", "yuv420p"], {"high": ["-crf", 18], "medium": ["-crf", 21], "low": ["-crf", 27]}),
    "h265": (["libx265", "-pix_fmt", "yuv420p", "-x265-params", "log-level=error"],
             {"high": ["-crf", 20], "medium": ["-crf", 24], "low": ["-crf", 30]}),
    "vp9": (["libvpx-vp9", "-pix_fmt", "yuv420p", "-b:v", 0, "-row-mt", 1, "-cpu-used", 3],
            {"high": ["-crf", 24], "medium": ["-crf", 31], "low": ["-crf", 38]}),
    # ffmpeg 4.2 calls this encoder experimental, and refuses to use it without -strict.
    "av1": (["libaom-av1", "-strict", "experimental", "-pix_fmt", "yuv420p", "-b:v", 0, "-row-mt", 1, "-cpu-used", 6],
            {"high": ["-crf", 24], "medium": ["-crf", 32], "low": ["-crf", 42]}),
    "prores": (["prores_ks", "-pix_fmt", "yuv422p10le"],
               {"high": ["-profile:v", 3], "medium": ["-profile:v", 2], "low": ["-profile:v", 0]}),
    "dnxhr": (["dnxhd", "-pix_fmt", "yuv422p"], {"high": ["-profile:v", "dnxhr_hq"], "medium": ["-profile:v", "dnxhr_sq"],
                                                 "low": ["-profile:v", "dnxhr_lb"]}),
    "mpeg4": (["mpeg4", "-pix_fmt", "yuv420p"], {"high": ["-q:v", 2], "medium": ["-q:v", 4], "low": ["-q:v", 9]}),
    "ffv1": (["ffv1", "-level", 3], {"high": [], "medium": [], "low": []}),
}
# The video codecs that each file type can hold, the usual one first, and the sound that can be copied into it.
TYPES = {
    "mp4": (["h264", "h265", "av1", "vp9", "mpeg4"], {"aac", "mp3", "ac3", "eac3"}),
    "mkv": (list(CODECS), {"aac", "mp3", "ac3", "eac3", "opus", "vorbis", "flac", "dts", "truehd", "pcm_s16le"}),
    "webm": (["vp9", "av1"], {"opus", "vorbis"}),
    "mov": (["h264", "h265", "prores", "dnxhr", "mpeg4"], {"aac", "mp3", "alac", "ac3", "pcm_s16le"}),
    "avi": (["mpeg4", "h264", "ffv1"], {"mp3", "ac3", "pcm_s16le"}),
    "ts": (["h264", "h265"], {"aac", "mp3", "ac3"}),
}
PROBED = {"hevc": "h265", "dnxhd": "dnxhr"}  # what ffprobe calls some of them


def starts_late(media, track):
    """Tell whether an audio track starts after the picture."""
    try:
        return float(track["start_time"]) - float(media.video["start_time"]) > 0.05
    except (KeyError, ValueError):
        return False


def sound_options(media, kind):
    """Copy each audio track if the file type can hold it, and encode the others. Also choose the tracks."""
    maps, options, graph = [], [], []
    for index, track in enumerate(media.audio):
        copied = track.get("codec_name") in TYPES[kind][1]
        # Neither AVI nor uncompressed sound in MOV says when each sound is played. Gaps need real silence there, or
        # everything after them comes too early.
        plain = copied and track.get("codec_name") == "pcm_s16le" and kind in ("avi", "mov")
        if plain or kind == "avi" and (not copied or starts_late(media, track)):
            graph.append(f"[0:a:{index}]{FILL_GAPS}[a{index}]")
            maps += ["-map", f"[a{index}]"]
            copied = False
        else:
            maps += ["-map", f"0:a:{index}"]
        if copied or plain:
            options += [f"-c:a:{index}", "copy" if copied else "pcm_s16le"]
            continue
        channels = track.get("channels", 2)
        if kind in ("webm", "avi"):
            channels = min(channels, 2)  # surround sound isn't reliable in these
        codec, bitrate = audio_codec(".mp3" if kind == "avi" else f".{kind}", channels)
        options += [f"-c:a:{index}", codec, f"-b:a:{index}", bitrate, f"-ac:a:{index}", channels]
    if graph:
        return ["-filter_complex", ";".join(graph), *maps, *options, *track_names(media.audio)]
    return [*maps, *options]


def picture_options(media, kind, wanted, quality):
    """Return the codec of the result, and the options for it. The picture is copied if nothing has to change."""
    current = PROBED.get(media.video.get("codec_name"), media.video.get("codec_name"))
    # Only MP4 and MOV can say that the picture has to be turned, so for the others it is really turned.
    turned = media.rotation() and f".{kind}" not in MP4_TYPES
    if not wanted and current in TYPES[kind][0] and not turned:
        codec, options = current, ["-c:v", "copy"]
        if codec == "h264" and kind == "avi":
            options += ["-bsf:v", "h264_mp4toannexb"]  # the other types that hold H.264 do this by themselves
    else:
        codec = wanted or TYPES[kind][0][0]
        media.warn_if_hdr()
        encoder, levels = CODECS[codec]
        require_encoder(encoder[0])
        options = ["-c:v", *encoder, *levels[quality], "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    if codec == "h265" and f".{kind}" in MP4_TYPES:
        options += ["-tag:v", "hvc1"]  # Apple players need it
    return codec, options


def require_encoder(name):
    """Raise VideoError if this ffmpeg was built without an encoder."""
    require("ffmpeg")
    listed = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], stdin=subprocess.DEVNULL, capture_output=True)
    if f" {name} " not in listed.stdout.decode("utf-8", "replace"):
        raise VideoError(f"this ffmpeg was built without {name}. Choose another --codec")


def convert(path, args):
    """Save one video as another type or with another codec."""
    kind = args.to
    if args.output and args.output.suffix and not args.output.is_dir():
        kind = args.output.suffix[1:].lower()
        if kind not in TYPES or args.to and args.to != kind:
            raise VideoError(f"the output name must end in {f'.{args.to}' if args.to else ', '.join('.' + name for name in TYPES)}")
    kind = kind or next(name for name in ("mp4", "mov", "mkv") if not args.codec or args.codec in TYPES[name][0])
    if args.codec and args.codec not in TYPES[kind][0]:
        raise VideoError(f"{kind} files can't hold {args.codec}. Use {' or '.join(TYPES[kind][0])}, "
                         f"or --to {next(name for name in TYPES if args.codec in TYPES[name][0])}")
    media = Media(path)
    media.need_video()
    codec, options = picture_options(media, kind, args.codec, args.quality)
    if options[1] == "copy" and path.suffix.lower() == f".{kind}":
        raise VideoError(f"this is {kind} with {codec} already. Choose another --to or --codec")
    if codec in ("av1", "vp9") and options[1] != "copy":
        note(f"{codec.upper()} makes small files, but it takes long.")
    label = f"-{codec}" if path.suffix.lower() == f".{kind}" else ""
    target = choose_output(path, args.output, label, f".{kind}")
    require_type(target, f".{kind}")
    if f".{kind}" in MP4_TYPES:
        options += ["-movflags", "+faststart"]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg("-i", media.source, "-map", "0:V:0", *options, *sound_options(media, kind),
               *subtitle_options(media, f".{kind}"), partial)
    report(target, f", {codec}, picture {'copied without loss' if options[1] == 'copy' else 'encoded again'}")
    check_length(target, media.length([media.video, *media.audio]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--to", choices=list(TYPES), help="file type of the result (default: mp4, or what the codec needs)")
    parser.add_argument("--codec", choices=list(CODECS),
                        help="how the picture is stored (default: copied without loss if the file type allows it)")
    parser.add_argument("--quality", choices=["high", "medium", "low"], default="medium",
                        help="lower makes smaller files (default: medium)")
    args = parser.parse_args()
    if not args.to and not args.codec and not (args.output and args.output.suffix):
        parser.error("give --to, --codec or both")
    run_each(args, convert, label="-(?:" + "|".join(CODECS) + ")")


if __name__ == "__main__":
    main()
