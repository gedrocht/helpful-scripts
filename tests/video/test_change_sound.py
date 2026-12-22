import unittest

from tests.video.media import VideoScriptTest, codecs, ffmpeg, mean_volume, probe


class ChangeSoundTest(VideoScriptTest):
    def test_mute(self):
        self.run_script("change_sound.py", self.clip, "--mute", "-o", self.dir)
        self.assertEqual(codecs(self.dir / "clip-muted.mp4"), ["h264"])
        self.assertIn("has no sound already", self.run_script("change_sound.py", self.silent, "--mute", "-o", "a.mkv", ok=False))

    def test_new_sound(self):
        # The tone lasts three seconds, and the video six.
        self.run_script("change_sound.py", self.clip, "--sound", self.tone, "-o", "once.mp4")
        self.run_script("change_sound.py", self.clip, "--sound", self.tone, "--loop", "-o", "loop.mp4")
        self.run_script("change_sound.py", self.clip, "--sound", self.tone, "--loop", "--fade", "-o", "fade.mp4")
        for name in ("once.mp4", "loop.mp4", "fade.mp4"):
            self.assertAlmostEqual(probe(self.dir / name)["seconds"], 6, delta=0.2)
            self.assertGreater(mean_volume(self.dir / name, 0.5, 2), -30)
        self.assertLess(mean_volume(self.dir / "once.mp4", 4, 1.5), -60)
        self.assertGreater(mean_volume(self.dir / "loop.mp4", 5.5, 0.4), -30)
        self.assertLess(mean_volume(self.dir / "fade.mp4", 5.8, 0.2), -40)

    def test_mix(self):
        for volume in (100, 10):
            self.run_script("change_sound.py", self.clip, "--sound", self.tone, "--keep", "--volume", volume, "-o",
                            f"{volume}.mkv")
        # The first half of the clip is quiet, so there the new sound is what counts. Later only the old one is left.
        self.assertGreater(mean_volume(self.dir / "100.mkv", 1, 1), mean_volume(self.dir / "10.mkv", 1, 1) + 6)
        self.assertGreater(mean_volume(self.dir / "10.mkv", 4, 1), -30)
        # Mixing must not halve the old sound. ffmpeg takes 3 dB off when one channel becomes two, so that is fine.
        self.assertAlmostEqual(mean_volume(self.dir / "10.mkv", 4, 1), mean_volume(self.clip, 4, 1), delta=4)

    def test_other_types(self):
        self.run_script("change_sound.py", self.silent, "--sound", self.clip, "--keep", "-o", self.dir)
        self.assertEqual(codecs(self.dir / "silent-sound.mkv"), ["h264", "aac"])
        ffmpeg("-i", self.clip, "-t", 1, "-c", "copy", self.dir / "a.ts")
        self.run_script("change_sound.py", "a.ts", "--mute")
        self.assertIn("a-muted.mkv", self.names())

    def test_refusals(self):
        self.assertIn("required", self.run_script("change_sound.py", self.clip, ok=False))
        text = self.run_script("change_sound.py", self.clip, "--sound", self.silent, "-o", "a.mp4", ok=False)
        self.assertIn("there is no audio", text)
        self.assertEqual(self.names(), [])

if __name__ == "__main__":
    unittest.main()
