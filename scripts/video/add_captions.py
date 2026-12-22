#!/usr/bin/env python3
"""Add captions to a video, from a subtitle file or as one text, always visible or to switch on in the player."""
import argparse
import re
import tempfile
from pathlib import Path

from video_common import (MP4_TYPES, Media, VideoError, add_output_arguments, check_length, choose_output, ffmpeg,
                          filter_value, has_filter, redraw, report, require_type, run, safe_output, timestamp)

SIZES = {"small": 14, "medium": 20, "large": 28}  # for a picture that counts as 288 high, which is how .srt files work
# Blue, green and red, because that is the order in subtitle files.
COLORS = {"white": "FFFFFF", "yellow": "00FFFF", "cyan": "FFFF00", "green": "00FF00", "black": "000000"}


def srt_time(seconds):
    """Turn seconds into the form of an .srt file, such as 00:01:30,500."""
    thousandths = round(seconds * 1000)
    return (f"{thousandths // 3_600_000:02}:{thousandths // 60_000 % 60:02}:{thousandths // 1000 % 60:02},"
            f"{thousandths % 1000:03}")


def one_caption(lines, start, end):
    """Return an .srt file that shows the same text from start to end."""
    # In parts of half an hour, because ffmpeg can't write a longer one to an MP4 file.
    parts = []
    while start < end:
        stop = min(end, start + 1800)
        parts.append(f"{len(parts) + 1}\n{srt_time(start)} --> {srt_time(stop)}\n{lines}\n")
        start = stop
    return "\n".join(parts)


def read_captions(path):
    """Return the text of a subtitle file. Raise VideoError if it isn't one."""
    if path.suffix.lower() not in (".srt", ".vtt", ".ass", ".ssa"):
        raise VideoError("the captions must be an .srt, .vtt, .ass or .ssa file")
    if not path.is_file():
        raise VideoError(f"file not found: {path}")
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16", "replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")  # older subtitles were often made on Windows
    if "-->" not in text and not re.search("^Dialogue:", text, re.M):
        raise VideoError(f"there are no captions in {path}")
    return re.sub("\r\n?", "\n", text)


def style(args):
    """Return the look of the captions, in the words of the subtitles filter."""
    if args.color == "black":
        outline = "FFFFFF"
    else:
        outline = "000000"
    values = {"Fontsize": SIZES[args.size], "PrimaryColour": f"&H{COLORS[args.color]}", "OutlineColour": f"&H{outline}",
              "Alignment": {"bottom": 2, "middle": 10, "top": 6}[args.position]}
    if args.box:
        values.update(BorderStyle=3, OutlineColour="&H60000000" if args.color != "black" else "&H60FFFFFF", Outline=2, Shadow=0)
    return ",".join(f"{name}={value}" for name, value in values.items())


def caption(args):
    """Save a copy of the video with captions."""
    media = Media(args.input)
    media.need_video()
    if args.captions:
        text, extension = read_captions(args.captions), args.captions.suffix.lower()
    else:
        end = args.end if args.end is not None else media.need_duration()
        if end <= args.start:
            raise VideoError("--end must be after --start")
        # An empty line would end the caption.
        lines = "\n".join(line.strip() for line in args.text.replace("\\n", "\n").splitlines() if line.strip())
        if not lines:
            raise VideoError("the text is empty")
        if "{" in lines:
            raise VideoError("captions can't show { and }, because subtitles use them for hidden commands. Use ( and )")
        text, extension = one_caption(lines, args.start, end), ".srt"
    sources = [args.input, *([args.captions] if args.captions else [])]
    kind = ".mp4"
    if args.switchable:  # a Matroska file can hold the picture and the sound of any other type
        kind = args.input.suffix.lower() if args.input.suffix.lower() in MP4_TYPES else ".mkv"
    target = choose_output(args.input, args.output, "-captions", kind)
    with tempfile.TemporaryDirectory() as folder:
        # A copy with a plain name and in UTF-8, which is all that ffmpeg understands without being told.
        file = Path(folder, f"captions{extension}")
        file.write_bytes(text.encode("utf-8"))
        if args.switchable:
            add_track(media, target, file, sources, args)
            return
        if not has_filter("subtitles"):
            raise VideoError("this ffmpeg was built without the subtitles filter. Add --switchable, or use another ffmpeg")
        graph = f"[in]subtitles=filename={filter_value(file.as_posix())}"
        # .ass files bring their own look.
        if extension in (".srt", ".vtt"):
            graph += f":force_style={filter_value(style(args))}"
        media.subtitles = []  # no warning about others, because captions are what this is about
        redraw(media, target, f"{graph}[out]", args, sources)


def add_track(media, target, file, sources, args):
    """Copy the video, and add the captions as a track that a player can show or hide."""
    require_type(target, *MP4_TYPES, ".mkv")
    codec = "mov_text" if target.suffix.lower() in MP4_TYPES else "ass" if file.suffix in (".ass", ".ssa") else "srt"
    options = ["-movflags", "+faststart"] if codec == "mov_text" else []
    if args.language:
        options += ["-metadata:s:s:0", f"language={args.language}"]
    with safe_output(target, sources, args.overwrite) as partial:
        ffmpeg("-i", media.source, "-i", file, "-map", "0:V:0", "-map", "0:a?", "-map", "1:s:0", "-c", "copy", "-c:s", codec,
               "-disposition:s:0", "default", *options, partial)
    report(target, ", captions can be switched on and off")
    check_length(target, media.length([media.video, *media.audio]))


def language(text):
    """Argparse type for a language code of three letters, such as eng."""
    if not re.fullmatch("[a-z]{3}", text):
        raise argparse.ArgumentTypeError(f"use the three letters of a language, such as eng, fre or ger: {text}")
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, metavar="file")
    add_output_arguments(parser)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--captions", type=Path, metavar="FILE", help="a subtitle file: .srt, .vtt, .ass or .ssa")
    what.add_argument("--text", help="one text to show; \\n starts a new line")
    parser.add_argument("--start", type=timestamp, default=0, help="with --text: when it appears, such as 0:05")
    parser.add_argument("--end", type=timestamp, help="with --text: when it disappears (default: the end)")
    parser.add_argument("--switchable", action="store_true",
                        help="add them as a track that the player can show or hide. Fast, and the picture isn't touched, "
                             "but many websites and phones ignore it")
    parser.add_argument("--language", type=language, help="with --switchable: such as eng, so that players can name it")
    parser.add_argument("--size", choices=list(SIZES), default="medium", help="of the letters (default: medium)")
    parser.add_argument("--position", choices=["bottom", "middle", "top"], default="bottom", help="default: bottom")
    parser.add_argument("--color", choices=list(COLORS), default="white", help="default: white")
    parser.add_argument("--box", action="store_true", help="put a dark box behind the letters, for restless pictures")
    args = parser.parse_args()
    run(lambda: caption(args))


if __name__ == "__main__":
    main()
