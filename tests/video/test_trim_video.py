import unittest

from tests.video.media import VideoScriptTest, ffmpeg, probe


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

    def test_accepts_tiny_times(self):
        # Python writes this number as 1e-05, which ffmpeg refuses.
        self.run_script("trim_video.py", self.clip, "--start", "0.00001", "--exact", "-o", "a.mp4")


if __name__ == "__main__":
    unittest.main()
