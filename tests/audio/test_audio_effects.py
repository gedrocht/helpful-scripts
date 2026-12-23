import concurrent.futures
import subprocess
import unittest

from tests.audio.recordings import AudioScriptTest
from tests.video.media import codecs, ffmpeg, mean_volume, probe

from audio_effects import EFFECTS, describe, pitch


class AudioEffectsTest(AudioScriptTest):
    def setUp(self):
        super().setUp()
        self.source = self.dir / "a.wav"
        tone = "0.3*sin(2*PI*220*t)*lt(mod(t,1),0.6)+0.1*sin(2*PI*{}*t)"
        ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{tone.format(880)}|{tone.format(1500)}':s=44100:d=3", self.source)

    def loudest(self, path):
        text = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
                              stderr=subprocess.PIPE).stderr.decode("utf-8", "replace")
        return float(text.split("max_volume:")[1].split("dB")[0])

    def test_every_effect_at_every_strength(self):
        def run(each):
            name, strength = each
            target = self.dir / f"{name}-{strength}.flac"
            result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(self.source), "-filter_complex",
                                     f"[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                                     f"{EFFECTS[name](strength / 100) if name else 'anull'}[out]", "-map", "[out]", str(target)],
                                    stderr=subprocess.PIPE, timeout=60)
            return target, result.stderr.decode("utf-8", "replace")
        tries = [(name, strength) for name in EFFECTS for strength in (1, 50, 100)]
        plain = run((None, 0))[0].read_bytes()
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for (name, strength), (target, errors) in zip(tries, pool.map(run, tries)):
                with self.subTest(name, strength=strength):
                    self.assertEqual(errors, "")
                    faster = EFFECTS[name].speed(strength / 100) if EFFECTS[name].speed else 1
                    self.assertGreater(probe(target)["seconds"], 3 / faster - 0.1)
                    self.assertGreater(self.loudest(target), -30)  # still there
                    self.assertNotEqual(target.read_bytes(), plain)

    def test_silence_stays_silent(self):
        ffmpeg("-f", "lavfi", "-i", "aevalsrc=0|0:s=44100:d=1", self.dir / "quiet.wav")
        for effect in EFFECTS:
            with self.subTest(effect):
                self.run_script("audio_effects.py", effect, "quiet.wav", "-o", "out.wav", "--overwrite")
                self.assertLess(self.loudest(self.dir / "out.wav"), -80)

    def test_the_script(self):
        self.run_script("audio_effects.py", "telephone", self.source)
        self.run_script("audio_effects.py", "nightcore", self.source, "--strength", 100, "-o", "fast.mp3")
        self.assertAlmostEqual(probe(self.dir / "a-telephone.wav")["seconds"], 3, delta=0.1)
        self.assertAlmostEqual(probe(self.dir / "fast.mp3")["seconds"], 2, delta=0.15)

    def test_videos_with_several_tracks(self):
        ffmpeg("-i", self.clip, "-i", self.tone, "-map", "0:v", "-map", "0:a", "-map", "1:a", "-t", 2, "-c:v", "copy",
               self.dir / "v.mkv")
        for effect in ("karaoke", "robot"):
            self.run_script("audio_effects.py", effect, "v.mkv")
            self.assertEqual(codecs(self.dir / f"v-{effect}.mkv"), ["h264", "aac", "aac"])
        self.assertIn("changes the timing", self.run_script("audio_effects.py", "slowed", "v.mkv", ok=False))

    def test_mono_sound_stays_as_loud(self):
        self.run_script("audio_effects.py", "bright", self.tone, "--strength", 1, "-o", "b.wav")
        self.assertAlmostEqual(mean_volume(self.dir / "b.wav", 1, 1), mean_volume(self.tone, 1, 1), delta=1)

    def test_backward(self):
        ffmpeg("-f", "lavfi", "-i", "aevalsrc='0.5*sin(3000*t)*lt(t,1)':d=3", self.dir / "b.wav")
        self.run_script("audio_effects.py", "backward", "b.wav")
        self.assertLess(mean_volume(self.dir / "b-backward.wav", 0, 1.5), -60)
        self.assertGreater(mean_volume(self.dir / "b-backward.wav", 2.1, 0.8), -20)

    def test_karaoke_softens_the_middle(self):
        ffmpeg("-f", "lavfi", "-i", "aevalsrc='0.3*sin(6000*t)|0.3*sin(6000*t)':d=2", self.dir / "middle.wav")
        self.run_script("audio_effects.py", "karaoke", "middle.wav", "--strength", 100)
        self.assertLess(mean_volume(self.dir / "middle-karaoke.wav", 0.5, 1), mean_volume(self.dir / "middle.wav", 0.5, 1) - 25)

    def test_the_end_is_kept(self):
        for effect in ("robot", "whisper"):
            for seconds in (0.05, 1):
                with self.subTest(effect, seconds=seconds):
                    ffmpeg("-f", "lavfi", "-i", f"sine=440:d={seconds}", self.dir / "short.wav")
                    self.run_script("audio_effects.py", effect, "short.wav", "--overwrite")
                    self.assertGreaterEqual(probe(self.dir / f"short-{effect}.wav")["seconds"], seconds)

    def test_needs_sound(self):
        self.assertIn("there is no audio", self.run_script("audio_effects.py", "echo", self.silent, "-o", self.dir, ok=False))


class HelpersTest(unittest.TestCase):
    def test_pitch_keeps_atempo_in_its_limits(self):
        for factor, tempo in ((2, 1), (0.5, 1), (4, 1), (0.3, 1), (1.5, 1.5)):
            product, rest = 1, pitch(factor, tempo).split("atempo=")[1:]
            for value in rest:
                value = float(value.rstrip(","))
                self.assertTrue(0.5 <= value <= 2)
                product *= value
            self.assertAlmostEqual(product * factor, tempo, places=3)

    def test_descriptions(self):
        for name in EFFECTS:
            self.assertRegex(describe(name), "^[A-Z].*[^.]$")

if __name__ == "__main__":
    unittest.main()
