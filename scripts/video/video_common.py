"""Shared helpers for the video scripts. Not meant to be run by itself."""
import argparse
import contextlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

# Fills gaps in the sound with silence. Without it, ffmpeg 4.2 closes the gaps and later sound comes too early.
FILL_GAPS = "aresample=async=1:first_pts=0"
# Types that can start playing before they are fully loaded, with -movflags +faststart.
MP4_TYPES = (".mp4", ".m4v", ".mov")
# Subtitles that can be converted to another kind. Others, such as those from DVDs, are pictures.
TEXT_SUBTITLES = {"subrip", "ass", "ssa", "webvtt", "mov_text", "text"}
# Exit codes of a program that touched memory that isn't its own: on Linux and Mac, and on Windows.
CRASHES = {-11, -7, -6, 0xC0000005, 0xC0000374}
WRITTEN = []  # results saved by this run
# How ffprobe names the brightness curves of HDR10 and HLG.
HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


class VideoError(Exception):
    """A problem worth explaining to the user in one line."""


class CrashError(VideoError):
    """ffmpeg itself crashed, instead of saying what is wrong."""


def require(tool, package=None):
    """Raise VideoError if a command isn't installed. Name the package if it is called something else."""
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
    """Turn seconds into text such as 0:01:30. Fractions are dropped."""
    whole = int(seconds)
    return f"{whole // 3600}:{whole // 60 % 60:02}:{whole % 60:02}"


def add_file_arguments(parser):
    """Add the input files, --output and --overwrite, which run_each expects."""
    parser.add_argument("inputs", nargs="+", type=Path, metavar="file", help="one or more files")
    add_output_arguments(parser)


def add_output_arguments(parser):
    """Add --output and --overwrite only, for scripts with their own kind of input."""
    parser.add_argument("-o", "--output", type=Path,
                        help="output file, or an existing folder to put it in (default: beside the original)")
    parser.add_argument("--overwrite", action="store_true",
                        help="replace the output file if it exists (never the original)")


class Media:
    """What ffprobe says about a file."""

    def __init__(self, path):
        """Read the file with ffprobe. Raise VideoError if it is missing or unreadable."""
        self.path = Path(path)
        if not self.path.is_file():
            raise VideoError(f"{path} is a folder" if self.path.is_dir() else f"file not found: {path}")
        if not os.access(self.source, os.R_OK):
            raise VideoError("you don't have permission to read this file")
        require("ffmpeg")
        require("ffprobe", "ffmpeg")
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", self.source],
            stdin=subprocess.DEVNULL, capture_output=True)
        if result.returncode:
            raise VideoError("ffmpeg can't read this file")
        data = json.loads(result.stdout.decode("utf-8", "replace"))
        # ffmpeg can play text files, as a video of the text.
        if data.get("format", {}).get("format_name") == "tty":
            raise VideoError("this is a text file")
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
        """The path to give to ffmpeg."""
        # An absolute path can't be mistaken for an option or a URL.
        return str(self.path.absolute())

    def need_video(self):
        """Raise VideoError if there is no picture."""
        if not self.video:
            raise VideoError("there is no video in this file")

    def need_audio(self):
        """Raise VideoError if there is no sound."""
        if not self.audio:
            raise VideoError("there is no audio in this file")

    def need_duration(self):
        """Return the length in seconds. Raise VideoError if the file doesn't say."""
        if not self.duration or self.duration <= 0:
            raise VideoError("the length of this file is unknown")
        return self.duration

    def length(self, tracks):
        """Seconds that the longest of these tracks should last, or None if the file doesn't say."""
        known = []
        for track in tracks:
            try:
                if "duration" in track:
                    known.append(float(track["duration"]))
                else:  # Matroska files note it as 00:01:30.5
                    hours, minutes, seconds = track["tags"]["DURATION"].split(":")
                    known.append(int(hours) * 3600 + int(minutes) * 60 + float(seconds))
            except (KeyError, ValueError):
                return self.duration
        return max(known, default=None)

    def fps(self):
        """Frames per second as an exact fraction. Falls back to 30 if the file gives no sensible value."""
        for key in ("avg_frame_rate", "r_frame_rate"):
            try:
                rate = Fraction(self.video.get(key, "0"))
            except (ValueError, ZeroDivisionError):
                continue
            if 1 <= rate <= 240:
                return rate
        return Fraction(30)

    def rotation(self):
        """Degrees that a player turns the picture by, because the file says so. Phones film sideways this way."""
        rotation = self.video.get("tags", {}).get("rotate", 0)
        for item in self.video.get("side_data_list", []):
            rotation = item.get("rotation", rotation)
        return round(float(rotation)) % 360

    def display_size(self):
        """Width and height as shown, after rotation and pixel shape."""
        width, height = self.video["width"], self.video["height"]
        try:
            shape = Fraction(self.video.get("sample_aspect_ratio", "1:1").replace(":", "/"))
        except (ValueError, ZeroDivisionError):
            shape = Fraction(1)
        if shape > 0:
            width = round(width * shape)
        if self.rotation() % 180:
            width, height = height, width
        return width, height

    def warn_if_hdr(self):
        """Print a note if the video has HDR colors, which none of the scripts convert."""
        if self.video.get("color_transfer") in HDR_TRANSFERS:
            note("Note: this is an HDR video. The result is standard range, so colors may look washed out.")

    def warn_if_subtitles(self):
        """Print a note if there are subtitles. Call it when the result won't have them."""
        if self.subtitles:
            note("Note: subtitles are not carried over.")


def subtitle_options(media, kind):
    """Carry subtitles over, converted if the output type needs another kind. Leave out what can't be."""
    if not media.subtitles:
        return []
    names = {track.get("codec_name") for track in media.subtitles}
    if kind == media.path.suffix.lower() or (kind == ".mkv" and "mov_text" not in names):
        return ["-map", "0:s?", "-c:s", "copy"]
    if names <= TEXT_SUBTITLES and kind in (*MP4_TYPES, ".mkv"):
        return ["-map", "0:s?", "-c:s", "srt" if kind == ".mkv" else "mov_text"]
    media.warn_if_subtitles()
    return []


def check_length(target, expected, slack=1.5):
    """Report a result that is too short. ffmpeg calls it a success when a damaged input ends early."""
    actual = Media(target).duration
    if expected and actual is not None and actual < expected - max(slack, expected * 0.02):
        raise VideoError(f"{target} was saved, but it lasts {actual:.1f} s instead of {expected:.1f} s. "
                         "The original may be damaged, so check the result before you rely on it")


def note(text):
    """Print a message on stderr, apart from the results on stdout."""
    print(text, file=sys.stderr, flush=True)


def option(value):
    """Turn an ffmpeg option into text. Python writes small numbers as 1e-05, which ffmpeg doesn't take for a time."""
    return f"{value:.6f}" if isinstance(value, float) else str(value)


def ffmpeg(*args):
    """Run ffmpeg. Shows progress only on a terminal, so cron logs stay clean."""
    # -nostdin stops ffmpeg from swallowing keystrokes or a shell loop's input.
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]
    if sys.stderr.isatty():
        command.append("-stats")
    # The last argument is the output. ffmpeg 4.2 gives up with "Too many packets buffered" if one track starts
    # much later than another, unless it may hold more of them.
    *options, output = args
    command += [*map(option, options), "-max_muxing_queue_size", "9999", str(output)]
    code = subprocess.run(command).returncode
    if code in CRASHES:
        raise CrashError("ffmpeg crashed. Try again, or try another version of ffmpeg")
    if code:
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
        # Every input of this run is protected, not only the one being converted.
        for source in sources:
            if Path(source).exists() and target.samefile(source):
                raise VideoError(f"the output would replace the original {source}, which is one of the input files. "
                                 "Choose another name with -o, or leave that file out if it is an earlier result")
        if any(target.samefile(done) for done in WRITTEN if done.exists()):
            raise VideoError(f"{target} was just made from another input; convert this one separately with -o")
        if target.is_dir():
            raise VideoError(f"{target} is a folder")
    if os.path.lexists(target) and not overwrite:
        raise VideoError(f"{target} already exists (add --overwrite to replace it)")
    partial = target.with_name(f".partial-{os.getpid()}{target.suffix}")
    try:
        yield partial
        if not partial.is_file() or not partial.stat().st_size:
            raise VideoError("ffmpeg produced nothing")
        # Another run can have made it in the meantime, such as one with other options from the web app.
        if os.path.lexists(target) and not overwrite:
            raise VideoError(f"{target} was made by something else in the meantime (add --overwrite to replace it)")
        os.replace(partial, target)
        WRITTEN.append(target)
        tell(target)
    finally:
        if partial.exists():
            partial.unlink()


def tell(target):
    """Add a finished file to the list that the web app asks for, so that it can show the results."""
    results = os.environ.get("HELPFUL_RESULTS")
    if results:
        try:
            with open(results, "a", encoding="ascii") as file:
                file.write(json.dumps(str(target)) + "\n")
        except OSError:
            pass  # the file itself is fine, and that is what matters


def megabytes(path):
    """File size in MB, where 1 MB is 1,000,000 bytes."""
    return Path(path).stat().st_size / 1e6


def report(target, extra=""):
    """Print the finished file with its size, and any extra text."""
    print(f"{target} ({megabytes(target):.1f} MB{extra})", flush=True)


def audio_codec(extension, channels):
    """Return [encoder, bitrate] for the output file type. The bitrate is None for lossless types."""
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


def audio_options(tracks, extension):
    """Options that encode each of these audio tracks in the way that suits the output file type."""
    options = []
    for index, track in enumerate(tracks):
        codec, bitrate = audio_codec(extension, track.get("channels", 2))
        options += [f"-c:a:{index}", codec, *([f"-b:a:{index}", bitrate] if bitrate else [])]
    return options


def filter_value(text):
    """Return text, such as a path, so that it can be used as a value inside a filter graph."""
    # ffmpeg takes a value apart twice: first the whole graph, and then the options of the filter.
    for special in ("\\':", "\\'[],;"):
        text = re.sub(f"[{re.escape(special)}]", r"\\\g<0>", str(text))
    return text


def has_filter(name):
    """Tell whether this ffmpeg has a filter. Some are left out of some builds."""
    listed = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], stdin=subprocess.DEVNULL, capture_output=True)
    return re.search(rf"^ *\S+ +{name} ", listed.stdout.decode("utf-8", "replace"), re.M) is not None


def plain_copy(path, folder):
    """Copy a picture into a folder under a plain name, and return that path. Raise VideoError if it isn't a file."""
    # ffmpeg takes a % in the name of a picture for a series of pictures, and some versions don't find it then.
    path = Path(path)
    if not path.is_file():
        raise VideoError(f"file not found: {path}")
    copy = Path(folder, f"picture{path.suffix}")
    shutil.copyfile(str(path), str(copy))
    return copy


def even(value):
    """Round to an even number of at least 2, because most encoders need even sides."""
    return max(2, round(value / 2) * 2)


def redraw(media, target, graph, args, sources=(), inputs=()):
    """Save a copy of a video with a changed picture, and with its sound.

    graph is a filter graph that turns [in] into [out]. [in] is upright, with square pixels and the even size that
    even_size returns. sources are more files that must not be replaced, and inputs is what else ffmpeg has to open.
    """
    require_type(target, ".mp4", ".mkv", ".mov")
    media.warn_if_hdr()
    media.warn_if_subtitles()
    width, height = even_size(media)
    graph = (f"[0:V:0]scale={width}:{height},setsar=1[in];{graph};"
             "[out]scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1,format=yuv420p[v]")
    with safe_output(target, [*sources, media.path], args.overwrite) as partial:
        ffmpeg("-i", media.source, *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "0:a?", *h264(),
               *audio_options(media.audio, target.suffix), "-movflags", "+faststart", partial)
    width, height = Media(target).display_size()
    report(target, f", {width}x{height}")
    check_length(target, media.length([media.video, *media.audio]))


def even_size(media):
    """Width and height of a video as shown, rounded to even numbers."""
    return tuple(map(even, media.display_size()))


def track_names(tracks):
    """Options that keep track languages and titles, which ffmpeg drops when a filter graph is used."""
    options = []
    for index, track in enumerate(tracks):
        for key in ("language", "title"):
            if track.get("tags", {}).get(key):
                options += [f"-metadata:s:a:{index}", f"{key}={track['tags'][key]}"]
    return options


def h264(crf=20, preset="medium"):
    """Settings for video that plays nearly everywhere. A lower crf means better quality and a bigger file."""
    return ["-c:v", "libx264", "-crf", crf, "-preset", preset, "-pix_fmt", "yuv420p"]


def require_type(target, *extensions):
    """Raise VideoError unless target ends in one of these extensions, such as ".mp4"."""
    if Path(target).suffix.lower() not in extensions:
        raise VideoError(f"the output name must end in {' or '.join(extensions)}")


def stop(_signal, _frame):
    """Exit on a signal in the normal way, so that safe_output removes its partial file."""
    sys.exit("Stopped.")


def prepare():
    """Print any file name without crashing, and clean up when killed or when an SSH session drops."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    for name in ("SIGTERM", "SIGHUP"):
        # nohup ignores SIGHUP on purpose, so leave that alone.
        if hasattr(signal, name) and signal.getsignal(getattr(signal, name)) != signal.SIG_IGN:
            signal.signal(getattr(signal, name), stop)


def run(action):
    """Run a script's action and turn known problems into a short message."""
    prepare()
    try:
        action()
    except (VideoError, OSError) as error:
        sys.exit(f"Error: {error}")
    except KeyboardInterrupt:
        sys.exit("Stopped.")


def without_results(paths, label):
    """Leave out files that an earlier run made from another one of these paths, and say so.

    label is a regular expression for what the script adds to names. Without this, a second run on *.mp4 would
    also convert the results of the first.
    """
    originals = {(path.parent, path.stem) for path in paths}
    kept = []
    for path in paths:
        match = re.fullmatch(f"(.+)(?:{label})", path.stem, re.S)
        if match and (path.parent, match[1]) in originals:
            note(f"Skipped {path}, because it looks like an earlier result. To convert it too, give it by itself.")
        else:
            kept.append(path)
    return kept


def run_each(args, action, label=None):
    """Run action(path, args) on every input. One bad file doesn't stop the rest, but the exit code is then 1.

    With a label, earlier results among the inputs are skipped. See without_results.
    """
    prepare()
    if args.output and len(args.inputs) > 1 and not args.output.is_dir():
        sys.exit("Error: with several files, --output must be an existing folder")
    failed = 0
    for path in without_results(args.inputs, label) if label else args.inputs:
        try:
            action(path, args)
        except (VideoError, OSError) as error:
            note(f"Error: {path}: {error}")
            failed += 1
        except KeyboardInterrupt:
            sys.exit("Stopped.")
    if failed:
        sys.exit(1)
