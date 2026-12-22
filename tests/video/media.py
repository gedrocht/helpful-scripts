"""What the tests for the video scripts share: sample clips and ways to inspect results."""
import atexit
import functools
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ScriptTest

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
# GitHub sets CI. There, a missing ffmpeg must fail the tests instead of quietly skipping most of them.
needs_ffmpeg = unittest.skipUnless(HAVE_FFMPEG or os.environ.get("CI"), "ffmpeg is not installed")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def ffmpeg_says(*args):
    """Run ffmpeg without an output, and return what its filters print."""
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", *map(str, args), "-f", "null", "-"],
                            stderr=subprocess.PIPE)
    return result.stderr.decode("utf-8", "replace")


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                            check=True, stdout=subprocess.PIPE)
    data = json.loads(result.stdout.decode())
    data["kinds"] = [stream["codec_type"] for stream in data["streams"]]
    data["seconds"] = float(data["format"].get("duration", 0))
    return data


def mean_volume(path, start, length):
    text = ffmpeg_says("-ss", start, "-t", length, "-i", path, "-vn", "-af", "volumedetect")
    return float(text.split("mean_volume:")[1].split("dB")[0])


def colors(path, at=0, columns=1, rows=1):
    """Red, green and blue of parts of the picture at a time, row by row. Each part is one average color."""
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1", "-vf",
         f"format=rgb24,scale={columns}:{rows}:flags=area", "-f", "rawvideo", "-"], check=True, stdout=subprocess.PIPE)
    return [tuple(result.stdout[place:place + 3]) for place in range(0, len(result.stdout), 3)]


def sides(path):
    """Width and height of the picture as it is stored."""
    video = next(stream for stream in probe(path)["streams"] if stream["codec_type"] == "video")
    return video["width"], video["height"]


def turn(source, target):
    """Copy a video with a note that says it has to be turned by a quarter, as phones do."""
    try:
        ffmpeg("-display_rotation", 90, "-i", source, "-c", "copy", target)
    except subprocess.CalledProcessError:  # the way of ffmpeg 4.2
        ffmpeg("-i", source, "-c", "copy", "-metadata:s:v:0", "rotate=90", target)


def codecs(path):
    return [stream["codec_name"] for stream in probe(path)["streams"]]


def silences(path):
    """Times when silence starts or ends, with gaps in the sound counted as silence."""
    text = ffmpeg_says("-i", path, "-vn", "-af", "aresample=async=1:first_pts=0,silencedetect=d=0.5")
    return [float(part.split()[0]) for part in re.split("silence_(?:start|end): ", text)[1:]]


@functools.lru_cache(maxsize=None)
def samples():
    """Make the sample clips once for all tests, and return their folder."""
    temp = tempfile.TemporaryDirectory()
    atexit.register(temp.cleanup)
    folder = Path(temp.name).resolve()
    # Six seconds: three quiet, three loud.
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=6", "-f", "lavfi", "-i",
           "sine=440:r=44100:d=6,volume='if(lt(t,3),0.1,1)':eval=frame", "-c:v", "libx264", "-crf", 12,
           "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", folder / "clip.mp4")
    # The odd size catches encoders that need even sides.
    ffmpeg("-f", "lavfi", "-i", "testsrc=s=321x241:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv444p",
           folder / "silent.mkv")
    ffmpeg("-f", "lavfi", "-i", "sine=440:d=3", "-c:a", "pcm_s16le", folder / "tone.wav")
    return folder


@needs_ffmpeg
class VideoScriptTest(ScriptTest):
    """clip has sound, silent is a video without sound, and tone is sound without video."""

    category = "video"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.clip, cls.silent, cls.tone = (samples() / name for name in ("clip.mp4", "silent.mkv", "tone.wav"))

    def run_script(self, script, *args, **options):
        text = super().run_script(script, *args, **options)
        self.assertEqual([p for p in self.dir.iterdir() if p.name.startswith(".partial")], [])
        return text
