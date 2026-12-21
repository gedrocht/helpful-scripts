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
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-i", media.source, "-map", "0:a:0",
         "-af", f"{FILL_GAPS},silencedetect=noise={level:.2f}dB:duration={shortest}", "-f", "null", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode:
        raise VideoError("ffmpeg could not read the sound")
    pauses, start = [], None
    # A title in the file could contain the same words, so match only the filter's own lines.
    for kind, value in re.findall(r"^\[silencedetect @ \w+\] silence_(start|end): (-?[\d.]+(?:e[-+]?\d+)?)",
                                  result.stderr.decode("utf-8", "replace"), re.M):
        if kind == "start":
            start = max(0.0, float(value))
        elif start is not None:
            end = float(value)
            # Most versions also end a pause where the recording ends.
            pauses.append((start, math.inf if media.duration and end > media.duration - 0.1 else end))
            start = None
    if start is not None:
        pauses.append((start, math.inf))
    return pauses
