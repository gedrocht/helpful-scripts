import shutil
import unittest

from tests.video.media import VideoScriptTest, colors, ffmpeg, sides, turn


class RotateVideoTest(VideoScriptTest):
    def setUp(self):
        super().setUp()
        # Red, green, blue and white, in the order in which one reads.
        graph = ";".join(f"color={name}:s=80x40:r=10:d=1[{name}]" for name in ("red", "lime", "blue", "white"))
        ffmpeg("-filter_complex", f"{graph};[red][lime]hstack[a];[blue][white]hstack[b];[a][b]vstack", "-c:v", "libx264",
               "-pix_fmt", "yuv420p", self.dir / "a.mp4")

    def corners(self, name):
        named = {(1, 0, 0): "R", (0, 1, 0): "G", (0, 0, 1): "B", (1, 1, 1): "W"}
        return "".join(named[tuple(int(value > 128) for value in color)] for color in colors(self.dir / name, 0, 2, 2))

    def test_turns(self):
        self.assertEqual(self.corners("a.mp4"), "RGBW")
        for way, expected in {"right": "BRWG", "left": "GWRB", "around": "WBGR", "mirror": "GRWB", "flip": "BWRG"}.items():
            with self.subTest(way):
                self.run_script("rotate_video.py", way, "a.mp4")
                self.assertEqual(self.corners(f"a-{way}.mp4"), expected)
                self.assertEqual(sides(self.dir / f"a-{way}.mp4"), (80, 160) if way in ("right", "left") else (160, 80))

    def test_starts_from_what_a_player_shows(self):
        turn(self.dir / "a.mp4", self.dir / "b.mp4")
        shown = self.corners("b.mp4")
        self.assertNotEqual(shown, "RGBW")
        self.run_script("rotate_video.py", "around", "b.mp4")
        self.assertEqual(self.corners("b-around.mp4"), shown[::-1])

    def test_never_replaces_another_input(self):
        (self.dir / "in").mkdir()
        for name in ("in/a.mp4", "a-mirror.mp4"):
            shutil.copy(str(self.clip), str(self.dir / name))
        before = (self.dir / "a-mirror.mp4").read_bytes()
        text = self.run_script("rotate_video.py", "mirror", "in/a.mp4", "a-mirror.mp4", "-o", self.dir, "--overwrite", ok=False)
        self.assertIn("would replace the original", text)
        self.assertEqual((self.dir / "a-mirror.mp4").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
