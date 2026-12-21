import io
import unittest

from tests.helpers import ScriptTest
from tests.images.pictures import PICTURE, PIL, chunk, exif, jpeg, part, png, webp

from image_common import ORIENTATION, find_exif, read_tags
from remove_photo_info import clean_jpeg, clean_png, clean_webp


class RemovePhotoInfoTest(ScriptTest):
    category = "images"

    def test_jpeg(self):
        colors = part(0xE2, b"ICC_PROFILE\0\x01\x01profile") + part(0xEE, b"Adobe\0d\0\0\0\0\x01")
        data = jpeg(part(0xE0, b"JFIF\0\x01\x01\0\0\x01\0\x01\x01\x01rgb"), part(0xE1, b"Exif\0\0" + exif(orientation=6)),
                    part(0xE1, b"http://ns.adobe.com/xap/1.0/\0<x exif:GPSLatitude='48'/>"),
                    part(0xED, b"Photoshop"), colors, part(0xFE, b"hello"), part(0xE5, b"maker"), after=b"video")
        result, found = clean_jpeg(data)
        self.assertEqual(set(found), {"location", "camera", "date taken", "editing details", "captions", "comment",
                                      "other data", "data after the picture"})
        self.assertTrue(result.endswith(colors + PICTURE + b"\xff\xd9"))
        tags = read_tags(find_exif(result))
        self.assertEqual(tags, {ORIENTATION: 6})
        self.assertNotIn(b"rgb", result)
        self.assertEqual(clean_jpeg(result), (result, []))

    def test_a_clean_jpeg_stays_the_same(self):
        self.assertEqual(clean_jpeg(jpeg()), (jpeg(), []))
        upright = jpeg(part(0xE1, b"Exif\0\0" + exif(orientation=1, taken=None, place=False)))
        self.assertEqual(clean_jpeg(upright), (jpeg(), ["camera"]))

    def test_unusual_hidden_data_is_reported_and_removed(self):
        small = exif(orientation=1, taken=None, place=False)
        preview = b"II*\0" + bytes([8, 0, 0, 0, 1, 0, 0x12, 1, 3, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]) + b"SECRET"
        for name, parts in {"preview": [(0xE1, b"Exif\0\0" + preview)], "broken": [(0xE1, b"Exif\0\0SECRET")],
                            "second": [(0xE1, b"Exif\0\0" + small), (0xE1, b"Exif\0\0SECRET")],
                            "reserved": [(0xF5, b"SECRET")]}.items():
            with self.subTest(name):
                result, found = clean_jpeg(jpeg(*(part(*each) for each in parts)))
                self.assertEqual(result, jpeg())
                self.assertIn("other", " ".join(found))
        self.assertEqual(clean_png(png(chunk(b"ABCD", b"SECRET"))), (png(), ["other data"]))
        self.assertIn("other data", clean_png(png(chunk(b"eXIf", small), chunk(b"eXIf", b"SECRET")))[1])
        self.assertIn("other data", clean_webp(webp((b"VP8 ", b"x"), (b"EXIF", small), (b"EXIF", b"SECRET")))[1])
        self.assertEqual(clean_webp(webp((b"VP8 ", b"x")) + b"SECRET"),
                         (webp((b"VP8 ", b"x")), ["data after the picture"]))

    def test_png(self):
        kept = chunk(b"gAMA", b"\0\0\xb1\x8f")
        data = png(chunk(b"eXIf", exif(orientation=3)), kept, chunk(b"tEXt", b"Author\0Me"), chunk(b"tIME", bytes(7)),
                   chunk(b"prVt", b"x"), after=b"more")
        result, found = clean_png(data)
        self.assertEqual(set(found), {"location", "camera", "date taken", "text", "date changed", "other data",
                                      "data after the picture"})
        self.assertEqual(read_tags(find_exif(result)), {ORIENTATION: 3})
        self.assertIn(kept, result)
        self.assertEqual(clean_png(result), (result, []))
        self.assertEqual(clean_png(png()), (png(), []))

    def test_webp(self):
        header = bytes([0x2C]) + bytes(9)  # says there are a color profile, Exif and XMP
        data = webp((b"VP8X", header), (b"ICCP", b"abc"), (b"VP8 ", b"picture"), (b"EXIF", exif(orientation=1)),
                    (b"XMP ", b"<x GPSLatitude>"), (b"ODD ", b"x"))
        result, found = clean_webp(data)
        self.assertEqual(set(found), {"location", "camera", "date taken", "editing details", "other data"})
        self.assertEqual(result, webp((b"VP8X", bytes([0x20]) + bytes(9)), (b"ICCP", b"abc"), (b"VP8 ", b"picture")))
        turned, _ = clean_webp(webp((b"VP8X", header), (b"VP8 ", b"x"), (b"EXIF", exif(orientation=8))))
        self.assertEqual(read_tags(find_exif(turned)), {ORIENTATION: 8})

    @unittest.skipUnless(PIL, "Pillow is not installed")
    def test_real_pictures_look_exactly_the_same(self):
        from PIL import Image
        picture = Image.radial_gradient("L").convert("RGB")
        for kind, options, cleaner in (("JPEG", {}, clean_jpeg), ("JPEG", {"progressive": True}, clean_jpeg),
                                       ("PNG", {}, clean_png), ("WEBP", {}, clean_webp)):
            with self.subTest(kind, **options):
                file = io.BytesIO()
                picture.save(file, kind, exif=b"Exif\0\0" + exif(orientation=6), **options)
                before = Image.open(file)
                result, found = cleaner(file.getvalue())
                after = Image.open(io.BytesIO(result))
                self.assertIn("location", found)
                self.assertEqual(after.tobytes(), before.tobytes())
                self.assertNotIn(b"PhoneCam", result)

    def test_check_changes_nothing(self):
        path = self.dir / "a.jpg"
        path.write_bytes(jpeg(part(0xE1, b"Exif\0\0" + exif())))
        self.assertIn("a.jpg: location, camera, date taken", self.run_script("remove_photo_info.py", path, "--check"))
        self.assertEqual(self.names(), ["a.jpg"])

    def test_saves_a_copy(self):
        for name, data in {"a.jpg": jpeg(part(0xE1, b"Exif\0\0" + exif())), "b.png": png()}.items():
            (self.dir / name).write_bytes(data)
        text = self.run_script("remove_photo_info.py", "a.jpg", "b.png")
        self.assertIn("removed location, camera, date taken", text)
        self.assertIn("nothing hidden to remove", text)
        self.assertEqual(self.names(), ["a-clean.jpg", "a.jpg", "b-clean.png", "b.png"])
        self.assertEqual((self.dir / "a-clean.jpg").read_bytes(), jpeg())
        self.run_script("remove_photo_info.py", "a.jpg", ok=False)  # the copy is there already

    def test_skips_its_own_results(self):
        (self.dir / "a.jpg").write_bytes(jpeg())
        self.run_script("remove_photo_info.py", "a.jpg")
        (self.dir / "out").mkdir()
        self.assertIn("Skipped", self.run_script("remove_photo_info.py", "a.jpg", "a-clean.jpg", "-o", "out"))
        self.assertEqual(self.names(), ["a-clean.jpg", "a.jpg", "out/a-clean.jpg"])

    def test_check_looks_at_results_too(self):
        (self.dir / "a.jpg").write_bytes(jpeg(part(0xFE, b"hello")))
        self.run_script("remove_photo_info.py", "a.jpg")
        self.assertIn("a-clean.jpg: nothing hidden", self.run_script("remove_photo_info.py", "a.jpg", "a-clean.jpg", "--check"))

    def test_does_not_pretend_to_convert(self):
        for name in ("a.jpg", "wrong.png"):
            (self.dir / name).write_bytes(jpeg())
        self.assertIn("must end in .jpg", self.run_script("remove_photo_info.py", "a.jpg", "-o", "b.png", ok=False))
        self.run_script("remove_photo_info.py", "wrong.png")
        self.assertEqual(self.names(), ["a.jpg", "wrong-clean.png", "wrong.png"])

    def test_explains_problems(self):
        self.make({"a.txt": "text"})
        (self.dir / "cut.jpg").write_bytes(jpeg()[:-8])
        for text, name in (("not a JPEG", "a.txt"), ("not found", "missing.jpg"), ("cut off", "cut.jpg")):
            self.assertIn(text, self.run_script("remove_photo_info.py", name, ok=False))
        self.assertEqual(self.names(), ["a.txt", "cut.jpg"])


if __name__ == "__main__":
    unittest.main()
