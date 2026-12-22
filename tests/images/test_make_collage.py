import os
import unittest

from tests.helpers import ScriptTest
from tests.images.pictures import PIL

if PIL:
    from PIL import Image


# GitHub sets CI. There, a missing Pillow must fail the tests instead of quietly skipping them.
@unittest.skipUnless(PIL or os.environ.get("CI"), "Pillow is not installed")
class MakeCollageTest(ScriptTest):
    category = "images"

    def setUp(self):
        super().setUp()
        for name, color, size in (("1.png", "red", (300, 200)), ("2.jpg", "lime", (100, 200)), ("3.png", "blue", (50, 50)),
                                  ("4.png", "yellow", (400, 100)), ("5.png", "cyan", (90, 90))):
            Image.new("RGB", size, color).save(str(self.dir / name))
        self.files = ["1.png", "2.jpg", "3.png", "4.png", "5.png"]

    def open(self, name):
        with Image.open(str(self.dir / name)) as picture:
            picture.load()
        return picture

    def test_grid(self):
        self.assertIn("(640x430)", self.run_script("make_collage.py", *self.files, "--width", 640))
        picture = self.open("1-collage.png")
        self.assertEqual(picture.size, (640, 430))  # two rows of three squares of 200
        self.assertEqual([picture.getpixel(place) for place in ((110, 110), (530, 110), (110, 320), (320, 320), (530, 320), (3, 3))],
                         [(255, 0, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), (255, 255, 255), (255, 255, 255)])

    def test_rows_show_whole_pictures(self):
        self.run_script("make_collage.py", *self.files, "--layout", "rows", "--columns", 3, "--width", 600, "--gap", 0,
                        "--background", "black")
        picture = self.open("1-collage.png")
        self.assertEqual(picture.width, 600)
        found = {color for _, color in picture.getcolors(100000)}
        self.assertNotIn((0, 0, 0), found)  # without gaps, everything is covered
        row = [picture.getpixel((x, 5)) for x in range(600)]
        self.assertAlmostEqual(row.count((255, 0, 0)), 450, delta=2)  # 3:2 beside 1:2

    def test_columns_and_one_picture(self):
        self.run_script("make_collage.py", *self.files, "--columns", 1, "--width", 100, "--gap", 0, "-o", "a.png")
        self.assertEqual(self.open("a.png").size, (100, 500))
        self.run_script("make_collage.py", "1.png", "--columns", 9, "-o", "b.png")
        self.assertEqual(self.open("b.png").size, (2000, 2000))

    def test_refusals(self):
        self.make({"a.png": "no picture"})
        self.assertIn("a.png: can't read", self.run_script("make_collage.py", "1.png", "a.png", ok=False))
        text = self.run_script("make_collage.py", *self.files, "--width", 100, "--gap", 90, ok=False)
        self.assertIn("no room left", text)
        text = self.run_script("make_collage.py", *self.files, "--layout", "rows", "--width", 100, "--gap", 500, ok=False)
        self.assertIn("no room left", text)
        for layout in ("grid", "rows"):
            text = self.run_script("make_collage.py", *["1.png"] * 5, "--layout", layout, "--columns", 1, "--width", 15000, ok=False)
            self.assertIn("too big", text)
        self.assertIn("would replace", self.run_script("make_collage.py", "1.png", "2.jpg", "-o", "2.jpg", "--overwrite", ok=False))

if __name__ == "__main__":
    unittest.main()
