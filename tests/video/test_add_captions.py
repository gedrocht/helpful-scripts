import argparse
import unittest

from tests.video.media import VideoScriptTest, codecs, colors, ffmpeg, probe

from add_captions import language, one_caption, srt_time

SRT = "1\n00:00:01,000 --> 00:00:02,000\nHello\n"


class AddCaptionsTest(VideoScriptTest):
    def setUp(self):
        super().setUp()
        ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180:r=10:d=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               self.dir / "a.mp4")

    def rows(self, at, path="out.mp4"):
        """Which of the top, middle and bottom of the picture isn't black at a time."""
        picture = colors(self.dir / path, at, 32, 18)
        return [name for name, start in (("top", 0), ("middle", 192), ("bottom", 384))
                if max(map(sum, picture[start:start + 192])) > 60]

    def caption(self, *args, **options):
        return self.run_script("add_captions.py", "a.mp4", *args, "-o", "out.mp4", "--overwrite", **options)

    def test_shows_a_file_at_its_times(self):
        # With and without a mark at the start, with the line endings of Windows, and with letters from before Unicode.
        for name, data in (("a.srt", SRT.encode()), ("b.srt", b"\xef\xbb\xbf" + SRT.replace("\n", "\r\n").encode()),
                           ("c.srt", SRT.encode("utf-16")), ("d.srt", SRT.replace("Hello", "Caf\xe9").encode("cp1252")),
                           ("it's, [e]; %d.vtt", b"WEBVTT\n\n00:01.000 --> 00:02.000\nHello\n")):
            with self.subTest(name):
                (self.dir / name).write_bytes(data)
                self.caption("--captions", name)
                self.assertEqual([self.rows(at) for at in (0.5, 1.5, 2.5)], [[], ["bottom"], []])

    def test_text(self):
        for position in ("top", "middle", "bottom"):
            self.caption("--text", "It's 100%: [a], (b); c\\nsecond line", "--start", 1, "--end", 2, "--position", position)
            self.assertEqual([self.rows(at) for at in (0.5, 1.5, 2.5)], [[], [position], []])
        self.caption("--text", "always")
        self.assertEqual([self.rows(at) for at in (0, 2.8)], [["bottom"], ["bottom"]])

    def test_look(self):
        def color(*args):
            self.caption("--text", "MMMMMM", "--size", "large", *args)
            picture = colors(self.dir / "out.mp4", 1, 64, 36)
            return max(picture, key=sum)
        red, green, blue = color("--color", "yellow")
        self.assertGreater(min(red, green), blue + 50)
        red, green, blue = color("--color", "cyan")
        self.assertGreater(min(green, blue), red + 50)
        self.assertGreater(sum(color("--color", "black", "--box")), 200)  # a light box

    def test_switchable(self):
        self.make({"a.srt": SRT, "a.ass": "[Script Info]\nScriptType: v4.00+\n\n[Events]\nFormat: Layer, Start, End, "
                   "Style, Name, MarginL, MarginR, MarginV, Effect, Text\nDialogue: 0,0:00:01.00,0:00:02.00,Default,,"
                   "0,0,0,,Hello\n"})
        self.caption("--captions", "a.srt", "--switchable", "--language", "ger")
        self.assertEqual(codecs(self.dir / "out.mp4"), ["h264", "mov_text"])
        self.assertEqual(probe(self.dir / "out.mp4")["streams"][1]["tags"]["language"], "ger")
        for name, codec in (("a.srt", "subrip"), ("a.ass", "ass")):
            self.run_script("add_captions.py", "a.mp4", "--captions", name, "--switchable", "-o", "a.mkv", "--overwrite")
            self.assertEqual(codecs(self.dir / "a.mkv"), ["h264", codec])
        # Not every type can be copied into an MP4 file.
        ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180:r=10:d=1", "-f", "lavfi", "-i", "sine=d=1", "-c:v", "libvpx-vp9",
               "-c:a", "libopus", self.dir / "b.webm")
        self.run_script("add_captions.py", "b.webm", "--captions", "a.srt", "--switchable")
        self.assertEqual(codecs(self.dir / "b-captions.mkv"), ["vp9", "opus", "subrip"])
        self.caption("--captions", "a.ass")
        self.assertEqual(self.rows(1.5), ["bottom"])

    def test_refusals(self):
        self.make({"a.txt": SRT, "empty.srt": "", "words.srt": "just words"})
        for args, message in (([], "required"), (["--captions", "a.txt"], "must be an .srt"),
                              (["--captions", "missing.srt"], "file not found"),
                              (["--captions", "empty.srt"], "there are no captions"),
                              (["--captions", "words.srt"], "there are no captions"), (["--text", " "], "the text is empty"),
                              (["--text", "a {b} c"], "can't show {"),
                              (["--text", "a", "--start", 5], "must be after"),
                              (["--text", "a", "--switchable", "--language", "English"], "three letters")):
            with self.subTest(args):
                self.assertIn(message, self.caption(*args, ok=False))
        self.assertNotIn("out.mp4", self.names())


class HelpersTest(unittest.TestCase):
    def test_times(self):
        self.assertEqual([srt_time(value) for value in (0, 90.5, 3661.0019)],
                         ["00:00:00,000", "00:01:30,500", "01:01:01,002"])

    def test_a_long_caption_is_cut_into_parts(self):
        self.assertEqual(one_caption("hi", 0, 3601.5), "1\n00:00:00,000 --> 00:30:00,000\nhi\n\n2\n00:30:00,000 --> "
                         "01:00:00,000\nhi\n\n3\n01:00:00,000 --> 01:00:01,500\nhi\n")

    def test_language(self):
        self.assertEqual(language("eng"), "eng")
        with self.assertRaises(argparse.ArgumentTypeError):
            language("en")

if __name__ == "__main__":
    unittest.main()
