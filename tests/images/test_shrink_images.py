import os
import sys
import unittest
from unittest import mock

from tests.helpers import ScriptTest
from tests.images.pictures import PIL, exif

import shrink_images
from video_common import VideoError

if PIL:
    from PIL import Image


# GitHub sets CI. There, a missing Pillow must fail the tests instead of quietly skipping them.
@unittest.skipUnless(PIL or os.environ.get("CI"), "Pillow is not installed")
class ShrinkImagesTest(ScriptTest):
    category = "images"

    def save(self, name, picture=None, **options):
        """Save a test picture, by default 600x300 with smooth colors on the left and noise on the right."""
        if picture is None:
            picture = Image.new("RGB", (600, 300))
            picture.paste(Image.radial_gradient("L").resize((300, 300)).convert("RGB"), (0, 0))
            picture.paste(Image.effect_noise((300, 300), 60).convert("RGB"), (300, 0))
        picture.save(str(self.dir / name), **options)
        return self.dir / name

    def open(self, name):
        with Image.open(str(self.dir / name)) as picture:
            picture.load()
        return picture

    def test_shrinks_every_type(self):
        for ending, kind in (("jpg", "JPEG"), ("png", "PNG"), ("webp", "WEBP")):
            with self.subTest(ending):
                self.save(f"a.{ending}")
                self.assertIn("200x100", self.run_script("shrink_images.py", f"a.{ending}", "--max-size", 200))
                picture = self.open(f"a-small.{ending}")
                self.assertEqual((picture.size, picture.format), ((200, 100), kind))

    def test_turns_phone_photos_and_drops_the_details(self):
        self.save("a.jpg", exif=b"Exif\0\0" + exif(orientation=6), quality=95, comment=b"SECRET")
        self.run_script("shrink_images.py", "a.jpg", "--max-size", 200)
        picture = self.open("a-small.jpg")
        self.assertEqual(picture.size, (100, 200))
        for hidden in (b"PhoneCam", b"SECRET"):
            self.assertNotIn(hidden, (self.dir / "a-small.jpg").read_bytes())
        # Turned clockwise, so what was on the left is now at the top. The noise is brighter than the dark corner.
        self.assertLess(picture.convert("L").getpixel((50, 50)), 60)

    def test_transparency(self):
        picture = Image.new("RGBA", (400, 400), (255, 0, 0, 0))
        picture.paste((0, 0, 255, 255), (0, 0, 200, 400))
        self.save("a.png", picture)
        self.run_script("shrink_images.py", "a.png", "--max-size", 100)
        small = self.open("a-small.png")
        self.assertEqual((small.mode, small.getpixel((90, 50))[3], small.getpixel((10, 50))),
                         ("RGBA", 0, (0, 0, 255, 255)))
        # The hidden red must not show at the edge.
        self.assertLess(max(small.getpixel((x, 50))[0] for x in range(45, 55) if small.getpixel((x, 50))[3]), 10)
        self.run_script("shrink_images.py", "a.png", "--format", "jpg")
        self.assertGreater(min(self.open("a-small.jpg").getpixel((390, 200))), 245)

    def test_other_color_types(self):
        for mode in ("L", "P", "1", "LA", "CMYK"):
            for ending in ("jpg", "png", "webp"):
                with self.subTest(mode, ending=ending):
                    name = f"{mode}.{'jpg' if mode == 'CMYK' else 'png'}"
                    source = Image.radial_gradient("L").convert("RGB")
                    self.save(name, source.convert("L").convert(mode) if mode == "LA" else source.convert(mode))
                    self.run_script("shrink_images.py", name, "--max-size", 100, "-o", f"{mode}-out.{ending}")
                    self.assertEqual(self.open(f"{mode}-out.{ending}").size, (100, 100))
                    # Dark in the middle and light in the corner, also after the change.
                    small = self.open(f"{mode}-out.{ending}").convert("RGB").convert("L")
                    self.assertLess(small.getpixel((50, 50)) + 100, small.getpixel((2, 2)))

    def test_keeps_the_color_profile(self):
        from PIL import ImageCms
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        self.save("a.png", icc_profile=profile)
        self.run_script("shrink_images.py", "a.png", "--format", "jpg", "--max-size", 100)
        self.assertEqual(self.open("a-small.jpg").info["icc_profile"], profile)

    def test_never_makes_pictures_bigger(self):
        self.save("a.jpg", quality=20)
        self.assertIn("already small", self.run_script("shrink_images.py", "a.jpg", "--quality", 90, ok=False))
        self.assertEqual(self.names(), ["a.jpg"])
        self.run_script("shrink_images.py", "a.jpg", "--max-size", 0, "--format", "png")
        self.assertEqual(self.open("a-small.png").size, (600, 300))

    def test_skips_its_own_results(self):
        self.save("a.png")
        self.run_script("shrink_images.py", "a.png", "--max-size", 100)
        (self.dir / "out").mkdir()
        self.run_script("shrink_images.py", "a.png", "a-small.png", "--max-size", 100, "-o", "out")
        self.assertEqual(self.names(), ["a-small.png", "a.png", "out/a-small.png"])

    def test_other_types_become_jpeg(self):
        self.save("a.bmp")
        self.run_script("shrink_images.py", "a.bmp")
        self.assertEqual(self.open("a-small.jpg").format, "JPEG")

    def test_explains_problems(self):
        frames = [Image.new("RGB", (20, 20), color) for color in ("red", "blue")]
        self.save("moving.gif", frames[0], save_all=True, append_images=frames[1:])
        self.save("deep.png", Image.new("I;16", (20, 20), 60000))
        self.save("wide.png", Image.new("L", (17000, 2)))
        broken = self.save("broken.jpg")
        broken.write_bytes(broken.read_bytes()[:-9000])
        self.save("fine.png")
        for text, args in (("animated", ["moving.gif"]), ("16-bit", ["deep.png"]), ("can't read", ["broken.jpg"]),
                           ("not found", ["missing.png"]), ("can't write .gif", ["fine.png", "-o", "a.gif"]),
                           ("can't save", ["wide.png", "--max-size", 0, "--format", "webp"])):
            with self.subTest(text):
                self.assertIn(text, self.run_script("shrink_images.py", *args, ok=False))
        self.assertEqual(len(self.names()), 5)

    def test_says_how_to_install_pillow(self):
        with mock.patch.dict(sys.modules, {"PIL": None}), self.assertRaisesRegex(VideoError, "python3-pil"):
            shrink_images.load(self.dir / "a.jpg")


if __name__ == "__main__":
    unittest.main()
