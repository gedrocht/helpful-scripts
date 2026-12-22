import unittest

from tests.video.media import VideoScriptTest, colors, probe, sides


class VideoEffectsTest(VideoScriptTest):
    def test_effect_on_a_whole_video(self):
        self.run_script("video_effects.py", "negative", self.clip, "--strength", 100, "-o", "a.mp4")
        result = probe(self.dir / "a.mp4")
        self.assertEqual(result["kinds"], ["video", "audio"])
        self.assertAlmostEqual(result["seconds"], 6, delta=0.2)
        for before, after in zip(colors(self.clip, 1)[0], colors(self.dir / "a.mp4", 1)[0]):
            self.assertAlmostEqual(before + after, 255, delta=12)

    def test_odd_sizes(self):
        self.run_script("video_effects.py", "tilt_shift", self.silent, "-o", self.dir)
        self.assertEqual(sides(self.dir / "silent-tilt-shift.mp4"), (320, 240))

    def test_try_at_saves_one_picture(self):
        self.run_script("video_effects.py", "dither", self.clip, "--try-at", 2, "-o", self.dir)
        self.assertEqual(self.names(), ["clip-dither.jpg"])
        text = self.run_script("video_effects.py", "dither", self.clip, "--try-at", 60, "-o", "late.png", ok=False)
        self.assertIn("there is no picture at 0:01:00", text)

    def test_strength_makes_a_difference(self):
        for strength in (1, 100):
            self.run_script("video_effects.py", "blur", self.clip, "--strength", strength, "--try-at", 1, "-o",
                            f"{strength}.png")
        weak, strong = (colors(self.dir / f"{strength}.png", 0, 64, 36) for strength in (1, 100))
        self.assertGreater(max(map(sum, weak)) - min(map(sum, weak)), max(map(sum, strong)) - min(map(sum, strong)))

    def test_unknown_effect_and_list(self):
        self.assertIn("invalid choice", self.run_script("video_effects.py", "nope", self.clip, ok=False))
        self.assertIn("fisheye", self.run_script("video_effects.py", "--help"))

if __name__ == "__main__":
    unittest.main()
