import itertools
import os
import sys
import unittest
from unittest import mock

from tests.helpers import ScriptTest
from tests.images.pictures import PIL

import carve_images
from video_common import VideoError

try:
    import numpy as np
except ImportError:
    np = None
if PIL:
    from PIL import Image, ImageDraw


# GitHub sets CI. There, a missing package must fail the tests instead of quietly skipping them.
@unittest.skipUnless(PIL and np or os.environ.get("CI"), "Pillow or NumPy is not installed")
class CarveImagesTest(ScriptTest):
    category = "images"

    def setUp(self):
        super().setUp()
        # A soft sky with a checked box in it, which should keep its size.
        picture = Image.new("RGB", (200, 100))
        draw = ImageDraw.Draw(picture)
        for x in range(200):
            draw.line((x, 0, x, 99), fill=(100, 100, 150 + x // 10))
        for index in range(200):  # a checked box, because rows can be taken out of upright stripes unnoticed
            x, y = 120 + index % 20 * 2, 30 + index // 20 * 4 + index % 2 * 2
            draw.rectangle((x, y, x + 1, y + 1), fill=(255, 0, 0))
        picture.save(str(self.dir / "a.png"))

    def open(self, name):
        with Image.open(str(self.dir / name)) as picture:
            picture.load()
        return picture

    def box(self, name):
        """Width and height of what is red."""
        red = np.asarray(self.open(name).convert("RGB"))[:, :, 0] > 180
        return int(red.any(axis=0).sum()), int(red.any(axis=1).sum())

    def test_what_matters_keeps_its_size(self):
        before = self.box("a.png")
        for args, size in ((["--width", 120], (120, 100)), (["--width", 260], (260, 100)), (["--height", 60], (200, 60)),
                           (["--width", 150, "--height", 130], (150, 130))):
            with self.subTest(args):
                self.run_script("carve_images.py", "a.png", *args)
                name = f"a-{size[0]}x{size[1]}.png"
                self.assertEqual(self.open(name).size, size)
                self.assertEqual(self.box(name), before)

    def test_see_through_and_jpeg(self):
        picture = Image.new("RGBA", (60, 40), (0, 255, 0, 0))
        picture.paste((255, 0, 0, 255), (0, 0, 20, 40))
        picture.save(str(self.dir / "clear.png"))
        self.run_script("carve_images.py", "clear.png", "--width", 50)
        self.assertEqual((self.open("clear-50x40.png").mode, self.open("clear-50x40.png").getpixel((49, 5))[3]), ("RGBA", 0))
        self.run_script("carve_images.py", "clear.png", "--width", 50, "-o", "b.jpg")
        self.assertGreater(min(self.open("b.jpg").getpixel((45, 20))), 240)

    def test_seams(self):
        # The cheapest path through this is the column of zeros, wherever it wanders.
        gray = np.full((5, 6), 9, np.float32) * np.array([1, 5, 2, 8, 1, 7], np.float32)
        self.assertEqual(carve_images.find_seam(gray).shape, (5,))
        found = carve_images.seams(np.tile(np.array([0, 0, 0, 50, 90, 10], np.float32), (4, 1)), 2)
        self.assertEqual(found.shape, (4, 2))
        self.assertTrue((found < 3).all())
        for row in found:
            self.assertEqual(len(set(row)), 2)

    def test_no_path_is_cheaper(self):
        # Compared with every possible path through small random pictures.
        random = np.random.RandomState(1)
        for _ in range(20):
            gray = random.randint(0, 99, (4, 5)).astype(np.float32)
            wide = np.pad(gray, ((0, 0), (1, 1)), "edge")

            def cost(path, gray=gray, wide=wide):
                total = 0
                for row, x in enumerate(path):
                    total += abs(wide[row, x + 2] - wide[row, x])
                    if row and path[row - 1] != x:
                        total += abs(gray[row - 1, x] - wide[row, x if path[row - 1] < x else x + 2])
                return total
            paths = [path for path in itertools.product(range(5), repeat=4)
                     if all(abs(a - b) < 2 for a, b in zip(path, path[1:]))]
            self.assertEqual(cost(carve_images.find_seam(gray)), min(map(cost, paths)))

    def test_refusals(self):
        for args, message in (([], "give --width"), (["--width", 200], "200x100 already"), (["--width", 401], "at most twice")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("carve_images.py", "a.png", *args, ok=False))

    def test_says_how_to_install_numpy(self):
        with mock.patch.dict(sys.modules, {"numpy": None}), self.assertRaisesRegex(VideoError, "python3-numpy"):
            carve_images.carve(self.dir / "a.png", None)

if __name__ == "__main__":
    unittest.main()
