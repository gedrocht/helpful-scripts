import unittest

from tests.video.media import VideoScriptTest, probe

from change_speed import tempo_filter


class TempoFilterTest(unittest.TestCase):
    def test_tempo_steps_multiply_to_the_speed(self):
        for speed in (0.1, 0.3, 0.5, 1, 1.5, 2, 3, 100):
            steps = [float(part.split("=")[1]) for part in tempo_filter(speed).split(",") if "atempo" in part]
            total = 1
            for step in steps:
                self.assertTrue(0.5 <= step <= 2)
                total *= step
            self.assertAlmostEqual(total, speed, places=3)


class ChangeSpeedTest(VideoScriptTest):
    def test_speed(self):
        for speed, seconds in ((4, 1.5), (0.5, 12)):
            with self.subTest(speed):
                self.run_script("change_speed.py", speed, self.clip, "-o", self.dir)
                info = probe(self.dir / f"clip-{speed}x.mp4")
                self.assertEqual(info["streams"][0]["r_frame_rate"], "30/1")
                for stream in info["streams"]:
                    self.assertAlmostEqual(float(stream["duration"]), seconds, delta=0.15)

    def test_speed_mute(self):
        self.run_script("change_speed.py", 2, self.clip, "--mute", "-o", self.dir)
        self.assertEqual(probe(self.dir / "clip-2x.mp4")["kinds"], ["video"])

    def test_refuses_wrong_input(self):
        for args, message in (((0, self.clip), "must be from"), (("fast", self.clip), "not a valid number"),
                              ((2, self.tone), "no video"), ((2, self.clip, "-o", "a.avi"), "must end in .mp4")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("change_speed.py", *args, ok=False))


if __name__ == "__main__":
    unittest.main()
