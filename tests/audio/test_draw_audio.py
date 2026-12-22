import contextlib
import io
import unittest
from unittest import mock

from tests.audio.recordings import AudioScriptTest
from tests.images.pictures import exif
from tests.video.media import colors, ffmpeg, probe, sides

import draw_audio


class DrawAudioTest(AudioScriptTest):
    def test_pictures(self):
        for style in ("waveform", "spectrogram"):
            with self.subTest(style):
                self.run_script("draw_audio.py", style, self.tone, "--width", 300, "--height", 101, "-o", self.dir)
                picture = self.dir / f"tone-{style}.png"
                self.assertEqual(sides(picture), (300, 100))
                self.assertGreater(max(map(sum, colors(picture, 0, 30, 10))), 150)

    def test_videos(self):
        for style in ("wave", "bars", "circle"):
            with self.subTest(style):
                self.run_script("draw_audio.py", style, self.tone, "--width", 320, "--height", 180, "-o", self.dir)
                result = probe(self.dir / f"tone-{style}.mp4")
                self.assertEqual(result["kinds"], ["video", "audio"])
                self.assertAlmostEqual(result["seconds"], 3, delta=0.3)
                self.assertGreater(max(map(sum, colors(self.dir / f"tone-{style}.mp4", 1.5, 32, 18))), 30)  # a thin line for the circle

    def test_colors_and_background(self):
        ffmpeg("-f", "lavfi", "-i", "color=blue:s=50x90", "-frames:v", 1, self.dir / "back.png")
        self.run_script("draw_audio.py", "waveform", self.tone, "--color", "red", "--background", "back.png", "--width", 100,
                        "--height", 100, "-o", "a.png")
        picture = colors(self.dir / "a.png", 0, 1, 25)
        self.assertGreater(picture[12][0], picture[12][2])  # red in the middle
        self.assertGreater(picture[0][2], 200)  # and blue at the top
        self.assertLess(picture[0][0], 10)  # without a trace of the drawing
        self.run_script("draw_audio.py", "waveform", self.tone, "--color", "black", "-o", "b.png")
        self.assertGreater(min(colors(self.dir / "b.png", 0, 1, 25)[0]), 240)  # black on white
        self.run_script("draw_audio.py", "bars", self.tone, "--background", "back.png", "--width", 100, "--height", 100,
                        "-o", "c.mp4")
        self.assertAlmostEqual(probe(self.dir / "c.mp4")["seconds"], 3, delta=0.3)
        self.assertGreater(colors(self.dir / "c.mp4", 1, 5, 5)[4][2], 180)

    def test_a_gif_as_background(self):
        ffmpeg("-f", "lavfi", "-i", "color=blue:s=50x90", "-frames:v", 1, self.dir / "back.gif")
        self.run_script("draw_audio.py", "bars", self.tone, "--background", "back.gif", "--width", 100, "--height", 100,
                        "-o", "c.mp4")
        self.assertAlmostEqual(probe(self.dir / "c.mp4")["seconds"], 3, delta=0.3)
        self.assertGreater(colors(self.dir / "c.mp4", 1, 5, 5)[4][2], 180)

    def test_long_recordings_are_made_smaller_for_a_picture(self):
        media = draw_audio.Media(self.tone)
        self.assertEqual(draw_audio.for_picture(media), "")
        with mock.patch("draw_audio.MOST_SAMPLES", 3 * 8000):
            self.assertRegex(draw_audio.for_picture(media), r"^aformat=channel_layouts=mono,aresample=(7\d|80)\d\d,asetnsamples=n=8192:p=0,$")
            for style in ("waveform", "spectrogram"):
                target = self.dir / f"{style}.png"
                with mock.patch("sys.argv", ["draw_audio.py", style, str(self.tone), "-o", str(target)]), \
                        contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())):
                    draw_audio.main()
                self.assertGreater(max(map(sum, colors(target, 0, 30, 10))), 150)

    def test_a_phone_photo_is_shown_upright(self):
        ffmpeg("-f", "lavfi", "-i", "color=red:s=100x80", "-f", "lavfi", "-i", "color=blue:s=100x80", "-filter_complex",
               "hstack", "-frames:v", 1, self.dir / "a.jpg")
        data, tags = (self.dir / "a.jpg").read_bytes(), b"Exif\0\0" + exif(orientation=6)
        (self.dir / "a.jpg").write_bytes(data[:2] + b"\xff\xe1" + (len(tags) + 2).to_bytes(2, "big") + tags + data[2:])
        self.run_script("draw_audio.py", "wave", self.tone, "--background", "a.jpg", "--width", 80, "--height", 200, "-o", "a.mp4")
        picture = colors(self.dir / "a.mp4", 1, 1, 9)
        self.assertGreater(picture[0][0], picture[0][2])  # red at the top
        self.assertGreater(picture[8][2], picture[8][0])
        self.assertNotIn("rotat", str(probe(self.dir / "a.mp4")))

    def test_sound_of_a_video(self):
        self.run_script("draw_audio.py", "waveform", self.clip, "-o", "a.jpg")
        self.assertEqual(sides(self.dir / "a.jpg"), (1280, 720))

    def test_refusals(self):
        self.make({"words.png": "words"})
        for args, message in ((["waveform", self.silent], "there is no audio"), (["wave", self.tone, "-o", "a.png"], "must end in"),
                              (["waveform", self.tone, "-o", "a.mp4"], "must end in"), (["cube", self.tone], "invalid choice"),
                              (["spectrogram", self.tone, "--background", "words.png", "-o", "a.png"], "can't have a --background"),
                              (["waveform", self.tone, "--background", "words.png", "-o", "a.png"], "words.png")):
            with self.subTest(message):
                target = [] if "-o" in args else ["-o", self.dir]
                self.run_script("draw_audio.py", *args, *target, ok=False) if message == "words.png" else self.assertIn(
                    message, self.run_script("draw_audio.py", *args, *target, ok=False))

if __name__ == "__main__":
    unittest.main()
