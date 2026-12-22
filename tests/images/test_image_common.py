import struct
import unittest
import zlib

import tests.helpers  # noqa: F401  (makes the scripts importable)
from tests.images.pictures import chunk, exif, jpeg, part, png, webp

from image_common import (CAMERA_IFD, DATE_TAKEN, ORIENTATION, DamagedImage, find_exif, jpeg_parts, png_parts, read_tags,
                          without_turn)


class ImageCommonTest(unittest.TestCase):
    def test_reads_exif_from_every_type(self):
        for order in "<>":
            block = exif(orientation=6, order=order)
            files = {"jpeg": jpeg(part(0xE0, b"JFIF\0" + bytes(9)), part(0xE1, b"Exif\0\0" + block)),
                     "png": png(chunk(b"eXIf", block)), "tiff": block, "webp": webp((b"VP8 ", b"x"), (b"EXIF", block)),
                     "odd webp": webp((b"EXIF", b"Exif\0\0" + block)), "heic": b"\0\0\0\x18ftypheic..Exif\0\0" + block}
            for name, data in files.items():
                with self.subTest(name, order=order):
                    tags = read_tags(find_exif(data))
                    self.assertEqual(tags[ORIENTATION], 6)
                    self.assertEqual(tags[0x0110], "PhoneCam 9000")
                    self.assertEqual(read_tags(find_exif(data), tags[CAMERA_IFD])[DATE_TAKEN], "2021:03:04 12:00:00")

    def test_without_turn(self):
        for order in "<>":
            block = exif(orientation=6, order=order)
            for data in (jpeg(part(0xE1, b"Exif\0\0" + block)), png(chunk(b"eXIf", block)), webp((b"EXIF", block))):
                changed = without_turn(data)
                self.assertEqual(len(changed), len(data))
                before, after = read_tags(find_exif(data)), read_tags(find_exif(changed))
                self.assertEqual(after, {**before, ORIENTATION: 1})
        for name, start, end in png_parts(without_turn(png(chunk(b"eXIf", block)))):
            if name == b"eXIf":
                changed = without_turn(png(chunk(b"eXIf", block)))
                self.assertEqual(changed[end - 4:end], struct.pack(">I", zlib.crc32(changed[start + 4:end - 4])))
        self.assertEqual(without_turn(jpeg()), jpeg())

    def test_files_without_exif(self):
        for data in (b"", b"text", jpeg(), png(), webp((b"VP8 ", b"x")), b"\0\0\0\x18ftypheic"):
            self.assertIsNone(find_exif(data))
        self.assertEqual(read_tags(None), {})
        self.assertEqual(read_tags(b"nonsense"), {})
        self.assertEqual(read_tags(exif(), "text"), {})

    def test_cut_off_files_never_crash(self):
        block = exif()
        for size in range(len(block)):
            read_tags(block[:size])
        for whole, parts in ((jpeg(part(0xE1, block)), jpeg_parts), (png(), png_parts)):
            for size in range(12, len(whole)):
                with self.assertRaises((DamagedImage, struct.error)):
                    list(parts(whole[:size]))
        with self.assertRaises(DamagedImage):
            find_exif(webp((b"EXIF", block))[:40])

    def test_broken_part_in_a_jpeg(self):
        with self.assertRaises(DamagedImage):
            list(jpeg_parts(b"\xff\xd8nonsense"))
        # Extra FF bytes between parts are allowed.
        self.assertEqual(len(list(jpeg_parts(jpeg(b"\xff\xff" + part(0xFE, b"x"))))), 5)


if __name__ == "__main__":
    unittest.main()
