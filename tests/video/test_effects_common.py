import concurrent.futures
import subprocess
import unittest

from tests.video.media import VideoScriptTest, ffmpeg

from effects_common import EFFECTS, describe


class EffectsTest(VideoScriptTest):
    def draw(self, name, strength):
        """Return the pixels of one small frame with an effect, or with none."""
        width, height = 162, 90  # not the same shape in both directions, and not a multiple of 8
        graph = EFFECTS[name](width, height, strength) if name else "[in]null[out]"
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-i", str(self.dir / "small.mkv"), "-filter_complex",
             f"[0:v]null[in];{graph};[out]scale={width}:{height},format=rgb24[v]", "-map", "[v]", "-frames:v", "2",
             "-f", "rawvideo", "-"], capture_output=True)
        return result.returncode, result.stderr.decode("utf-8", "replace"), result.stdout

    def test_every_effect_changes_the_picture_at_every_strength(self):
        ffmpeg("-i", self.clip, "-t", 0.5, "-vf", "scale=162:90", "-an", "-c:v", "ffv1", self.dir / "small.mkv")
        plain = self.draw(None, 0)[2]
        self.assertEqual(len(plain), 162 * 90 * 3 * 2)
        tries = [(name, strength) for name in EFFECTS for strength in (0.01, 0.5, 1)]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for (name, strength), (code, errors, pixels) in zip(tries, pool.map(lambda each: self.draw(*each), tries)):
                with self.subTest(name, strength=strength):
                    self.assertEqual((code, errors), (0, ""))
                    self.assertEqual(len(pixels), len(plain))
                    self.assertNotEqual(pixels, plain)

    def test_descriptions(self):
        for name in EFFECTS:
            with self.subTest(name):
                self.assertRegex(name, "^[a-z_]+$")
                self.assertRegex(describe(name), "^[A-Z].*[^.]$")

if __name__ == "__main__":
    unittest.main()
