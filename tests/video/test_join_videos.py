import unittest

from tests.video.media import VideoScriptTest, ffmpeg, probe


class JoinVideosTest(VideoScriptTest):
    def test_join_mixed_clips(self):
        self.run_script("join_videos.py", self.clip, self.silent, self.clip, "-o", "all.mp4")
        info = probe(self.dir / "all.mp4")
        self.assertEqual((info["streams"][0]["width"], info["streams"][0]["height"]), (640, 360))
        for stream in info["streams"]:
            self.assertAlmostEqual(float(stream["duration"]), 14, delta=0.2)

    def test_refuses_wrong_input(self):
        for args, message in (((self.clip,), "at least two"), ((self.clip, self.tone), "no video in"),
                              ((self.clip, "missing.mp4"), "file not found")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("join_videos.py", *args, "-o", "a.mp4", ok=False))
        self.assertEqual(self.names(), [])

    def test_says_that_subtitles_are_left_out(self):
        self.make({"s.srt": "1\n00:00:00,000 --> 00:00:01,000\nhi\n"})
        ffmpeg("-i", self.silent, "-i", self.dir / "s.srt", "-map", 0, "-map", 1, "-c", "copy", self.dir / "a.mkv")
        self.assertIn("subtitles are not carried over", self.run_script("join_videos.py", "a.mkv", self.silent))
        self.assertEqual(probe(self.dir / "a-joined.mp4")["kinds"], ["video", "audio"])


    def test_says_which_file_is_bad(self):
        self.make({"bad.mp4": "nonsense"})
        self.assertIn("bad.mp4: ffmpeg can't read", self.run_script("join_videos.py", self.clip, "bad.mp4", ok=False))


if __name__ == "__main__":
    unittest.main()
