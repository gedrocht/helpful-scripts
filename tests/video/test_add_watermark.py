import shutil
import unittest

from tests.video.media import VideoScriptTest, colors, ffmpeg

from video_common import has_filter


class AddWatermarkTest(VideoScriptTest):
    def setUp(self):
        super().setUp()
        ffmpeg("-f", "lavfi", "-i", "color=black:s=300x300:r=10:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               self.dir / "a.mp4")
        ffmpeg("-f", "lavfi", "-i", "color=white:s=50x50", "-frames:v", 1, "-update", 1, self.dir / "logo.png")
        shutil.copy(str(self.dir / "logo.png"), str(self.dir / "100%d.png"))

    def where(self, name):
        """The numbers of the parts that aren't black, counted from the top left of three rows of three."""
        return [place for place, color in enumerate(colors(self.dir / name, 0.9, 3, 3)) if sum(color) > 3]  # thin fonts leave little light

    def test_places(self):
        for number, place in enumerate(("top-left", "top-right", "bottom-left", "bottom-right", "center")):
            for what in (["--image", "100%d.png"], ["--text", "It's 100%: %{pts}, [x]"]):
                if what[0] == "--text" and not has_filter("drawtext"):
                    continue
                with self.subTest(place, what=what):
                    self.run_script("add_watermark.py", "a.mp4", *what, "--position", place, "-o", "b.mp4", "--overwrite")
                    self.assertEqual(self.where("b.mp4"), [(0, 2, 6, 8, 4)[number]])

    def test_size_and_opacity(self):
        for name, size, opacity in (("full", 100, 100), ("half", 100, 50)):
            self.run_script("add_watermark.py", "a.mp4", "--image", "logo.png", "--size", size, "--opacity", opacity,
                            "--position", "center", "-o", f"{name}.mp4")
        self.assertGreater(colors(self.dir / "full.mp4")[0][0], 240)
        self.assertAlmostEqual(colors(self.dir / "half.mp4")[0][0], 128, delta=12)

    def test_refusals(self):
        self.assertIn("required", self.run_script("add_watermark.py", "a.mp4", ok=False))
        text = self.run_script("add_watermark.py", "a.mp4", "--image", self.tone, ok=False)
        self.assertIn("isn't a picture", text)
        self.assertIn("the text is empty", self.run_script("add_watermark.py", "a.mp4", "--text", " ", ok=False))

if __name__ == "__main__":
    unittest.main()
