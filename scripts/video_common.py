"""Shared helpers for the video scripts. Not meant to be run by itself."""
import argparse
import contextlib
import json
import math
import os
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


class VideoError(Exception):
    """A problem worth explaining to the user in one line."""


def require(tool, package=None):
    if not shutil.which(tool):
        raise VideoError(f"{tool} is not installed. On Ubuntu: sudo apt install {package or tool}")


def number(low, high, kind=float):
    """Return an argparse type for a number from low to high."""
    def parse(text):
        try:
            value = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not a valid number: {text}") from None
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be from {low} to {high}")
        return value
    return parse


def timestamp(text):
    """Turn 90, 1:30 or 0:01:30.5 into seconds."""
    try:
        parts = [float(part) for part in text.split(":")]
    except ValueError:
        parts = []
    if (not 1 <= len(parts) <= 3 or any(not math.isfinite(p) or p < 0 for p in parts)
            or any(p >= 60 for p in parts[1:])):
        raise argparse.ArgumentTypeError(f"not a time: {text} (use 90, 1:30 or 0:01:30)")
    seconds = 0.0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds


def clock(seconds):
    whole = int(seconds)
    return f"{whole // 3600}:{whole // 60 % 60:02}:{whole % 60:02}"


def add_file_arguments(parser):
    parser.add_argument("inputs", nargs="+", type=Path, metavar="file", help="one or more files")
    add_output_arguments(parser)


def add_output_arguments(parser):
    parser.add_argument("-o", "--output", type=Path,
                        help="output file, or an existing folder to put it in (default: beside the original)")
    parser.add_argument("--overwrite", action="store_true",
                        help="replace the output file if it exists (never the original)")


class Media:
    """What ffprobe says about a file."""

    def __init__(self, path):
        self.path = Path(path)
        if not self.path.is_file():
            raise VideoError(f"file not found: {path}")
        require("ffmpeg")
        require("ffprobe", "ffmpeg")
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", self.source],
            stdin=subprocess.DEVNULL, capture_output=True)
        if result.returncode:
            raise VideoError("ffmpeg can't read this file")
        data = json.loads(result.stdout.decode("utf-8", "replace"))
        streams = data.get("streams", [])
        self.audio = [s for s in streams if s.get("codec_type") == "audio"]
        self.subtitles = [s for s in streams if s.get("codec_type") == "subtitle"]
        # Cover art is stored as a video stream, so leave it out.
        self.video = next((s for s in streams if s.get("codec_type") == "video"
                           and not s.get("disposition", {}).get("attached_pic")), None)
        try:
            self.duration = float(data["format"]["duration"])
        except (KeyError, ValueError):
            self.duration = None

    @property
    def source(self):
        # An absolute path can't be mistaken for an option or a URL.
        return str(self.path.absolute())

    def need_video(self):
        if not self.video:
            raise VideoError("there is no video in this file")

    def need_audio(self):
        if not self.audio:
            raise VideoError("there is no audio in this file")

    def need_duration(self):
        if not self.duration or self.duration <= 0:
            raise VideoError("the length of this file is unknown")
        return self.duration

    def fps(self):
        for key in ("avg_frame_rate", "r_frame_rate"):
            try:
                rate = Fraction(self.video.get(key, "0"))
            except (ValueError, ZeroDivisionError):
                continue
            if 1 <= rate <= 240:
                return rate
        return Fraction(30)

    def display_size(self):
        """Width and height as shown, after rotation and pixel shape."""
        width, height = self.video["width"], self.video["height"]
        try:
            shape = Fraction(self.video.get("sample_aspect_ratio", "1:1").replace(":", "/"))
        except (ValueError, ZeroDivisionError):
            shape = Fraction(1)
        if shape > 0:
            width = round(width * shape)
        rotation = self.video.get("tags", {}).get("rotate", 0)
        for item in self.video.get("side_data_list", []):
            rotation = item.get("rotation", rotation)
        if round(float(rotation)) % 180:
            width, height = height, width
        return width, height

    def warn_if_hdr(self):
        if self.video.get("color_transfer") in HDR_TRANSFERS:
            note("Note: this is an HDR video. The result is standard range, so colors may look washed out.")

    def warn_if_subtitles(self):
        if self.subtitles:
            note("Note: subtitles are not carried over.")


def note(text):
    print(text, file=sys.stderr, flush=True)


def ffmpeg(*args):
    """Run ffmpeg. Shows progress only on a terminal, so cron logs stay clean."""
    # -nostdin stops ffmpeg from swallowing keystrokes or a shell loop's input.
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]
    if sys.stderr.isatty():
        command.append("-stats")
    if subprocess.run(command + [str(arg) for arg in args]).returncode:
        raise VideoError("ffmpeg failed (see the messages above)")


def choose_output(source, output, label, extension):
    """Pick the output path: -o as a file, -o as a folder, or beside the original."""
    source = Path(source)
    name = source.stem + label + extension
    if output is None:
        return source.with_name(name)
    if output.is_dir():
        return output / name
    if not output.suffix:
        raise VideoError(f"{output} is not an existing folder and has no file extension")
    return output


@contextlib.contextmanager
def safe_output(target, sources, overwrite):
    """Yield a temporary path that becomes target only if everything succeeds."""
    target = Path(target).absolute()
    if not target.parent.is_dir():
        raise VideoError(f"folder not found: {target.parent}")
    if target.exists():
        if any(target.samefile(source) for source in sources):
            raise VideoError("the output would replace the original; choose another name")
        if target.is_dir():
            raise VideoError(f"{target} is a folder")
        if not overwrite:
            raise VideoError(f"{target} already exists (add --overwrite to replace it)")
    partial = target.with_name(f".partial-{os.getpid()}{target.suffix}")
    try:
        yield partial
        if not partial.is_file() or not partial.stat().st_size:
            raise VideoError("ffmpeg produced nothing")
        os.replace(partial, target)
    finally:
        if partial.exists():
            partial.unlink()


def megabytes(path):
    return Path(path).stat().st_size / 1e6


def report(target, extra=""):
    print(f"{target} ({megabytes(target):.1f} MB{extra})", flush=True)


def audio_codec(extension, channels):
    """Encoder settings that suit the output file type."""
    kind = extension.lower()
    if kind == ".mp3":
        return ["libmp3lame", "192k"]
    if kind in (".webm", ".opus", ".ogg"):
        return ["libopus", f"{min(510, 64 * channels)}k"]
    if kind == ".flac":
        return ["flac", None]
    if kind == ".wav":
        return ["pcm_s16le", None]
    return ["aac", f"{min(384, max(128, 64 * channels))}k"]


def track_names(tracks):
    """Options that keep track languages and titles, which ffmpeg drops when a filter graph is used."""
    options = []
    for index, track in enumerate(tracks):
        for key in ("language", "title"):
            if track.get("tags", {}).get(key):
                options += [f"-metadata:s:a:{index}", f"{key}={track['tags'][key]}"]
    return options


def h264(crf=20, preset="medium"):
    """Settings for video that plays nearly everywhere."""
    return ["-c:v", "libx264", "-crf", crf, "-preset", preset, "-pix_fmt", "yuv420p"]


def require_type(target, *extensions):
    if Path(target).suffix.lower() not in extensions:
        raise VideoError(f"the output name must end in {' or '.join(extensions)}")


def allow_any_file_name():
    """Don't crash when printing a name that isn't valid text."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")


def run(action):
    """Run a script's action and turn known problems into a short message."""
    allow_any_file_name()
    try:
        action()
    except (VideoError, OSError) as error:
        sys.exit(f"Error: {error}")
    except KeyboardInterrupt:
        sys.exit("Stopped.")


def run_each(args, action):
    """Run action on every input. One bad file doesn't stop the rest."""
    allow_any_file_name()
    if args.output and len(args.inputs) > 1 and not args.output.is_dir():
        sys.exit("Error: with several files, --output must be an existing folder")
    failed = 0
    for path in args.inputs:
        try:
            action(path, args)
        except (VideoError, OSError) as error:
            note(f"Error: {path}: {error}")
            failed += 1
        except KeyboardInterrupt:
            sys.exit("Stopped.")
    if failed:
        sys.exit(1)
