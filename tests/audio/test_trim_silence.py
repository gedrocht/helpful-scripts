import io
import math
import unittest

from tests.audio.recordings import AudioScriptTest, recording
from tests.video.media import ffmpeg, probe, silences

from trim_silence import copy_without, plan_cuts


class TrimSilenceTest(AudioScriptTest):
    def test_plans_cuts_in_the_middle_of_pauses(self):
        self.assertEqual(plan_cuts([(0, 3), (5, 5.5), (8, 12), (20, math.inf)], 1),
                         [(0, 2.5), (8.5, 11.5), (20.5, math.inf)])

    def test_cuts_whole_frames(self):
        for cuts, expected in (([(1, 2)], b"aabbeeff"), ([(0, 1), (2, math.inf)], b"ccdd"), ([], b"aabbccddeeff"),
                               ([(2.5, 9)], b"aabbccddee"), ([(1.2, 2)], b"aabbeeff")):
            sink = io.BytesIO()
            read, written = copy_without(io.BytesIO(b"aabbccddeeff"), sink, cuts, 2, 2)
            self.assertEqual((sink.getvalue(), written), (expected, len(expected)))

    def test_every_type(self):
        # Each of the six pauses goes from 2 to 0.5 seconds, and the one at the end to 0.25.
        for kind in ("wav", "mp3", "m4a", "opus", "flac"):
            with self.subTest(kind):
                text = self.run_script("trim_silence.py", recording(kind), "--pause", 0.5, "-o", self.dir)
                self.assertIn("6 pauses shortened", text)
                info = probe(self.dir / f"speech-trimmed.{kind}")
                self.assertAlmostEqual(info["seconds"], 18 + 5 * 0.5 + 0.25, delta=0.2)
                self.assertIn("Someone", str(info))
                self.assertEqual(info["streams"][0]["channels"], 2)

    def test_flac_does_not_grow_to_24_bit(self):
        self.run_script("trim_silence.py", recording("flac"), "-o", "a.flac")
        self.assertEqual(probe(self.dir / "a.flac")["streams"][0]["sample_fmt"], "s16")

    def test_no_pauses_left_with_zero(self):
        self.run_script("trim_silence.py", recording(), "--pause", 0, "-o", "a.wav")
        self.assertEqual(silences(self.dir / "a.wav"), [])
        self.assertAlmostEqual(probe(self.dir / "a.wav")["seconds"], 18, delta=0.1)

    def test_nothing_to_do(self):
        self.assertIn("nothing saved", self.run_script("trim_silence.py", self.tone, "-o", "a.wav"))
        self.assertEqual(self.names(), [])

    def test_explains_problems(self):
        silent = self.dir / "silent.wav"
        ffmpeg("-f", "lavfi", "-i", "anullsrc", "-t", 2, silent)
        for text, args in (("whole recording is silent", [silent]),
                           ("nothing would be left", [silent, "--pause", 0, "--threshold", -30]),
                           ("can't write .xyz", [recording(), "-o", "a.xyz"]),
                           ("this is a video", [self.clip])):
            with self.subTest(text):
                self.assertIn(text, self.run_script("trim_silence.py", *args, ok=False))
        self.assertEqual(self.names(), ["silent.wav"])

    def test_reports_a_damaged_original(self):
        source = self.dir / "cut.mp3"
        source.write_bytes(recording("mp3").read_bytes()[:-150000])
        self.assertIn("may be damaged", self.run_script("trim_silence.py", source, ok=False))

    def test_keeps_the_original(self):
        source = self.dir / "a.wav"
        source.write_bytes(recording().read_bytes())
        self.run_script("trim_silence.py", source, "-o", source, "--overwrite", ok=False)
        self.assertEqual(source.read_bytes(), recording().read_bytes())


if __name__ == "__main__":
    unittest.main()
