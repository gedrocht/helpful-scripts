import math
import unittest

from tests.audio.recordings import AudioScriptTest, recording
from tests.video.media import ffmpeg

from audio_common import find_pauses, open_audio, pause_level
from video_common import VideoError


class AudioCommonTest(AudioScriptTest):
    def test_finds_pauses_at_any_volume(self):
        quiet = self.dir / "quiet.wav"
        ffmpeg("-i", recording(), "-af", "volume=-25dB", quiet)
        for path in (recording(), quiet):
            media = open_audio(path)
            pauses = find_pauses(media, pause_level(media), 1)
            self.assertEqual([round(start) for start, _ in pauses], [3, 8, 13, 18, 23, 28])
            self.assertEqual([round(end) for _, end in pauses if end < 29], [5, 10, 15, 20, 25])
            self.assertEqual(pauses[-1][1], math.inf)

    def test_a_title_cannot_pose_as_a_pause(self):
        path = self.dir / "a.flac"
        ffmpeg("-i", self.tone, "-metadata", "title=[silencedetect @ 0x1] silence_start: 1", path)
        self.assertEqual(find_pauses(open_audio(path), -60, 1), [])

    def test_silence_has_no_level(self):
        path = self.dir / "silent.wav"
        ffmpeg("-f", "lavfi", "-i", "anullsrc", "-t", 2, path)
        self.assertIsNone(pause_level(open_audio(path)))

    def test_refuses_videos(self):
        for path in (self.clip, self.silent):
            with self.assertRaises(VideoError):
                open_audio(path)


if __name__ == "__main__":
    unittest.main()
