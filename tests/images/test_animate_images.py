import os
import unittest

from tests.helpers import ScriptTest
from tests.images.pictures import PIL

if PIL:
    from PIL import Image, ImageSequence


# GitHub sets CI. There, a missing Pillow must fail the tests instead of quietly skipping them.
@unittest.skipUnless(PIL or os.environ.get("CI"), "Pillow is not installed")
class AnimateImagesTest(ScriptTest):
    category = "images"

    def setUp(self):
        super().setUp()
        for name, color, size in (("1.png", "red", (200, 100)), ("2.jpg", "lime", (100, 100)), ("3.png", "blue", (400, 200))):
            Image.new("RGB", size, color).save(str(self.dir / name))

    def frames(self, name):
        """The size, the color in the middle and at the left edge, and the duration of each picture."""
        with Image.open(str(self.dir / name)) as picture:
            return [(frame.size, *(tuple(int(value > 128) for value in frame.convert("RGB").getpixel(place))
                                   for place in ((frame.width // 2, 20), (2, 20))), frame.info.get("duration"))
                    for frame in ImageSequence.Iterator(picture)], picture.info.get("loop")

    def test_gif(self):
        self.run_script("animate_images.py", "1.png", "2.jpg", "3.png", "--seconds", 0.2)
        frames, loop = self.frames("1-animated.gif")
        red, green, blue, white = (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1)
        self.assertEqual(frames, [((200, 100), red, red, 200), ((200, 100), green, white, 200), ((200, 100), blue, blue, 200)])
        self.assertEqual(loop, 0)

    def test_webp_bounce_and_width(self):
        self.run_script("animate_images.py", "1.png", "2.jpg", "3.png", "--bounce", "--width", 100, "--loop", "once", "-o", "a.webp")
        frames, loop = self.frames("a.webp")
        self.assertEqual([frame[1] for frame in frames], [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 0)])
        self.assertEqual((frames[0][0], loop), ((100, 50), 1))
        self.run_script("animate_images.py", "1.png", "2.jpg", "--loop", "once", "-o", "once.gif")
        self.assertIsNone(self.frames("once.gif")[1])

    def test_refusals(self):
        self.make({"a.png": "no picture"})
        for args, message in ((["1.png"], "at least two"), (["1.png", "a.png"], "a.png: can't read"),
                              (["1.png", "2.jpg", "-o", "a.mp4"], "must end in .gif or .webp")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("animate_images.py", *args, ok=False))

if __name__ == "__main__":
    unittest.main()
