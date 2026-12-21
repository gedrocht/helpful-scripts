"""What the tests for the audio scripts share: a sample recording with known pauses."""
import functools

from tests.video.media import VideoScriptTest, ffmpeg, samples

# Sound for 3 seconds, then 2 seconds of faint noise, six times. So the pauses are 3-5, 8-10, 13-15 and so on.
SPEECH = "0.2*(sin(1400*t)+0.5*sin(5500*t))*lt(mod(t,5),3)+0.0005*sin(9000*t)"


@functools.lru_cache(maxsize=None)
def recording(kind="wav"):
    """Make the 30 second recording once for each file type, and return its path."""
    path = samples() / f"speech.{kind}"
    if kind == "wav":
        ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{SPEECH}|{SPEECH}':s=44100:d=30", "-metadata", "artist=Someone", path)
    else:
        ffmpeg("-i", recording(), path)
    return path


class AudioScriptTest(VideoScriptTest):
    category = "audio"
