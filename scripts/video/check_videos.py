#!/usr/bin/env python3
"""Find damaged or cut-off videos by playing them through without showing them. Changes nothing."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from video_common import Media, VideoError, clock, note, run

VIDEOS = set("mp4 m4v mov mkv webm avi mpg mpeg ts m2ts mts wmv flv 3gp ogv vob".split())
TAIL = 10  # seconds that --quick plays, from the end
# ffmpeg says these about the timing of videos that play fine.
HARMLESS = re.compile(r"non[- ]monoton|Last message repeated|Queue input is backward in time", re.I)


def find_videos(paths):
    """Return the files in paths, and the videos in any folders. Raise VideoError if a path is missing."""
    found = []

    def warn(error):
        note(f"Skipped: {error}")

    for path in paths:
        if path.is_dir():
            for root, folders, names in os.walk(path, onerror=warn):
                folders[:] = sorted(name for name in folders if not name.startswith("."))
                found += [Path(root, name) for name in sorted(names) if not name.startswith(".")
                          and Path(name).suffix.lower().lstrip(".") in VIDEOS and Path(root, name).is_file()]
        elif path.exists():
            found.append(path)
        else:
            raise VideoError(f"file not found: {path}")
    return found


def find_damage(path, quick=False):
    """Return what is wrong with a video, or None if it plays to the end without errors."""
    try:
        media = Media(path)
        media.need_video()
    except VideoError as error:
        return str(error)
    # Subtitles can run on after the picture and sound, so the length of the whole file isn't used if there is another.
    expected = media.length([media.video, *media.audio])
    start = ["-ss", str(expected - TAIL)] if quick and expected and expected > TAIL else []
    # "progress" reports how far the sound and picture really went.
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-loglevel", "error", "-progress", "pipe:1", *start,
         "-i", media.source, "-map", "0:V:0", "-map", "0:a?",
         "-max_muxing_queue_size", "9999", "-f", "null", "-"],  # as in video_common.ffmpeg
        stdin=subprocess.DEVNULL, capture_output=True)
    problems = [line.strip() for line in result.stderr.decode("utf-8", "replace").splitlines()
                if line.strip() and not HARMLESS.search(line)]
    if problems and not start:  # starting in the middle causes messages of its own
        # Leave out the address in memory that ffmpeg starts lines with.
        first = re.sub(r"^\[([^\]]+?) @ \w+\]", r"\1:", problems[0])
        more = f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""
        return first + more
    if result.returncode:
        return "ffmpeg can't play this file"
    times = re.findall(r"^out_time=(\d+):(\d+):([\d.]+)", result.stdout.decode(), re.M)
    reached = 0.0
    if times:
        hours, minutes, seconds = times[-1]
        reached = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    if start:
        reached += expected - TAIL if reached else 0
    if expected and reached < expected - max(2, expected * 0.002):
        return f"stops at {clock(reached)}, but should last {clock(expected)}"
    return None if reached else "nothing plays"


def check(args):
    """Check every video and print the damaged ones. Exit with code 1 if there are any."""
    videos = find_videos(args.paths)
    if not videos:
        raise VideoError("no videos found")
    damaged = 0
    for index, path in enumerate(videos, 1):
        if sys.stderr.isatty():
            note(f"[{index}/{len(videos)}] {path}")
        problem = find_damage(path, args.quick)
        if problem:
            print(f"DAMAGED {path}: {problem}", flush=True)
            damaged += 1
        elif args.all:
            print(f"ok      {path}", flush=True)
    print(f"{len(videos)} video(s) checked, {damaged} damaged.")
    if damaged:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, metavar="path", help="videos, or folders to look through")
    parser.add_argument("--quick", action="store_true",
                        help=f"only play the last {TAIL} seconds; finds cut-off files, not damage in the middle")
    parser.add_argument("--all", action="store_true", help="also list the videos that are fine")
    args = parser.parse_args()
    run(lambda: check(args))


if __name__ == "__main__":
    main()
