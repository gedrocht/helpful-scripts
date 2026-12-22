import unittest

from tests.video.media import VideoScriptTest, colors, ffmpeg, mean_volume, probe

from trim_video import kept_parts


class TrimVideoTest(VideoScriptTest):
    def test_trim(self):
        self.run_script("trim_video.py", self.clip, "--start", 2, "--end", 5, "--exact", "-o", "exact.mp4")
        self.assertAlmostEqual(probe(self.dir / "exact.mp4")["seconds"], 3, delta=0.1)
        self.run_script("trim_video.py", self.clip, "--end", 3, "-o", "fast.mp4")
        self.assertAlmostEqual(probe(self.dir / "fast.mp4")["seconds"], 3, delta=0.2)

    def test_fast_cut_is_lossless_and_says_if_it_begins_early(self):
        source = self.dir / "a.mp4"
        # One key frame every two seconds. A cut without encoding can only begin at one of them.
        ffmpeg("-i", self.clip, "-c:v", "libx264", "-preset", "ultrafast", "-g", 60, "-sc_threshold", 0, source)
        self.assertIn("seconds early", self.run_script("trim_video.py", source, "--start", 3.5, "--end", 5))
        self.assertGreater(probe(self.dir / "a-trimmed.mp4")["seconds"], 2)
        self.assertNotIn("early", self.run_script("trim_video.py", source, "--start", 2, "--end", 5, "--overwrite"))

    def test_refuses_parts_that_do_not_exist(self):
        for args, message in (([], "give --start, --end or both"), (["--start", 7], "past the end"),
                              (["--start", 3, "--end", 2], "must be after"), (["--start", "1:75"], "not a time")):
            with self.subTest(message):
                text = self.run_script("trim_video.py", self.clip, *args, "-o", "a.mp4", ok=False)
                self.assertIn(message, text)
        self.assertEqual(self.names(), [])

    def test_refuses_a_result_without_a_picture(self):
        text = self.run_script("trim_video.py", self.clip, "--start", 5.9999, "--exact", "-o", "a.mp4", ok=False)
        self.assertIn("no picture in that part", text)
        self.assertEqual(self.names(), [])

    def test_remove(self):
        self.run_script("trim_video.py", self.clip, "--remove", "4-5", "--remove", "1-0:02.5", "--remove", "2-3", "--end",
                        5.5, "-o", self.dir)
        result = probe(self.dir / "clip-trimmed.mp4")
        self.assertEqual(result["kinds"], ["video", "audio"])
        self.assertAlmostEqual(result["seconds"], 2.5, delta=0.1)  # 0 to 1, 3 to 4, and 5 to 5.5
        # The first three seconds of the clip are quiet.
        self.assertLess(mean_volume(self.dir / "clip-trimmed.mp4", 0.1, 0.8), -30)
        self.assertGreater(mean_volume(self.dir / "clip-trimmed.mp4", 1.1, 1.2), -26)
        self.run_script("trim_video.py", self.silent, "--remove", "0-1", "-o", "silent.mp4")
        self.assertAlmostEqual(probe(self.dir / "silent.mp4")["seconds"], 1, delta=0.1)

    def test_remove_keeps_sound_and_picture_together(self):
        # White from second 2.5, and before that no picture at all. The sound gets loud at 3.
        ffmpeg("-f", "lavfi", "-i", "color=white:s=64x64:r=10:d=6,drawbox=t=fill:c=black:enable='lt(t,3)'", "-i", self.clip,
               "-filter_complex", "[0:v]trim=start=2.5[v]", "-map", "[v]", "-map", "1:a", "-vsync", "vfr", "-c:v", "libx264",
               self.dir / "a.mkv")
        self.run_script("trim_video.py", "a.mkv", "--remove", "1-2", "-o", "out.mp4")
        # Both change after 2 of the 5 seconds.
        self.assertLess(colors(self.dir / "out.mp4", 1.8)[0][0], 60)
        self.assertGreater(colors(self.dir / "out.mp4", 2.2)[0][0], 200)
        self.assertLess(mean_volume(self.dir / "out.mp4", 1.5, 0.4), -30)
        self.assertGreater(mean_volume(self.dir / "out.mp4", 2.1, 0.4), -26)

    def test_remove_refuses_nonsense(self):
        for part, message in (("0-10", "leaves nothing"), ("8-9", "only 0:00:06 long"), ("5", "with a - between"), ("3-2", "must be after"),
                              ("a-b", "not a time")):
            with self.subTest(part):
                text = self.run_script("trim_video.py", self.clip, "--remove", part, "-o", "a.mp4", ok=False)
                self.assertIn(message, text)

    def test_kept_parts(self):
        for removed, expected in (([], [(1, 9)]), ([(0, 2)], [(2, 9)]), ([(8, 20)], [(1, 8)]), ([(20, 30)], [(1, 9)]),
                                  ([(5, 6), (2, 3)], [(1, 2), (3, 5), (6, 9)]), ([(2, 6), (3, 4)], [(1, 2), (6, 9)]),
                                  ([(0, 9)], [])):
            with self.subTest(removed):
                self.assertEqual(kept_parts(1, 9, removed), expected)

    def test_accepts_tiny_times(self):
        # Python writes this number as 1e-05, which ffmpeg refuses.
        self.run_script("trim_video.py", self.clip, "--start", "0.00001", "--exact", "-o", "a.mp4")


if __name__ == "__main__":
    unittest.main()
