import unittest

from tests.audio.recordings import AudioScriptTest
from tests.video.media import ffmpeg, mean_volume, probe


class JoinAudioTest(AudioScriptTest):
    def setUp(self):
        super().setUp()
        ffmpeg("-f", "lavfi", "-i", "sine=880:r=22050:d=2", self.dir / "short.mp3")
        ffmpeg("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", 2, self.dir / "quiet.flac")

    def test_one_after_the_other(self):
        self.run_script("join_audio.py", self.tone, "quiet.flac", "short.mp3", "-o", "a.wav")
        result = probe(self.dir / "a.wav")
        self.assertAlmostEqual(result["seconds"], 7, delta=0.15)
        self.assertEqual(result["streams"][0]["channels"], 2)
        self.assertLess(mean_volume(self.dir / "a.wav", 3.3, 1.4), -60)
        self.assertGreater(mean_volume(self.dir / "a.wav", 5.3, 1), -30)

    def test_crossfade(self):
        self.run_script("join_audio.py", self.tone, "short.mp3", self.tone, "--crossfade", 1, "-o", "a.mp3")
        self.assertAlmostEqual(probe(self.dir / "a.mp3")["seconds"], 6, delta=0.2)

    def test_short_crossfade_keeps_everything(self):
        # At 22050 and 8000 Hz, because ffmpeg 4.2 lost the first file if it had to change the rate.
        ffmpeg("-f", "lavfi", "-i", "sine=440:r=8000:d=3", self.dir / "phone.wav")
        self.run_script("join_audio.py", "phone.wav", "short.mp3", "phone.wav", "--crossfade", 0.05, "-o", "a.wav")
        self.assertAlmostEqual(probe(self.dir / "a.wav")["seconds"], 7.9, delta=0.15)

    def test_together(self):
        self.run_script("join_audio.py", self.tone, "short.mp3", "quiet.flac", "--together", "-o", "a.wav")
        self.assertAlmostEqual(probe(self.dir / "a.wav")["seconds"], 3, delta=0.1)
        both, alone, before = (mean_volume(path, at, 0.8) for path, at in ((self.dir / "a.wav", 0.5), (self.dir / "a.wav", 2.1),
                                                                         (self.tone, 0.5)))
        self.assertGreater(both, alone + 1)
        self.assertAlmostEqual(alone, before, delta=1.5)  # as loud as in the original

    def test_names_and_refusals(self):
        self.run_script("join_audio.py", "short.mp3", "quiet.flac")
        self.assertIn("short-joined.mp3", self.names())
        for args, message in ((["short.mp3"], "at least two"), (["short.mp3", "quiet.flac", "--crossfade", 3], "too long"),
                              (["short.mp3", "quiet.flac", "--crossfade", 0.0001], "at least 0.01"),
                              (["short.mp3", self.clip], "this is a video"), (["short.mp3", "gone.mp3"], "gone.mp3: file not found"),
                              (["short.mp3", "quiet.flac", "--crossfade", 1, "--together"], "not allowed with")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("join_audio.py", *args, "-o", "b.mp3", ok=False))

if __name__ == "__main__":
    unittest.main()
