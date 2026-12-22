import unittest

from tests.audio.recordings import AudioScriptTest, recording
from tests.video.media import ffmpeg, mean_volume, probe


class TrimAudioTest(AudioScriptTest):
    def test_trim(self):
        for kind in ("wav", "mp3", "m4a", "opus", "flac"):
            with self.subTest(kind):
                self.run_script("trim_audio.py", recording(kind), "--start", "0:01", "--end", 6.5, "-o", self.dir)
                result = self.dir / f"speech-trimmed.{kind}"
                self.assertAlmostEqual(probe(result)["seconds"], 5.5, delta=0.1)
                self.assertLess(mean_volume(result, 2.2, 1.6), -50)  # the pause from 3 to 5
                self.assertGreater(mean_volume(result, 4.2, 1), -30)

    def test_fades(self):
        self.run_script("trim_audio.py", self.tone, "--fade-in", 1, "--fade-out", 1, "-o", "a.wav")
        start, middle, end = (mean_volume(self.dir / "a.wav", at, 0.1) for at in (0, 1.5, 2.89))
        self.assertLess(max(start, end), middle - 15)

    def test_keeps_the_cover_and_the_names(self):
        ffmpeg("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", 1, self.dir / "cover.png")
        ffmpeg("-i", self.tone, "-i", self.dir / "cover.png", "-map", 0, "-map", 1, "-disposition:v", "attached_pic",
               "-metadata", "artist=Someone", self.dir / "song.mp3")
        self.run_script("trim_audio.py", "song.mp3", "--end", 1)
        result = probe(self.dir / "song-trimmed.mp3")
        self.assertEqual((sorted(result["kinds"]), result["format"]["tags"]["artist"]), (["audio", "video"], "Someone"))

    def test_refusals(self):
        for args, message in (([], "give --start"), (["--start", 9], "past the end"),
                              (["--start", 1, "--end", 1.0001], "too short"), (["--start", 2, "--end", 1], "must be after"),
                              (["--fade-in", 2, "--fade-out", 2], "longer than the part")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("trim_audio.py", self.tone, *args, "-o", "a.wav", ok=False))
        self.assertIn("this is a video", self.run_script("trim_audio.py", self.clip, "--end", 1, "-o", "a.mp3", ok=False))
        self.assertEqual(self.names(), [])

if __name__ == "__main__":
    unittest.main()
