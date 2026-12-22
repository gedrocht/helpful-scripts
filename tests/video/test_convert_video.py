import unittest

from tests.video.media import VideoScriptTest, codecs, ffmpeg, probe, sides, silences, turn

from convert_video import CODECS, TYPES


class ConvertVideoTest(VideoScriptTest):
    def short(self, *options):
        ffmpeg("-i", self.clip, "-t", 1, *(options or ["-c", "copy"]), self.dir / "a.mp4")

    def test_every_codec(self):
        self.short("-vf", "scale=256:144", "-c:v", "libx264", "-c:a", "aac")  # DNxHR needs at least this size
        for codec, name in {"h264": "h264", "h265": "hevc", "vp9": "vp9", "av1": "av1", "prores": "prores",
                            "dnxhr": "dnxhd", "mpeg4": "mpeg4", "ffv1": "ffv1"}.items():
            with self.subTest(codec):
                self.run_script("convert_video.py", "a.mp4", "--codec", codec, "-o", f"{codec}.mkv", "--quality", "low")
                self.assertEqual(codecs(self.dir / f"{codec}.mkv"), [name, "aac"])
        self.assertEqual(len(self.names()), len(CODECS) + 1)

    def test_every_type(self):
        self.short("-vf", "scale=160:90", "-c:v", "libx264", "-c:a", "aac")
        for kind, expected in {"mkv": ["h264", "aac"], "webm": ["vp9", "opus"], "mov": ["h264", "aac"],
                               "avi": ["h264", "mp3"], "ts": ["h264", "aac"]}.items():
            with self.subTest(kind):
                text = self.run_script("convert_video.py", "a.mp4", "--to", kind)
                self.assertEqual(codecs(self.dir / f"a.{kind}"), expected)
                self.assertIn("encoded again" if kind == "webm" else "copied without loss", text)
        self.assertEqual({name.split(".")[1] for name in self.names()}, set(TYPES))

    def test_from_matroska_to_avi(self):
        self.short()
        self.run_script("convert_video.py", "a.mp4", "--to", "mkv")
        self.assertIn("copied without loss", self.run_script("convert_video.py", "a.mkv", "--to", "avi"))
        self.assertEqual(codecs(self.dir / "a.avi")[0], "h264")

    def test_gaps_in_the_sound_stay_where_they_are(self):
        # Neither of these results says when a sound is played, so ffmpeg would close the gap.
        for codec, names in (("aac", ["a.avi"]), ("pcm_s16le", ["a.avi", "a.mov"])):
            # Two seconds of sound, put after each other as if each lasted four. The gap is only in the times.
            ffmpeg("-f", "lavfi", "-i", "sine=r=48000:d=2", "-c:a", codec, self.dir / "tone.mka")
            self.make({"list.txt": "file tone.mka\nduration 4\nfile tone.mka\n"})
            ffmpeg("-f", "lavfi", "-i", "color=s=64x64:r=10:d=6", "-f", "concat", "-i", self.dir / "list.txt",
                   "-c:v", "mpeg4", "-c:a", "copy", self.dir / "a.mkv")
            self.assertEqual(len(silences(self.dir / "a.mkv")), 2)
            for name in names:
                with self.subTest([codec, name]):
                    text = self.run_script("convert_video.py", "a.mkv", "-o", name, "--overwrite")
                    self.assertNotIn("ignoring", text)
                    found = silences(self.dir / name)
                    self.assertAlmostEqual(found[0], 2, delta=0.15)
                    self.assertAlmostEqual(found[1], 4, delta=0.15)

    def test_sound_that_starts_late(self):
        ffmpeg("-f", "lavfi", "-i", "color=s=64x64:r=10:d=4", "-itsoffset", 2, "-f", "lavfi", "-i", "sine=r=48000:d=2",
               "-c:v", "mpeg4", "-c:a", "libmp3lame", self.dir / "a.mkv")
        self.run_script("convert_video.py", "a.mkv", "--to", "avi")
        self.assertAlmostEqual(silences(self.dir / "a.avi")[1], 2, delta=0.15)

    def test_surround_sound_becomes_stereo_for_the_web(self):
        ffmpeg("-i", self.clip, "-t", 0.5, "-vf", "scale=64:36", "-ac", 6, "-c:a", "ac3", self.dir / "a.mkv")
        self.run_script("convert_video.py", "a.mkv", "--to", "webm", "--codec", "vp9")
        self.assertEqual(probe(self.dir / "a.webm")["streams"][1]["channels"], 2)

    def test_the_type_follows_the_codec_and_the_output_name(self):
        self.short()
        self.run_script("convert_video.py", "a.mp4", "--codec", "prores")
        self.assertEqual(codecs(self.dir / "a.mov"), ["prores", "aac"])
        self.run_script("convert_video.py", "a.mp4", "-o", "b.mkv")
        self.assertEqual(codecs(self.dir / "b.mkv"), ["h264", "aac"])
        self.run_script("convert_video.py", "a.mp4", "--codec", "h265")
        stream = probe(self.dir / "a-h265.mp4")["streams"][0]
        self.assertEqual((stream["codec_name"], stream["codec_tag_string"]), ("hevc", "hvc1"))

    def test_a_turned_video_stays_upright(self):
        # Phones film sideways and note it in the file, which only MP4 and MOV can do.
        ffmpeg("-i", self.clip, "-t", 1, "-c", "copy", self.dir / "flat.mp4")
        turn(self.dir / "flat.mp4", self.dir / "a.mp4")
        text = self.run_script("convert_video.py", "a.mp4", "--to", "mkv")
        self.assertIn("encoded again", text)
        self.assertEqual(sides(self.dir / "a.mkv"), (360, 640))

    def test_refusals(self):
        self.short()
        for args, message in (([], "give --to, --codec or both"), (["--to", "mp4"], "this is mp4 with h264 already"),
                              (["--to", "webm", "--codec", "h264"], "webm files can't hold h264. Use vp9 or av1, or --to mp4"),
                              (["-o", "b.xyz"], "must end in"), (["--to", "mkv", "-o", "b.mov"], "must end in .mkv")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("convert_video.py", "a.mp4", *args, ok=False))
        self.assertIn("there is no video", self.run_script("convert_video.py", self.tone, "--to", "mkv", ok=False))
        self.assertEqual(self.names(), ["a.mp4"])

if __name__ == "__main__":
    unittest.main()
