import os
import unittest
from argparse import Namespace

from tests.helpers import ScriptTest
from tests.images.pictures import PIL

import pillow_common
from video_common import VideoError

if PIL:
    from PIL import Image


# GitHub sets CI. There, a missing Pillow must fail the tests instead of quietly skipping them.
@unittest.skipUnless(PIL or os.environ.get("CI"), "Pillow is not installed")
class PillowCommonTest(ScriptTest):
    category = "images"

    def test_every_kind_of_picture_becomes_rgb_or_rgba(self):
        for mode, expected in (("RGB", "RGB"), ("RGBA", "RGBA"), ("L", "RGB"), ("LA", "RGBA"), ("P", "RGB"), ("1", "RGB")):
            with self.subTest(mode):
                Image.new(mode, (4, 3)).save(str(self.dir / "a.png"))
                self.assertEqual(pillow_common.open_picture(self.dir / "a.png").mode, expected)
        Image.new("CMYK", (4, 3)).save(str(self.dir / "a.jpg"))
        self.assertEqual(pillow_common.open_picture(self.dir / "a.jpg").mode, "RGB")
        Image.new("I;16", (4, 3)).save(str(self.dir / "deep.png"))
        with self.assertRaisesRegex(VideoError, "16-bit"):
            pillow_common.open_picture(self.dir / "deep.png")

    def test_the_color_profile_is_kept_only_where_it_fits(self):
        args = Namespace(output=None, overwrite=True)
        for mode, kept in (("RGB", b"profile"), ("L", None)):
            with self.subTest(mode):
                source = self.dir / f"{mode}.png"
                Image.new(mode, (4, 3)).save(str(source), icc_profile=b"profile")
                pillow_common.save_picture(pillow_common.open_picture(source), source, "-new", args, [source])
                with Image.open(str(self.dir / f"{mode}-new.png")) as result:
                    self.assertEqual(result.info.get("icc_profile"), kept)

    def test_background(self):
        self.assertEqual(pillow_common.on_background(Image.new("RGBA", (2, 2), (255, 0, 0, 0)), "blue").getpixel((0, 0)), (0, 0, 255))
        self.assertEqual(pillow_common.on_background(Image.new("RGB", (2, 2), "red")).getpixel((0, 0)), (255, 0, 0))

    def test_too_big_for_webp(self):
        with self.assertRaisesRegex(VideoError, "can't save this picture as WEBP"):
            pillow_common.save_picture(Image.new("RGB", (16500, 1)), self.dir / "a.webp", "-new",
                                       Namespace(output=None, overwrite=False), [])
        self.assertEqual(self.names(), [])


if __name__ == "__main__":
    unittest.main()
