"""Promises that all or several video scripts make."""
import os
import shutil
import signal
import subprocess
import sys
import time
import unittest

from tests.helpers import SCRIPTS, can_make_symlinks, start_listening
from tests.video.media import VideoScriptTest, ffmpeg, probe, silences


class SharedBehaviorTest(VideoScriptTest):
    def test_never_replaces_the_original(self):
        copy = self.dir / "clip.mp4"
        shutil.copy(str(self.clip), str(copy))
        before = copy.read_bytes()
        os.link(str(copy), str(self.dir / "hard.mp4"))
        outputs = [copy, self.dir / "hard.mp4"]
        if can_make_symlinks():
            (self.dir / "soft.mp4").symlink_to(copy)
            outputs.append(self.dir / "soft.mp4")
        for out in outputs:
            for script, extra in (("compress_video.py", []), ("change_speed.py", [2]), ("level_audio.py", []),
                                  ("trim_video.py", ["--end", 1]), ("join_videos.py", [copy])):
                with self.subTest(script=script, out=out.name):
                    self.run_script(script, *extra, copy, "-o", out, "--overwrite", ok=False)
        self.assertEqual(copy.read_bytes(), before)

    def test_never_replaces_another_input(self):
        shutil.copy(str(self.clip), str(self.dir / "a.mp4"))
        ffmpeg("-i", self.clip, "-t", 2, self.dir / "a.mp3")
        before = (self.dir / "a.mp3").read_bytes()
        self.run_script("extract_audio.py", "a.mp4", "a.mp3", "--overwrite", ok=False)
        self.assertEqual((self.dir / "a.mp3").read_bytes(), before)

    def test_no_script_replaces_another_input(self):
        # The second input has the name that the first one's result would get.
        for script, extra, second in (("compress_video.py", [], "a-compressed.mp4"), ("change_speed.py", [2], "a-2x.mp4"),
                                      ("level_audio.py", [], "a-leveled.mp4"), ("preview_sheet.py", [], "a-preview.jpg"),
                                      ("video_to_gif.py", [], "a.gif"), ("extract_audio.py", [], "a.mp3")):
            with self.subTest(script):
                self.make({"a.mp4": "", second: "precious"})
                shutil.copy(str(self.clip), str(self.dir / "a.mp4"))
                text = self.run_script(script, *extra, "a.mp4", second, "--overwrite", ok=False)
                self.assertIn("a.mp4: the output would replace the original", text)
                self.assertEqual((self.dir / second).read_text(), "precious")
        shutil.copy(str(self.silent), str(self.dir / "b.mkv"))
        before = (self.dir / "b.mkv").read_bytes()
        self.run_script("join_videos.py", "a.mp4", "b.mkv", "-o", "b.mkv", "--overwrite", ok=False)
        self.assertEqual((self.dir / "b.mkv").read_bytes(), before)

    def test_two_inputs_never_share_an_output(self):
        shutil.copy(str(self.clip), str(self.dir / "a.mp4"))
        shutil.copy(str(self.silent), str(self.dir / "a.mkv"))
        text = self.run_script("video_to_gif.py", "a.mp4", "a.mkv", "--overwrite", ok=False)
        self.assertIn("just made from another input", text)
        self.assertEqual(probe(self.dir / "a.gif")["streams"][0]["width"], 480)

    def test_existing_output_needs_overwrite(self):
        out = self.dir / "a.gif"
        out.write_text("keep me")
        self.run_script("video_to_gif.py", self.silent, "-o", out, ok=False)
        self.assertEqual(out.read_text(), "keep me")
        self.run_script("video_to_gif.py", self.silent, "-o", out, "--overwrite")
        self.assertGreater(out.stat().st_size, 100)

    def test_one_bad_file_does_not_stop_the_rest_but_is_reported(self):
        bad = self.dir / "bad.mp4"
        bad.write_text("not a video")
        text = self.run_script("video_to_gif.py", bad, self.silent, "-o", self.dir, ok=False)
        self.assertIn("bad.mp4", text)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["bad.mp4", "silent.gif"])

    @unittest.skipUnless(os.name == "posix", "these names are not allowed on Windows")
    def test_awkward_names(self):
        for name in ("-dash.mkv", "a: b'c %d,[x];.mkv", "new\nline é.mkv"):
            shutil.copy(str(self.silent), str(self.dir / name))
            with self.subTest(name):
                self.run_script("video_to_gif.py", "--", name)
                self.run_script("change_speed.py", 2, "--", name)
                self.run_script("preview_sheet.py", "--", name)
                self.run_script("trim_video.py", "--end", 1, "--exact", "--", name)
                self.run_script("join_videos.py", "--", name, name)

    def test_damaged_input_is_reported(self):
        whole = self.dir / "whole.mp4"
        ffmpeg("-i", self.clip, "-c", "copy", "-movflags", "+faststart", whole)
        data = whole.read_bytes()
        (self.dir / "cut.mp4").write_bytes(data[:len(data) // 2])
        for script, extra in (("compress_video.py", ["--size", 90]), ("change_speed.py", [2]), ("level_audio.py", []),
                              ("extract_audio.py", []), ("video_to_gif.py", ["--width", 64]),
                              ("trim_video.py", ["--start", 1])):
            with self.subTest(script):
                self.assertIn("may be damaged", self.run_script(script, *extra, "cut.mp4", ok=False))
        self.assertIn("may be damaged", self.run_script("join_videos.py", "cut.mp4", self.clip, ok=False))

    def test_sound_stays_in_step_after_gaps(self):
        source = self.dir / "gaps.mkv"
        # Moves later sound back to leave gaps. aselect can't make them, because it drops nothing in ffmpeg 8.0.1.
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=160x120:r=25:d=20", "-f", "lavfi", "-i", "sine=440:d=16", "-af",
               "asetpts='PTS+2/TB*gte(PTS*TB,3)+2/TB*gte(PTS*TB,9)'", "-c:v", "libx264", "-c:a", "pcm_s16le", source)
        expected = silences(source)
        self.assertEqual(len(expected), 4)
        self.run_script("level_audio.py", source)
        self.run_script("change_speed.py", 1, source)
        for name in ("gaps-leveled.mkv", "gaps-1x.mp4"):
            with self.subTest(name):
                actual = silences(self.dir / name)
                self.assertEqual(len(actual), 4)
                for left, right in zip(actual, expected):
                    self.assertAlmostEqual(left, right, delta=0.06)

    def test_two_tracks_keep_their_languages_without_warnings(self):
        source = self.dir / "two.mkv"
        ffmpeg("-i", self.clip, "-map", "0:v", "-map", "0:a", "-map", "0:a", "-c", "copy",
               "-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=fre", source)
        for script, extra in (("change_speed.py", [2]), ("level_audio.py", [])):
            with self.subTest(script):
                out = self.dir / "out.mkv"
                self.assertNotIn("ignoring", self.run_script(script, *extra, source, "-o", out, "--overwrite"))
                tracks = [s for s in probe(out)["streams"] if s["codec_type"] == "audio"]
                self.assertEqual([t["tags"]["language"] for t in tracks], ["eng", "fre"])

    def test_subtitles_fit_the_output_type(self):
        (self.dir / "s.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nhi\n")
        ffmpeg("-i", self.clip, "-i", self.dir / "s.srt", "-map", 0, "-map", 1, "-c", "copy", self.dir / "a.mkv")
        self.run_script("level_audio.py", "a.mkv", "-o", "b.mp4")
        self.run_script("trim_video.py", "b.mp4", "--end", 3, "-o", "c.mkv")
        for name in ("b.mp4", "c.mkv"):
            self.assertEqual(probe(self.dir / name)["kinds"], ["video", "audio", "subtitle"])

    def test_picture_that_starts_late(self):
        source = self.dir / "late.mp4"
        ffmpeg("-itsoffset", 5, "-i", self.clip, "-i", self.clip, "-map", "0:v", "-map", "1:a", "-c", "copy", source)
        self.run_script("compress_video.py", source, "--size", 90)
        self.run_script("change_speed.py", 2, source)

    @unittest.skipUnless(os.name == "posix", "needs Unix signals")
    def test_cleans_up_when_killed(self):
        source = self.dir / "big.mp4"
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=30", "-c:v", "libx264", "-preset", "ultrafast", source)
        for number in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(number):
                process = subprocess.Popen([sys.executable, str(SCRIPTS / "video" / "compress_video.py"), str(source),
                                            "--preset", "veryslow"], stderr=subprocess.DEVNULL,
                                           preexec_fn=start_listening)
                deadline = time.monotonic() + 20
                while not list(self.dir.glob(".partial*")) and time.monotonic() < deadline:
                    time.sleep(0.05)
                process.send_signal(number)
                self.assertEqual(process.wait(timeout=20), 1)
                self.assertEqual([p.name for p in self.dir.iterdir()], ["big.mp4"])


    def test_a_second_run_skips_the_results_of_the_first(self):
        for script, extra, ending in (("change_speed.py", [2], "-2x"), ("level_audio.py", [], "-leveled"),
                                      ("compress_video.py", ["--size", 90], "-compressed")):
            with self.subTest(script):
                shutil.copy(str(self.clip), str(self.dir / "a.mp4"))
                self.run_script(script, *extra, "a.mp4")
                result = f"a{ending}.mp4"
                text = self.run_script(script, *extra, "a.mp4", result, "--overwrite", ok=False)
                self.assertIn(f"Skipped {result}", text)
                self.assertIn(f"replace the original {result}, which is one of the input files", text)
                self.assertEqual(self.names(), [result, "a.mp4"])
                (self.dir / result).unlink()

    def test_a_result_given_by_itself_is_converted(self):
        shutil.copy(str(self.clip), str(self.dir / "a-leveled.mp4"))
        self.run_script("change_speed.py", 2, "a-leveled.mp4")
        self.run_script("change_speed.py", 3, "a-leveled-2x.mp4")
        self.assertIn("a-leveled-2x-3x.mp4", self.names())


if __name__ == "__main__":
    unittest.main()
