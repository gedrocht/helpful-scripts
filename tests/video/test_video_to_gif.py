import shutil
import subprocess
import unittest

from tests.video.media import VideoScriptTest, colors, ffmpeg, probe


class VideoToGifTest(VideoScriptTest):
    def test_gif(self):
        out = self.dir / "a.gif"
        self.run_script("video_to_gif.py", self.clip, "--start", 1, "--end", "0:03", "--width", 200, "-o", out)
        info = probe(out)
        self.assertEqual(info["streams"][0]["width"], 200)
        self.assertAlmostEqual(info["seconds"], 2, delta=0.15)

    def test_speed_and_bounce(self):
        for args, seconds in ((["--speed", 2], 1), (["--speed", 0.5], 4), (["--bounce"], 4), (["--bounce", "--speed", 4], 1)):
            with self.subTest(args):
                self.run_script("video_to_gif.py", self.clip, "--end", 2, *args, "-o", "a.gif", "--overwrite")
                self.assertAlmostEqual(probe(self.dir / "a.gif")["seconds"], seconds, delta=0.2)
        self.run_script("video_to_gif.py", self.clip, "--end", 2, "--bounce", "-o", "b.gif")
        first, last = (colors(self.dir / "b.gif", at, 32, 18) for at in (0, 3.8))
        self.assertLess(max(abs(a - b) for one, two in zip(first, last) for a, b in zip(one, two)), 90)
        text = self.run_script("video_to_gif.py", self.clip, "--bounce", "--fps", 50, "--width", 4096, "--speed", 0.1, "-o",
                               "c.gif", ok=False)
        self.assertIn("hold every picture in memory", text)

    def test_colors_and_dither(self):
        sizes = {}
        for name, args in {"many": [], "few": ["--colors", 4], "none": ["--dither", "none"],
                           "smooth": ["--dither", "smooth"]}.items():
            self.run_script("video_to_gif.py", self.clip, "--end", 1, *args, "-o", f"{name}.gif")
            sizes[name] = (self.dir / f"{name}.gif").stat().st_size
        self.assertLess(sizes["few"], sizes["many"])
        self.assertEqual(len(set(sizes.values())), 4)

    def test_gif_fits_size(self):
        out = self.dir / "a.gif"
        self.run_script("video_to_gif.py", self.clip, "--end", 2, "--max-mb", 0.15, "-o", out)
        self.assertLessEqual(out.stat().st_size, 150000)

    def test_gif_odd_size_without_sound(self):
        self.run_script("video_to_gif.py", self.silent, "-o", self.dir)
        self.assertTrue((self.dir / "silent.gif").is_file())

    def test_wide_pixels_keep_their_shape(self):
        source = self.dir / "wide.mkv"
        ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x240:d=1", "-vf", "setsar=2", "-c:v", "libx264", source)
        self.run_script("video_to_gif.py", source, "--width", 320)
        stream = probe(self.dir / "wide.gif")["streams"][0]
        self.assertEqual((stream["width"], stream["height"]), (320, 120))

    def test_gif_without_a_picture_explains_itself(self):
        self.assertIn("no picture", self.run_script("video_to_gif.py", self.clip, "--start", 5.995, "-o", self.dir, ok=False))

    def test_rotated_video_keeps_its_shape(self):
        source = self.dir / "phone.mp4"
        if not self.make_rotated(source):
            self.skipTest("this ffmpeg can't mark a video as rotated")
        self.run_script("video_to_gif.py", source, "--width", 4096)
        stream = probe(self.dir / "phone.gif")["streams"][0]
        self.assertEqual((stream["width"], stream["height"]), (360, 640))

    def make_rotated(self, target):
        """Mark the clip as filmed sideways. ffmpeg changed how to do that in version 6."""
        for before, after in ((["-display_rotation", 90], []), ([], ["-metadata:s:v:0", "rotate=90"])):
            try:
                ffmpeg(*before, "-i", self.clip, "-t", 1, "-an", "-c", "copy", *after, target)
            except subprocess.CalledProcessError:
                continue
            return True
        return False

    def test_loops_once_or_forever(self):
        for loop, marked in (("forever", True), ("once", False)):
            with self.subTest(loop):
                self.run_script("video_to_gif.py", self.silent, "--loop", loop, "--overwrite", "-o", "a.gif")
                # Only a GIF that repeats has this block.
                self.assertEqual(b"NETSCAPE2.0" in (self.dir / "a.gif").read_bytes(), marked)

    def test_gives_up_when_the_size_is_impossible(self):
        text = self.run_script("video_to_gif.py", self.clip, "--max-mb", 0.01, "-o", self.dir, ok=False)
        self.assertIn("can't get under 0.01 MB", text)
        self.assertEqual(self.names(), [])

    def test_refuses_parts_that_do_not_exist(self):
        for args, message in ((["--start", 7], "past the end"), (["--start", 3, "--end", 2], "must be after")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("video_to_gif.py", self.clip, *args, "-o", self.dir, ok=False))

    def test_warns_about_long_parts(self):
        source = self.dir / "long.mkv"
        ffmpeg("-f", "lavfi", "-i", "color=s=32x32:r=5:d=32", source)
        self.assertIn("makes a big GIF", self.run_script("video_to_gif.py", source, "--fps", 1))

    @unittest.skipUnless(shutil.which("gifsicle"), "gifsicle is not installed")
    def test_lossy_makes_it_smaller(self):
        for name, extra in (("plain.gif", []), ("lossy.gif", ["--lossy", 100])):
            self.run_script("video_to_gif.py", self.clip, "--end", 1, *extra, "-o", name)
        self.assertLess((self.dir / "lossy.gif").stat().st_size, (self.dir / "plain.gif").stat().st_size)

    @unittest.skipIf(shutil.which("gifsicle"), "gifsicle is installed")
    def test_lossy_without_gifsicle_says_how_to_install_it(self):
        text = self.run_script("video_to_gif.py", self.silent, "--lossy", 30, "-o", self.dir, ok=False)
        self.assertIn("sudo apt install gifsicle", text)


if __name__ == "__main__":
    unittest.main()
