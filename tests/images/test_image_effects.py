import shutil
import unittest

from tests.helpers import ScriptTest
from tests.images.pictures import exif
from tests.video.media import colors, ffmpeg, needs_ffmpeg, probe, sides

from effects_common import EFFECTS
from image_common import ORIENTATION, find_exif, read_tags


@needs_ffmpeg
class ImageEffectsTest(ScriptTest):
    category = "images"

    def setUp(self):
        super().setUp()
        ffmpeg("-f", "lavfi", "-i", "color=red:s=100x80", "-f", "lavfi", "-i", "color=blue:s=100x80", "-filter_complex",
               "hstack", "-frames:v", 1, "-pix_fmt", "yuvj444p", "-q:v", 2, self.dir / "a.jpg")

    def test_every_type(self):
        for kind, codec in (("jpg", "mjpeg"), ("png", "png"), ("webp", "webp")):
            with self.subTest(kind):
                self.run_script("image_effects.py", "negative", "a.jpg", "--strength", 100, "-o", f"b.{kind}")
                self.assertEqual(probe(self.dir / f"b.{kind}")["streams"][0]["codec_name"], codec)
                (_, green, blue), (red, more_green, _) = colors(self.dir / f"b.{kind}", 0, 2, 1)
                self.assertGreater(min(green, blue, red, more_green), 200)

    def test_photos_are_turned_the_right_way_up(self):
        data, tags = (self.dir / "a.jpg").read_bytes(), b"Exif\0\0" + exif(orientation=6)
        (self.dir / "b.jpg").write_bytes(data[:2] + b"\xff\xe1" + (len(tags) + 2).to_bytes(2, "big") + tags + data[2:])
        self.run_script("image_effects.py", "vignette", "b.jpg", "--strength", 1)
        self.assertEqual(sides(self.dir / "b-vignette.jpg"), (80, 200))
        top, bottom = colors(self.dir / "b-vignette.jpg", 0, 1, 2)
        self.assertGreater(top[0], top[2])
        self.assertGreater(bottom[2], bottom[0])
        # The result itself must not ask to be turned again.
        self.assertIn(read_tags(find_exif((self.dir / "b-vignette.jpg").read_bytes())).get(ORIENTATION, 1), (0, 1))

    def test_see_through_parts_become_white(self):
        ffmpeg("-f", "lavfi", "-i", "color=red@0:s=50x50,format=rgba", "-frames:v", 1, self.dir / "clear.png")
        self.run_script("image_effects.py", "sharpen", "clear.png")
        self.assertGreater(min(colors(self.dir / "clear-sharpen.png")[0]), 240)

    def test_odd_sizes_and_names(self):
        ffmpeg("-i", self.dir / "a.jpg", "-vf", "scale=101:33", self.dir / "odd.png")
        shutil.copy(str(self.dir / "odd.png"), str(self.dir / "100%d it's.png"))
        for effect in ("fisheye", "dither", "tilt_shift", "kaleidoscope"):
            self.run_script("image_effects.py", effect, "100%d it's.png")
            (self.dir / f"100%d it's-{effect.replace('_', '-')}.png").replace(self.dir / "result.png")
            self.assertEqual(sides(self.dir / "result.png"), (100, 32))

    def test_refusals(self):
        self.make({"a.txt": "words", "b.jpg": "no picture"})
        ffmpeg("-f", "lavfi", "-i", "testsrc=s=64x64:d=1:r=5", self.dir / "moving.gif")
        for name, message in (("b.jpg", "can't read"), ("missing.jpg", "file not found"), ("moving.gif", "this moves")):
            with self.subTest(name):
                self.assertIn(message, self.run_script("image_effects.py", "blur", name, ok=False))
        self.run_script("image_effects.py", "blur", "a.txt", ok=False)
        self.assertIn("must end in", self.run_script("image_effects.py", "blur", "a.jpg", "-o", "b.gif", ok=False))

    def test_every_effect_is_offered(self):
        text = self.run_script("image_effects.py", "--help")
        for name in EFFECTS:
            self.assertIn(f"\n  {name} ", text)

if __name__ == "__main__":
    unittest.main()
