#!/usr/bin/env python3
"""Split long recordings and audiobooks into parts. Cuts fall in pauses, not in the middle of a word."""
import argparse
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

from audio_common import find_pauses, open_audio, pause_level
from video_common import (WRITTEN, VideoError, add_file_arguments, check_length, clock, ffmpeg, note, number, report,
                          run_each, tell, timestamp)

COPY = {".mp3", ".m4a", ".m4b", ".opus", ".ogg"}  # these are cut without losing quality
ENCODE = {".flac": "flac", ".wav": None}  # lossless, so encoding again does no harm. None copies the samples.


def read_chapters(media):
    """Return (start in seconds, title) for each chapter in the file."""
    result = subprocess.run(["ffprobe", "-v", "error", "-show_chapters", "-of", "json", media.source],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    chapters = json.loads(result.stdout.decode("utf-8", "replace") or "{}").get("chapters", [])
    return [(float(chapter["start_time"]), chapter.get("tags", {}).get("title", "")) for chapter in chapters]


def nearest_pause(pauses, moment, reach):
    """Return the middle of the longest pause within reach seconds of moment, or None."""
    near = [(end - start, (start + end) / 2) for start, end in pauses
            if end < math.inf and abs((start + end) / 2 - moment) <= reach]
    return max(near)[1] if near else None


def plan_times(media, duration, length):
    """Return the times to cut at, about length seconds apart. A short leftover stays with the last part."""
    count = int(duration / length)
    if duration - count * length >= length / 4:
        count += 1
    if count < 2:
        return []
    note("Looking for pauses...")
    level = pause_level(media)
    pauses = find_pauses(media, level, 0.3) if level is not None else []
    times = []
    for index in range(1, count):
        moment = index * length
        found = nearest_pause(pauses, moment, min(60, length / 5))
        if found is None:
            note(f"Note: no pause near {clock(moment)}, so the cut there may be in the middle of a word.")
        times.append(moment if found is None else found)
    return times


def file_name(title):
    """Make a chapter title safe to use in a file name on any system."""
    text = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', " ", title)
    # File names can have 255 bytes, and the rest of the name needs some.
    text = " ".join(text.split()).encode("utf-8", "ignore")[:120].decode("utf-8", "ignore")
    return text.strip(" .")


def split(path, args):
    """Split one file. All the parts are finished before any of them gets its real name."""
    media = open_audio(path)
    duration = media.need_duration()
    kind = media.path.suffix.lower()
    if kind not in COPY and kind not in ENCODE:
        raise VideoError(f"can't split {kind or 'this type of'} files; convert it with extract_audio.py first")
    if args.parts and duration / args.parts < 1:
        raise VideoError(f"{args.parts} parts would be shorter than a second each; use fewer")
    titles = []
    if args.chapters:
        chapters = read_chapters(media)
        if len(chapters) < 2:
            raise VideoError("this file has no chapters; use --every or --parts")
        # Anything before the first chapter goes with it.
        times, titles = [start for start, _ in chapters[1:]], [title for _, title in chapters]
    else:
        times = plan_times(media, duration, args.every or duration / args.parts)
    if not times:
        note(f"{path}: already short enough; nothing saved.")
        return
    folder = args.output or media.path.with_name(media.path.stem + "-parts")
    if os.path.lexists(folder) and not folder.is_dir():
        raise VideoError(f"{folder} is a file; choose another folder with -o")
    digits = max(2, len(str(len(times) + 1)))
    names = []
    for index in range(len(times) + 1):
        title = file_name(titles[index]) if titles else ""
        names.append(f"{media.path.stem}-{index + 1:0{digits}}{' ' + title if title else ''}{kind}")
    for target in (folder / name for name in names):
        if target.exists() and any(target.samefile(source) for source in args.inputs if source.exists()):
            raise VideoError("a part would replace the original; choose another folder with -o")
        if target.exists() and any(target.samefile(done) for done in WRITTEN if done.exists()):
            raise VideoError(f"{target} was just made from another input; split this one separately with -o")
        if os.path.lexists(target) and not args.overwrite:
            raise VideoError(f"{target} already exists (add --overwrite to replace it)")
    folder.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=".partial-", dir=str(folder)) as temporary:
            # An absolute path, because ffmpeg takes a relative one with a colon for a web address.
            write_parts(media, times, titles, names, Path(temporary).absolute(), kind)
            # Another run can have made them in the meantime, such as one from the web app.
            for target in (folder / name for name in names):
                if os.path.lexists(target) and not args.overwrite:
                    raise VideoError(f"{target} was made by something else in the meantime (add --overwrite to replace it)")
            for name in names:
                os.replace(Path(temporary, name), folder / name)
                WRITTEN.append((folder / name).absolute())
                tell((folder / name).absolute())
    finally:
        if not any(folder.iterdir()):
            folder.rmdir()
    for name in names:
        report(folder / name)
    for name, start, end in zip(names, [0, *times], [*times, duration]):
        check_length(folder / name, end - start, slack=2)


def write_parts(media, times, titles, names, folder, kind):
    """Cut the sound at times into files called names in folder, numbered and titled for music players."""
    # One pass cuts everything exactly. Starting each part with a seek can miss by seconds in MP3 files.
    # Matroska can hold any of these kinds of sound.
    ffmpeg("-i", media.source, "-map", "0:a:0", "-c", "copy", "-f", "segment", "-segment_format", "matroska",
           "-segment_times", ",".join(f"{moment:.3f}" for moment in times), "-reset_timestamps", 1,
           str(folder).replace("%", "%%") + "/%05d.mka")  # a % in a folder's name must not count as a pattern
    if len(list(folder.glob("*.mka"))) != len(names):
        raise VideoError("ffmpeg could not cut this file; it may be damaged")
    for index, name in enumerate(names):
        piece = folder / f"{index:05}.mka"
        tags = ["-metadata", f"track={index + 1}/{len(names)}"]
        if titles and titles[index]:
            tags += ["-metadata", f"title={titles[index]}"]
        ffmpeg("-i", piece, "-i", media.source, "-map", "0:a", "-c:a", ENCODE.get(kind) or "copy",
               "-map_metadata", 1, "-map_chapters", -1, *tags, folder / name)
        piece.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--every", type=timestamp, metavar="TIME", help="length of each part, such as 30:00")
    how.add_argument("--parts", type=number(2, 999, int), metavar="N", help="split into this many parts")
    how.add_argument("--chapters", action="store_true", help="one part per chapter, for audiobooks and podcasts")
    args = parser.parse_args()
    if args.every is not None and args.every < 5:
        parser.error("--every must be at least 5 seconds")
    run_each(args, split)


if __name__ == "__main__":
    main()
