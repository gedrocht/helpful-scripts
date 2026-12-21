import unittest

from tests.video.media import VideoScriptTest, ffmpeg, probe


class ExtractAudioTest(VideoScriptTest):
    def test_extract_audio(self):
        for kind, ending in (("mp3", "mp3"), ("opus", "opus"), ("wav", "wav"), ("original", "m4a")):
            with self.subTest(kind):
                self.run_script("extract_audio.py", self.clip, "--format", kind, "-o", self.dir)
                info = probe(self.dir / f"clip.{ending}")
                self.assertEqual(info["kinds"], ["audio"])
                self.assertAlmostEqual(info["seconds"], 6, delta=0.15)

    def test_picks_a_track(self):
        source = self.dir / "two.mkv"
        ffmpeg("-i", self.clip, "-i", self.tone, "-map", "0:v", "-map", "0:a", "-map", "1:a", "-c", "copy", source)
        self.run_script("extract_audio.py", source, "--track", 2, "--format", "original")
        self.assertAlmostEqual(probe(self.dir / "two.wav")["seconds"], 3, delta=0.1)
        self.assertIn("no audio track 3", self.run_script("extract_audio.py", source, "--track", 3, ok=False))

    def test_surround_becomes_stereo_only_where_needed(self):
        source = self.dir / "surround.mkv"
        ffmpeg("-i", self.tone, "-ac", 6, source)
        for kind, channels in (("mp3", 2), ("flac", 6)):
            with self.subTest(kind):
                self.run_script("extract_audio.py", source, "--format", kind)
                self.assertEqual(probe(self.dir / f"surround.{kind}")["streams"][0]["channels"], channels)

    def test_needs_sound(self):
        self.assertIn("no audio", self.run_script("extract_audio.py", self.silent, ok=False))


if __name__ == "__main__":
    unittest.main()
