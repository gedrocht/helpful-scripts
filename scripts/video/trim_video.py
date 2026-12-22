#!/usr/bin/env python3
"""Keep one part of a video, or remove parts from it."""
import argparse
from pathlib import Path

from video_common import (FILL_GAPS, MP4_TYPES, Media, VideoError, add_output_arguments, audio_codec, audio_options,
                          check_length, choose_output, clock, ffmpeg, h264, note, report, require_type, run, safe_output, subtitle_options,
                          timestamp, track_names)


def span(text):
    """Argparse type for a part of a video, such as 1:00-1:30. Returns its start and end in seconds."""
    start, dash, end = text.partition("-")
    if not dash:
        raise argparse.ArgumentTypeError(f"not two times with a - between them: {text} (use 1:00-1:30)")
    part = timestamp(start.strip()), timestamp(end.strip())
    if part[1] <= part[0]:
        raise argparse.ArgumentTypeError(f"the second time must be after the first: {text}")
    return part


def kept_parts(start, end, removed):
    """Return the parts from start to end that are left without the removed ones, each as (start, end)."""
    parts = []
    for first, last in sorted(removed):
        # Less than a twentieth of a second can be shorter than one frame.
        if min(first, end) - start > 0.05:
            parts.append((start, min(first, end)))
        start = max(start, last)
    if end - start > 0.05:
        parts.append((start, end))
    return parts


def remove(media, target, start, end, args):
    """Save the video from start to end without the parts from --remove. It is encoded again."""
    require_type(target, ".mp4", ".mkv", ".mov")
    if all(first >= end or last <= start for first, last in args.remove):
        raise VideoError(f"--remove has nothing to do: the video is only {clock(end)} long" if start == 0 else
                         "--remove has nothing to do between --start and --end")
    parts = kept_parts(start, end, args.remove)
    if not parts:
        raise VideoError("--remove leaves nothing of the video")
    media.warn_if_hdr()
    media.warn_if_subtitles()
    count, tracks = len(parts), len(media.audio)
    # Each track is split into one copy for each part, and the parts are put behind each other.
    graph = [f"[0:V:0]scale=trunc(iw/2)*2:trunc(ih/2)*2,split={count}" + "".join(f"[v{n}]" for n in range(count))]
    graph += [f"[0:a:{track}]{FILL_GAPS},asplit={count}" + "".join(f"[a{track}_{n}]" for n in range(count))
              for track in range(tracks)]
    order = ""
    for n, (first, last) in enumerate(parts):
        times = f"start={first:.3f}:end={last:.3f}"
        # Counted from the start of the part and not from its first picture, which can come later than the sound.
        graph.append(f"[v{n}]trim={times},setpts=PTS-{first:.3f}/TB[vp{n}]")
        graph += [f"[a{track}_{n}]atrim={times},asetpts=PTS-{first:.3f}/TB[ap{track}_{n}]" for track in range(tracks)]
        order += f"[vp{n}]" + "".join(f"[ap{track}_{n}]" for track in range(tracks))
    outputs = "".join(f"[a{track}]" for track in range(tracks))
    graph.append(f"{order}concat=n={count}:v=1:a={tracks}[v]{outputs}")
    maps = [value for track in range(tracks) for value in ("-map", f"[a{track}]")]
    with safe_output(target, [args.input], args.overwrite) as partial:
        ffmpeg("-i", media.source, "-filter_complex", ";".join(graph), "-map", "[v]", *maps, *h264(18),
               *audio_options(media.audio, target.suffix), *track_names(media.audio), "-map_chapters", "-1",
               "-movflags", "+faststart", partial)
    length = sum(last - first for first, last in parts)
    report(target, f", {clock(length)} long, {count} part(s) kept")
    check_length(target, length)


def trim(args):
    """Save the part between --start and --end, copied as it is or encoded again with --exact."""
    media = Media(args.input)
    media.need_video()
    duration = media.need_duration()
    end = duration if args.end is None else min(args.end, duration)
    if args.start >= duration:
        raise VideoError(f"--start is past the end of the video ({clock(duration)})")
    if end <= args.start:
        raise VideoError("--end must be after --start")
    target = choose_output(args.input, args.output, "-trimmed", ".mp4" if args.exact or args.remove else media.path.suffix)
    if args.remove:
        remove(media, target, args.start, end, args)
        return
    options = ["-map", "0:V:0", "-map", "0:a?"]
    if args.exact:
        require_type(target, ".mp4", ".mkv", ".mov")
        media.warn_if_hdr()
        media.warn_if_subtitles()
        options += ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", *h264(18)]
        for index, track in enumerate(media.audio):
            codec, bitrate = audio_codec(target.suffix, track.get("channels", 2))
            options += [f"-c:a:{index}", codec, f"-b:a:{index}", bitrate]
    else:
        options += ["-c", "copy", *subtitle_options(media, target.suffix.lower()), "-avoid_negative_ts", "make_zero"]
    if target.suffix.lower() in MP4_TYPES:
        options += ["-movflags", "+faststart"]
    with safe_output(target, [args.input], args.overwrite) as partial:
        ffmpeg("-ss", args.start, "-i", media.source, "-t", end - args.start, *options,
               "-map_chapters", "-1", partial)
        if not Media(partial).video:
            raise VideoError("there is no picture in that part of the video")
    report(target, f", {clock(args.start)} to {clock(end)}")
    tracks = media.length([media.video, *media.audio])
    check_length(target, min(end, tracks or end) - args.start)
    extra = (Media(target).duration or 0) - (end - args.start)
    if not args.exact and extra > 0.5:
        note(f"Note: it begins about {extra:.1f} seconds early. Add --exact to start on the exact frame.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, metavar="file")
    add_output_arguments(parser)
    parser.add_argument("--start", type=timestamp, default=0, help="where to begin, such as 1:30")
    parser.add_argument("--end", type=timestamp, help="where to stop, such as 2:45")
    parser.add_argument("--remove", type=span, action="append", default=[], metavar="START-END",
                        help="a part to leave out, such as 1:00-1:30. It is cut at the exact frame, and the video is "
                             "encoded again; can be repeated")
    parser.add_argument("--exact", action="store_true",
                        help="cut at the exact frame. Slower, because it encodes again. Without it, the cut is "
                             "instant and lossless but can begin a few seconds early")
    args = parser.parse_args()
    if not args.start and args.end is None and not args.remove:
        parser.error("give --start, --end or both, or --remove")
    run(lambda: trim(args))


if __name__ == "__main__":
    main()
