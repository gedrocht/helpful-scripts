import unittest

from tests.audio.recordings import AudioScriptTest, recording
from tests.video.media import ffmpeg, mean_volume, probe


class CleanAudioTest(AudioScriptTest):
    def noisy(self, noise="anoisesrc=a=0.01:r=48000:seed=1"):
        """Make 12 seconds with a tone that stops at 8 seconds and noise all the way through."""
        path = self.dir / "noisy.wav"
        ffmpeg("-f", "lavfi", "-i", "aevalsrc='0.3*sin(6000*t)*lt(t,8)':s=48000:d=12", "-f", "lavfi", "-i", noise,
               "-filter_complex", "amix=2:duration=first,volume=2", path)
        return path

    def test_noise_goes_and_the_wanted_sound_stays(self):
        source = self.noisy()
        drops = []
        for strength in ("light", "medium", "strong"):
            out = self.dir / f"{strength}.wav"
            self.run_script("clean_audio.py", source, "--strength", strength, "-o", out)
            self.assertAlmostEqual(mean_volume(out, 5, 2), mean_volume(source, 5, 2), delta=0.5)
            self.assertAlmostEqual(probe(out)["seconds"], 12, delta=0.1)
            drops.append(mean_volume(source, 10, 1.5) - mean_volume(out, 10, 1.5))
        self.assertGreater(drops[0], 4)
        self.assertGreater(drops[2], 14)
        self.assertEqual(drops, sorted(drops))

    def test_sound_without_pauses_is_not_taken_for_noise(self):
        self.run_script("clean_audio.py", self.tone, "--strength", "strong", "-o", "a.wav")
        self.assertAlmostEqual(mean_volume(self.dir / "a.wav", 1, 1), mean_volume(self.tone, 1, 1), delta=0.5)
        music = self.dir / "music.wav"  # noise that is as loud all the time could be rain, or a cymbal
        ffmpeg("-f", "lavfi", "-i", "anoisesrc=a=0.3:d=5:seed=1", music)
        self.run_script("clean_audio.py", music, "--strength", "strong", "-o", "b.wav")
        self.assertAlmostEqual(mean_volume(self.dir / "b.wav", 1, 3), mean_volume(music, 1, 3), delta=3)

    def test_silence(self):
        ffmpeg("-f", "lavfi", "-i", "anullsrc", "-t", 2, self.dir / "silent.wav")
        self.run_script("clean_audio.py", "silent.wav")

    def test_hum_and_rumble(self):
        for tone, options in ((60, ["--hum", 60, "--low-cut", 0]), (180, ["--hum", 60, "--low-cut", 0]),
                              (30, ["--low-cut", 100])):
            source = self.noisy(f"sine={tone}:r=48000:d=12")
            out = self.dir / f"{tone}.wav"
            self.run_script("clean_audio.py", source, "--strength", "light", "-o", out, *options)
            self.assertLess(mean_volume(out, 10, 1.5), mean_volume(source, 10, 1.5) - 12)

    def test_video_keeps_its_picture_and_every_track(self):
        source = self.dir / "two.mkv"
        ffmpeg("-i", self.clip, "-map", "0:v", "-map", "0:a", "-map", "0:a", "-c", "copy",
               "-metadata:s:a:1", "language=fre", source)
        self.run_script("clean_audio.py", source)
        info = probe(self.dir / "two-clean.mkv")
        self.assertEqual(info["kinds"], ["video", "audio", "audio"])
        self.assertEqual(info["streams"][2]["tags"]["language"], "fre")
        self.assertAlmostEqual(info["seconds"], 6, delta=0.15)

    def test_skips_its_own_results(self):
        source, out = self.noisy(), self.dir / "out"
        out.mkdir()
        for script, label in (("clean_audio.py", "clean"), ("trim_silence.py", "trimmed")):
            self.run_script(script, source)
            text = self.run_script(script, source, self.dir / f"noisy-{label}.wav", "-o", out)
            self.assertIn("Skipped", text)
        self.assertEqual(self.names(), ["noisy-clean.wav", "noisy-trimmed.wav", "noisy.wav", "out/noisy-clean.wav",
                                        "out/noisy-trimmed.wav"])

    def test_never_replaces_another_input(self):
        (self.dir / "a.wav").write_bytes(recording().read_bytes())
        for script, name in (("clean_audio.py", "a-clean.wav"), ("trim_silence.py", "a-trimmed.wav")):
            self.make({f"out/{name}": "mine"})
            text = self.run_script(script, "a.wav", f"out/{name}", "-o", "out", "--overwrite", ok=False)
            self.assertEqual((self.dir / "out" / name).read_text(), "mine", text)

    def test_refuses_what_it_cannot_do(self):
        self.assertIn("no audio", self.run_script("clean_audio.py", self.silent, ok=False))
        self.assertIn("can't write .avi", self.run_script("clean_audio.py", self.clip, "-o", "a.avi", ok=False))


if __name__ == "__main__":
    unittest.main()
