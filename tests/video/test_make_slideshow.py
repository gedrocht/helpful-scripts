import struct
import unittest

from tests.video.media import VideoScriptTest, codecs, colors, ffmpeg, mean_volume, probe, sides


class MakeSlideshowTest(VideoScriptTest):
    def setUp(self):
        super().setUp()
        for name, color, size in (("red.png", "red", "300x200"), ("blue 100%d.jpg", "blue", "101x203")):
            made = self.dir / f"new{name[-4:]}"
            ffmpeg("-f", "lavfi", "-i", f"color={color}:s={size}", "-frames:v", 1, "-update", 1, made)
            made.replace(self.dir / name)  # because ffmpeg can't write to a name with a %

    def show(self, *args, **options):
        return self.run_script("make_slideshow.py", *args, "--size", "720p", "-o", "out.mp4", "--overwrite", **options)

    def test_pictures_follow_each_other(self):
        for extra in ([], ["--zoom"], ["--fade", 0]):
            with self.subTest(extra):
                self.show("red.png", "blue 100%d.jpg", "--seconds", 1, *extra)
                result = probe(self.dir / "out.mp4")
                self.assertEqual((result["kinds"], sides(self.dir / "out.mp4")), (["video"], (1280, 720)))
                self.assertAlmostEqual(result["seconds"], 2, delta=0.1)
                (red, _, less_blue), (less_red, _, blue) = (colors(self.dir / "out.mp4", at)[0] for at in (0.5, 1.5))
                self.assertGreater(red, less_blue + 100)
                self.assertGreater(blue, less_red + 100)

    def test_fade(self):
        self.show("red.png", "--seconds", 2)
        start, middle = (colors(self.dir / "out.mp4", at)[0][0] for at in (0, 1))
        self.assertLess(start, 30)
        self.assertGreater(middle, 150)

    def test_music_and_tall(self):
        self.show("red.png", "red.png", "--seconds", 2.5, "--tall", "--music", self.tone)
        self.assertEqual((codecs(self.dir / "out.mp4"), sides(self.dir / "out.mp4")), (["h264", "aac"], (720, 1280)))
        self.assertAlmostEqual(probe(self.dir / "out.mp4")["seconds"], 5, delta=0.1)
        self.assertGreater(mean_volume(self.dir / "out.mp4", 1, 1), -30)
        self.assertLess(mean_volume(self.dir / "out.mp4", 4.8, 0.2), -35)

    def test_photos_are_shown_the_right_way_up(self):
        # Left half red, right half blue, with a note that a quarter turn to the right is needed. So red comes on top.
        ffmpeg("-f", "lavfi", "-i", "color=red:s=200x200", "-f", "lavfi", "-i", "color=blue:s=200x200", "-filter_complex",
               "hstack", "-frames:v", 1, self.dir / "plain.jpg")
        tags = b"Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01\0\x06\0\0\0\0\0\0"
        data = (self.dir / "plain.jpg").read_bytes()
        (self.dir / "turned.jpg").write_bytes(data[:2] + b"\xff\xe1" + struct.pack(">H", len(tags) + 2) + tags + data[2:])
        self.show("turned.jpg", "--seconds", 1, "--fade", 0, "--tall")
        picture = colors(self.dir / "out.mp4", 0.5, 1, 9)
        self.assertGreater(picture[3][0], picture[3][2])
        self.assertGreater(picture[5][2], picture[5][0])
        # The video itself must not ask to be turned again.
        self.assertNotIn("rotat", str(probe(self.dir / "out.mp4")))

    def test_refusals(self):
        self.make({"a.txt": "words", "b.jpg": "no picture"})
        text = self.show("red.png", "a.txt", ok=False)
        self.assertIn("a.txt: ", text)
        self.assertNotIn("Picture 1", text)  # nothing was made before this was noticed
        self.assertIn("b.jpg: ", self.show("b.jpg", ok=False))
        self.assertIn("there is no audio", self.show("red.png", "--music", self.silent, ok=False))
        self.assertNotIn("out.mp4", self.names())

if __name__ == "__main__":
    unittest.main()
