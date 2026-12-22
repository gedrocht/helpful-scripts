"""Shared helpers for the audio scripts. Not meant to be run by itself."""
import math
import re
import subprocess
import sys
from pathlib import Path

# The audio scripts build on the video ones, which already handle ffmpeg, output files and error messages.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "video"))

from level_audio import measure
from video_common import FILL_GAPS, Media, VideoError


def open_audio(path):
    """Read an audio file. Raise VideoError if it has no sound, or is a video."""
    media = Media(path)
    media.need_audio()
    if media.video:
        raise VideoError("this is a video; save its sound with scripts/video/extract_audio.py first")
    return media


def pause_level(media):
    """Return the level in dB below which this recording counts as quiet, or None if it is all silent.

    It follows the loudness of the recording, so quiet recordings work too. Loudness is measured without the
    pauses, so long ones don't pull it down. The 16 dB leave room for some background noise.
    """
    figures = measure(media, 0, f"{FILL_GAPS},")
    return figures and figures["input_i"] - 16


def find_pauses(media, level, shortest):
    """Return (start, end) in seconds for each stretch below level dB that lasts at least shortest seconds.

    The end is infinity if the recording ends in a pause.
    """
    # ametadata prints to stdout in a fixed form. The log on stderr looks different in ffmpeg 8 than in 4.2.
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-loglevel", "error", "-i", media.source,
         "-map", "0:a:0", "-af", f"{FILL_GAPS},silencedetect=noise={level:.2f}dB:duration={shortest},"
         "ametadata=print:file=-", "-f", "null", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    if result.returncode:
        raise VideoError("ffmpeg could not read the sound")
    pauses, start = [], None
    for kind, value in re.findall(r"^lavfi\.silence_(start|end)=(\S+)", result.stdout.decode("utf-8", "replace"), re.M):
        if kind == "start":
            start = max(0.0, float(value))
        elif start is not None:
            end = float(value)
            pauses.append((start, math.inf if media.duration and end > media.duration - 0.1 else end))
            start = None
    if start is not None:
        pauses.append((start, math.inf))
    return pauses


def as_stereo(stream):
    """Return a filter that makes a stream stereo, and keeps mono sound as loud as it is."""
    # ffmpeg itself makes mono 3 dB softer when it puts it on two channels.
    return "pan=stereo|c0=c0|c1=c0" if stream.get("channels") == 1 else "aformat=channel_layouts=stereo"
