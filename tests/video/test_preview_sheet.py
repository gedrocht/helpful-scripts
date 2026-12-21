import unittest

from tests.video.media import VideoScriptTest, ffmpeg, probe


class PreviewSheetTest(VideoScriptTest):
    def test_preview_sheet(self):
        text = self.run_script("preview_sheet.py", self.clip, "--columns", 3, "--rows", 2, "-o", "a%d.jpg")
        self.assertIn("Row 1 0.5s 1.5s 2.5s", text)
        self.assertIn("Row 2 3.5s 4.5s 5.5s", text)
        (self.dir / "a%d.jpg").rename(self.dir / "sheet.jpg")  # ffprobe would take %d for a number
        self.assertEqual(probe(self.dir / "sheet.jpg")["streams"][0]["width"], 3 * 320 + 2 * 6 + 12)

    def test_preview_when_sound_outlasts_the_picture(self):
        source = self.dir / "long.mkv"
        ffmpeg("-i", self.silent, "-f", "lavfi", "-t", 8, "-i", "anullsrc", "-c:v", "copy", source)
        self.assertIn("picture ends", self.run_script("preview_sheet.py", source))

    def test_needs_a_picture(self):
        self.assertIn("no video", self.run_script("preview_sheet.py", self.tone, ok=False))


    def test_refuses_a_sheet_that_is_too_big_for_jpeg(self):
        source = self.dir / "tall.mkv"
        ffmpeg("-f", "lavfi", "-i", "color=red:s=90x160:d=1", source)
        options = ["--columns", 1, "--rows", 20, "--width", 1920]
        self.assertIn("JPEG allows 65500", self.run_script("preview_sheet.py", source, *options, ok=False))


if __name__ == "__main__":
    unittest.main()
