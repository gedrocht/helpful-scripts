import argparse
import unittest
from unittest import mock

from tests.video.media import VideoScriptTest, colors, ffmpeg, probe

import stabilize_video
from video_common import CrashError, has_filter


class StabilizeVideoTest(VideoScriptTest):
    def test_shakes_less(self):
        if not has_filter("vidstabdetect"):
            self.skipTest("this ffmpeg has no vid.stab")
        # A still picture that jumps around by up to 12 pixels.
        source = self.dir / "it's shaky, [1].mp4"
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=400x260:r=25:d=0.04", "-vf",
               "loop=49:1:0,setpts=N/25/TB,crop=320:180:x='40+12*sin(n*2.1)':y='40+12*cos(n*1.7)'", "-r", 25,
               "-c:v", "libx264", "-crf", 12, "-pix_fmt", "yuv420p", source)
        self.run_script("stabilize_video.py", source.name, "--strength", "strong")
        self.run_script("stabilize_video.py", source.name, "--keep-edges", "-o", "edges.mp4")
        steady = self.dir / "it's shaky, [1]-steady.mp4"
        self.assertAlmostEqual(probe(steady)["seconds"], 2, delta=0.1)
        self.assertLess(self.movement(steady), self.movement(source) * 0.6)

    def test_gif(self):
        if not has_filter("vidstabdetect"):
            self.skipTest("this ffmpeg has no vid.stab")
        ffmpeg("-i", self.clip, "-t", 1, "-an", "-vf", "fps=10", self.dir / "a.gif")
        self.run_script("stabilize_video.py", "a.gif")
        self.assertAlmostEqual(probe(self.dir / "a-steady.mp4")["seconds"], 1, delta=0.15)

    def movement(self, path):
        """How much the picture differs from one moment to the next."""
        pictures = [colors(path, at / 25, 40, 24) for at in range(10, 16)]
        return sum(abs(a - b) for before, after in zip(pictures, pictures[1:]) for one, two in zip(before, after)
                   for a, b in zip(one, two))

    def test_tries_again_after_a_crash_but_only_once(self):
        args = argparse.Namespace(inputs=[self.clip], output=None, overwrite=False, strength="light", keep_edges=False)
        with mock.patch.multiple(stabilize_video, has_filter=lambda name: True, ffmpeg=mock.DEFAULT, note=mock.DEFAULT), \
                mock.patch.object(stabilize_video, "redraw", side_effect=[CrashError, None, CrashError, CrashError]) as redraw:
            stabilize_video.stabilize(self.clip, args)
            self.assertEqual(redraw.call_count, 2)
            with self.assertRaises(CrashError):
                stabilize_video.stabilize(self.clip, args)


if __name__ == "__main__":
    unittest.main()
