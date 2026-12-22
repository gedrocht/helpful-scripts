import os
import unittest

from tests.helpers import ScriptTest
from tests.images.pictures import PIL

if PIL:
    from PIL import Image


# GitHub sets CI. There, a missing Pillow must fail the tests instead of quietly skipping them.
@unittest.skipUnless(PIL or os.environ.get("CI"), "Pillow is not installed")
class AdjustImagesTest(ScriptTest):
    category = "images"

    def setUp(self):
        super().setUp()
        # Dull red, green, blue and gray corners.
        picture = Image.new("RGB", (80, 40), (130, 130, 130))
        for place, color in (((0, 0, 40, 20), (150, 90, 90)), ((40, 0, 80, 20), (90, 150, 90)), ((0, 20, 40, 40), (90, 90, 150))):
            picture.paste(color, place)
        picture.save(str(self.dir / "a.png"))

    def open(self, name):
        with Image.open(str(self.dir / name)) as picture:
            picture.load()
        return picture

    def adjust(self, *args):
        self.run_script("adjust_images.py", "a.png", *args, "--overwrite")
        return self.open("a-adjusted.png")

    def corners(self, picture):
        named = {0: "R", 1: "G", 2: "B"}
        width, height = picture.size
        colors = [picture.getpixel(place)[:3] for place in ((2, 2), (width - 3, 2), (2, height - 3), (width - 3, height - 3))]
        return "".join("-" if len(set(color)) == 1 else named[color.index(max(color))] for color in colors)

    def test_turning(self):
        for args, corners, size in ((["--turn", "right"], "BR-G", (40, 80)), (["--turn", "left"], "G-RB", (40, 80)),
                                    (["--turn", "around"], "-BGR", (80, 40)), (["--mirror"], "GR-B", (80, 40)),
                                    (["--flip"], "B-RG", (80, 40)), (["--mirror", "--flip"], "-BGR", (80, 40))):
            with self.subTest(args):
                picture = self.adjust(*args)
                self.assertEqual((self.corners(picture), picture.size), (corners, size))

    def test_cropping(self):
        for shape, size in (("1:1", (40, 40)), ("9:16", (22, 40)), ("16:9", (71, 40)), ("4:3", (53, 40))):
            self.assertEqual(self.adjust("--crop", shape).size, size)
        self.assertEqual(self.adjust("--crop", "1:1").getpixel((0, 0)), (150, 90, 90))  # from the middle

    def test_the_color_profile_is_kept_if_it_still_fits(self):
        for mode, expected in (("RGB", b"profile"), ("L", None)):
            with self.subTest(mode):
                Image.new(mode, (20, 20)).save(str(self.dir / "p.png"), icc_profile=b"profile")
                self.run_script("adjust_images.py", "p.png", "--turn", "left", "--overwrite")
                self.assertEqual(self.open("p-adjusted.png").info.get("icc_profile"), expected)

    def test_see_through_parts_become_white_in_jpeg(self):
        Image.new("RGBA", (20, 20), (255, 0, 0, 0)).save(str(self.dir / "clear.png"))
        self.run_script("adjust_images.py", "clear.png", "--mirror", "-o", "b.jpg")
        self.assertGreater(min(self.open("b.jpg").getpixel((5, 5))), 250)

    def test_colors(self):
        self.assertEqual(self.adjust("--brightness", 50).getpixel((2, 2)), (225, 135, 135))
        self.assertEqual(self.adjust("--brightness", -100).getpixel((2, 2)), (0, 0, 0))
        self.assertEqual(len(set(self.adjust("--color", -100).getpixel((2, 2)))), 1)
        red, green, _ = self.adjust("--color", 100).getpixel((2, 2))
        self.assertGreater(red - green, 100)
        contrast = self.adjust("--contrast", 50)
        self.assertGreater(contrast.getpixel((2, 2))[0], 155)
        self.assertLess(contrast.getpixel((2, 2))[1], 85)
        self.assertEqual(self.adjust("--auto").getextrema(), ((0, 255),) * 3)
        self.assertNotEqual(self.adjust("--sharpness", 100).tobytes(), self.open("a.png").tobytes())

    def test_keeps_what_is_see_through(self):
        picture = self.open("a.png").convert("RGBA")
        picture.paste((0, 0, 0, 0), (0, 0, 40, 40))
        picture.save(str(self.dir / "a.png"))
        result = self.adjust("--mirror", "--brightness", 10)
        self.assertEqual([result.getpixel((x, 5))[3] for x in (5, 75)], [255, 0])

    def test_refusals(self):
        self.assertIn("say what to change", self.run_script("adjust_images.py", "a.png", ok=False))
        self.assertIn("must be from", self.run_script("adjust_images.py", "a.png", "--color", 101, ok=False))
        self.assertIn("can't write .gif", self.run_script("adjust_images.py", "a.png", "--flip", "-o", "a.gif", ok=False))
        self.assertEqual(self.names(), ["a.png"])

if __name__ == "__main__":
    unittest.main()
