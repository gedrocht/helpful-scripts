import unittest

from tests.video.media import VideoScriptTest, ffmpeg, sides


class RemoveBlackBarsTest(VideoScriptTest):
    def cut(self, filters, *args, **options):
        ffmpeg("-i", self.clip, "-t", 2, "-vf", filters, "-c:v", "libx264", "-preset", "ultrafast", self.dir / "a.mp4")
        return self.run_script("remove_black_bars.py", "a.mp4", *args, "--overwrite", **options)

    def test_bars_on_each_side(self):
        for filters, expected in (("pad=640:480:0:60", (640, 360)), ("pad=800:360:80:0", (640, 360)),
                                  ("pad=800:480:80:60", (640, 360)), ("pad=640:480:0:120", (640, 360))):
            with self.subTest(filters):
                self.cut(filters)
                width, height = sides(self.dir / "a-cropped.mp4")
                self.assertAlmostEqual(width, expected[0], delta=4)
                self.assertAlmostEqual(height, expected[1], delta=4)

    def test_a_dark_moment_does_not_count(self):
        # The picture is black for the first second.
        self.cut("fade=t=in:st=1:d=0.1,pad=640:480:0:60")
        self.assertAlmostEqual(sides(self.dir / "a-cropped.mp4")[1], 360, delta=4)

    def test_dark_gray_bars(self):
        gray = "pad=640:480:0:60:color=0x282828"
        self.assertIn("no black bars", self.cut(gray, ok=False))
        self.cut(gray, "--darkness", 60)
        self.assertAlmostEqual(sides(self.dir / "a-cropped.mp4")[1], 360, delta=4)

    def test_refusals(self):
        self.assertIn("no black bars", self.cut("null", ok=False))
        self.assertIn("whole picture is black", self.cut("drawbox=t=fill:c=black", ok=False))
        ffmpeg("-i", self.clip, "-frames:v", 1, "-an", self.dir / "a.mp4")
        self.assertIn("too short", self.run_script("remove_black_bars.py", "a.mp4", ok=False))
        self.assertEqual(self.names(), ["a.mp4"])

if __name__ == "__main__":
    unittest.main()
