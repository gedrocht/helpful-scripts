import argparse
import unittest

from tests.video.media import VideoScriptTest, colors, ffmpeg, sides, turn

from resize_video import SHAPES, SIZES, new_size


class ResizeVideoTest(VideoScriptTest):
    def setUp(self):
        super().setUp()
        ffmpeg("-f", "lavfi", "-i", "color=red:s=640x360:r=10:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               self.dir / "a.mp4")

    def resize(self, *args):
        self.run_script("resize_video.py", "a.mp4", *args, "-o", "out.mp4", "--overwrite")
        return sides(self.dir / "out.mp4")

    def test_sizes(self):
        for args, expected in ((["--size", "240p"], (426, 240)), (["--size", "720p"], (1280, 720)),
                               (["--shape", "1:1"], (360, 360)), (["--shape", "21:9"], (640, 274)),
                               (["--shape", "9:16", "--size", "240p"], (240, 426)), (["--width", 320], (320, 180)),
                               (["--height", 90], (160, 90)), (["--width", 100, "--height", 100], (100, 100)),
                               (["--width", 90, "--shape", "9:16"], (90, 160))):
            with self.subTest(args):
                self.assertEqual(self.resize(*args), expected)

    def test_ways_to_fit(self):
        def edge_and_middle(way):
            self.resize("--shape", "1:1", "--fit", way)
            picture = colors(self.dir / "out.mp4", 0, 9, 9)
            return picture[4], picture[40]
        edge, middle = edge_and_middle("bars")
        self.assertLess(edge[0], 20)
        self.assertGreater(middle[0], 230)
        self.assertGreater(edge_and_middle("blur")[0][0], 150)
        for way in ("crop", "stretch"):
            self.assertGreater(edge_and_middle(way)[0][0], 230)

    def test_a_turned_video(self):
        turn(self.dir / "a.mp4", self.dir / "b.mp4")
        self.run_script("resize_video.py", "b.mp4", "--size", "240p")
        self.assertEqual(self.names(), ["a.mp4", "b-240x426.mp4", "b.mp4"])

    def test_every_choice_gives_a_size_that_can_be_encoded(self):
        for size in [None, *SIZES]:
            for shape in [None, *SHAPES]:
                if size or shape:
                    sides = new_size(642, 361, argparse.Namespace(size=size, shape=shape, width=None, height=None))
                    self.assertEqual([side % 2 for side in sides], [0, 0])

    def test_refusals(self):
        for args, message in (([], "give --size"), (["--size", "360p"], "640x360 already"),
                              (["--size", "360p", "--width", 90], "use either"), (["--size", "8k", "--shape", "21:9"], "too big"),
                              (["--width", 90, "--height", 90, "--shape", "1:1"], "already give the shape")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("resize_video.py", "a.mp4", *args, ok=False))
        self.assertEqual(self.names(), ["a.mp4"])

if __name__ == "__main__":
    unittest.main()
