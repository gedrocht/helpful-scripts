import argparse
import contextlib
import io
import os
import unittest
from unittest import mock

from tests.video.media import VideoScriptTest, ffmpeg, probe

import compress_video
from video_common import Media, VideoError


class CompressVideoTest(VideoScriptTest):
    def test_compress(self):
        out = self.dir / "a.mp4"
        self.run_script("compress_video.py", self.clip, "--size", 180, "-o", out)
        info = probe(out)
        self.assertEqual((info["streams"][0]["width"], info["streams"][0]["height"]), (320, 180))
        self.assertEqual(info["kinds"], ["video", "audio"])
        self.assertLess(out.stat().st_size, self.clip.stat().st_size)

    def test_compress_fits_size(self):
        for codec in ("h264", "h265"):
            with self.subTest(codec):
                out = self.dir / f"{codec}.mp4"
                self.run_script("compress_video.py", self.clip, "--target-mb", 0.5, "--codec", codec, "-o", out)
                self.assertLessEqual(out.stat().st_size, 500000)

    def test_compress_keeps_nothing_when_it_does_not_help(self):
        small = self.dir / "small.mp4"
        self.run_script("compress_video.py", self.clip, "--quality", "low", "--size", 90, "-o", small)
        self.assertIn("nothing saved", self.run_script("compress_video.py", small, "--quality", "high", ok=False))
        self.assertEqual([p.name for p in self.dir.iterdir()], ["small.mp4"])

    @unittest.skipUnless(os.name == "posix", "these names are not allowed on Windows")
    def test_h265_fits_size_with_an_awkward_temporary_folder(self):
        # On Windows the usual folder is awkward already, because of the colon in C:.
        folder = self.dir / "a:b'c=d,e"
        folder.mkdir()
        self.run_script("compress_video.py", self.clip, "--target-mb", 0.5, "--codec", "h265", "--preset", "veryfast",
                        "-o", "a.mp4", env={**os.environ, "TMPDIR": str(folder)})

    def test_h265_plays_on_apple_devices(self):
        self.run_script("compress_video.py", self.clip, "--codec", "h265", "--preset", "veryfast", "-o", "a.mp4")
        stream = probe(self.dir / "a.mp4")["streams"][0]
        self.assertEqual((stream["codec_name"], stream["codec_tag_string"]), ("hevc", "hvc1"))

    def test_size_limits_the_shorter_side(self):
        source = self.dir / "tall.mp4"
        ffmpeg("-i", self.clip, "-t", 1, "-vf", "transpose", "-crf", 5, "-preset", "ultrafast", source)
        self.run_script("compress_video.py", source, "--size", 180, "-o", "a.mp4")
        stream = probe(self.dir / "a.mp4")["streams"][0]
        self.assertEqual((stream["width"], stream["height"]), (180, 320))

    def test_never_enlarges(self):
        self.run_script("compress_video.py", self.clip, "--size", 2160, "-o", "a.mp4")
        self.assertEqual(probe(self.dir / "a.mp4")["streams"][0]["height"], 360)

    def test_refuses_sizes_that_make_no_sense(self):
        for target, message in ((0.05, "too small"), (1000, "already under")):
            with self.subTest(target):
                text = self.run_script("compress_video.py", self.clip, "--target-mb", target, "-o", self.dir, ok=False)
                self.assertIn(message, text)
        self.assertEqual(self.names(), [])

    def fit(self, sizes):
        """Fit the clip under 1 MB with a pretend ffmpeg that makes files of these sizes. Return the bitrates tried."""
        target, bitrates = self.dir / "a.mp4", []

        def pretend(*args):
            if args[-1] == target:  # the second pass
                bitrates.append(int(args[args.index("-b:v") + 1][:-1]))
                target.write_bytes(bytes(sizes[len(bitrates) - 1]))

        args = argparse.Namespace(target_mb=1, codec="h264")
        with mock.patch.object(compress_video, "ffmpeg", pretend), contextlib.redirect_stderr(io.StringIO()):
            compress_video.fit_size(Media(self.clip), target, args, [], [])
        return bitrates

    def test_tries_lower_bitrates_until_it_fits(self):
        first, second = self.fit([1_200_000, 990_000])
        self.assertLess(second, first)
        with self.assertRaisesRegex(VideoError, "can't get under 1 MB"):
            self.fit([1_100_000] * 4)


if __name__ == "__main__":
    unittest.main()
