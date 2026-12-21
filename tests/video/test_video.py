import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "video"
sys.path.insert(0, str(SCRIPTS))

from change_speed import tempo_filter
from video_common import timestamp

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                            check=True, stdout=subprocess.PIPE)
    data = json.loads(result.stdout.decode())
    data["kinds"] = [stream["codec_type"] for stream in data["streams"]]
    data["seconds"] = float(data["format"].get("duration", 0))
    return data


class HelperTest(unittest.TestCase):
    def test_timestamps(self):
        for text, seconds in {"90": 90, "1:30": 90, "0:01:30.5": 90.5}.items():
            self.assertEqual(timestamp(text), seconds)
        for text in ("", "abc", "-5", "1:75", "1:2:3:4", "nan", "inf"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                timestamp(text)

    def test_tempo_steps_multiply_to_the_speed(self):
        for speed in (0.1, 0.3, 0.5, 1, 1.5, 2, 3, 100):
            steps = [float(part.split("=")[1]) for part in tempo_filter(speed).split(",") if "atempo" in part]
            total = 1
            for step in steps:
                self.assertTrue(0.5 <= step <= 2)
                total *= step
            self.assertAlmostEqual(total, speed, places=3)


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg is not installed")
class VideoScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.samples = Path(temp.name)
        # Six seconds: three quiet, three loud. The odd size catches encoders that need even sides.
        cls.clip = cls.samples / "clip.mp4"
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=6", "-f", "lavfi", "-i",
               "sine=440:r=44100:d=6,volume='if(lt(t,3),0.1,1)':eval=frame", "-c:v", "libx264", "-crf", 12,
               "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", cls.clip)
        cls.silent = cls.samples / "silent.mkv"
        ffmpeg("-f", "lavfi", "-i", "testsrc=s=321x241:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv444p", cls.silent)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def run_script(self, script, *args, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], cwd=str(self.dir),
                                stdin=subprocess.DEVNULL, capture_output=True)
        text = (result.stdout + result.stderr).decode("utf-8", "replace")
        self.assertEqual(result.returncode == 0, ok, text)
        self.assertNotIn("Traceback", text)
        self.assertEqual([p for p in self.dir.iterdir() if p.name.startswith(".partial")], [])
        return text

    def test_gif(self):
        out = self.dir / "a.gif"
        self.run_script("video_to_gif.py", self.clip, "--start", 1, "--end", "0:03", "--width", 200, "-o", out)
        info = probe(out)
        self.assertEqual(info["streams"][0]["width"], 200)
        self.assertAlmostEqual(info["seconds"], 2, delta=0.15)

    def test_gif_fits_size(self):
        out = self.dir / "a.gif"
        self.run_script("video_to_gif.py", self.clip, "--end", 2, "--max-mb", 0.15, "-o", out)
        self.assertLessEqual(out.stat().st_size, 150000)

    def test_gif_odd_size_without_sound(self):
        self.run_script("video_to_gif.py", self.silent, "-o", self.dir)
        self.assertTrue((self.dir / "silent.gif").is_file())

    def test_compress(self):
        out = self.dir / "a.mp4"
        self.run_script("compress_video.py", self.clip, "--size", 180, "-o", out)
        info = probe(out)
        self.assertEqual((info["streams"][0]["width"], info["streams"][0]["height"]), (320, 180))
        self.assertEqual(info["kinds"], ["video", "audio"])
        self.assertLess(out.stat().st_size, self.clip.stat().st_size)

    def test_compress_fits_size(self):
        for codec in ("h264", "h265"):
            with self.subTest(codec):
                out = self.dir / f"{codec}.mp4"
                self.run_script("compress_video.py", self.clip, "--target-mb", 0.5, "--codec", codec, "-o", out)
                self.assertLessEqual(out.stat().st_size, 500000)

    def test_compress_keeps_nothing_when_it_does_not_help(self):
        small = self.dir / "small.mp4"
        self.run_script("compress_video.py", self.clip, "--quality", "low", "--size", 90, "-o", small)
        self.assertIn("nothing saved", self.run_script("compress_video.py", small, "--quality", "high", ok=False))
        self.assertEqual([p.name for p in self.dir.iterdir()], ["small.mp4"])

    def loudness_gap(self, path):
        """Difference in average volume between the loud and quiet halves."""
        levels = []
        for start in (0.5, 4):
            text = subprocess.run(["ffmpeg", "-nostdin", "-ss", str(start), "-t", "1.5", "-i", str(path), "-vn", "-af",
                                   "volumedetect", "-f", "null", "-"], stderr=subprocess.PIPE).stderr.decode()
            levels.append(float(text.split("mean_volume:")[1].split("dB")[0]))
        return levels[1] - levels[0]

    def test_level_audio_narrows_the_gap_and_keeps_the_picture(self):
        gaps = [self.loudness_gap(self.clip)]
        for strength in ("light", "medium", "strong"):
            out = self.dir / f"{strength}.mp4"
            self.run_script("level_audio.py", self.clip, "--strength", strength, "-o", out)
            gaps.append(self.loudness_gap(out))
        self.assertEqual(gaps, sorted(gaps, reverse=True))
        self.assertLess(gaps[3], gaps[0] / 2)
        frames = [subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
                                 stdout=subprocess.PIPE).stdout for p in (self.clip, out)]
        self.assertEqual(*frames)

    def test_level_audio_reaches_the_loudness_for_mono_stereo_and_surround(self):
        for channels in (1, 2, 6):
            for loudness in (-23, -16):
                with self.subTest(channels=channels, loudness=loudness):
                    source = self.dir / f"{channels}.mkv"
                    ffmpeg("-f", "lavfi", "-i", "anoisesrc=color=pink:d=20:seed=1,"
                           "volume='if(lt(mod(t,8),4),0.03,0.2)':eval=frame", "-ac", channels, "-c:a", "pcm_s16le", source)
                    self.run_script("level_audio.py", source, "--loudness", loudness, "--overwrite")
                    text = subprocess.run(["ffmpeg", "-nostdin", "-i", str(self.dir / f"{channels}-leveled.mkv"),
                                           "-af", "ebur128", "-f", "null", "-"], stderr=subprocess.PIPE).stderr.decode()
                    self.assertAlmostEqual(float(text.split("I:")[-1].split("LUFS")[0]), loudness, delta=1.5)

    def test_level_audio_with_a_silent_track(self):
        source = self.dir / "two.mkv"
        ffmpeg("-i", self.clip, "-f", "lavfi", "-t", 6, "-i", "anullsrc", "-map", 0, "-map", 1, "-c:v", "copy", source)
        self.assertIn("track 2 is silent", self.run_script("level_audio.py", source))
        self.assertEqual(probe(self.dir / "two-leveled.mkv")["kinds"], ["video", "audio", "audio"])

    def test_speed(self):
        for speed, seconds in ((4, 1.5), (0.5, 12)):
            with self.subTest(speed):
                self.run_script("change_speed.py", speed, self.clip, "-o", self.dir)
                info = probe(self.dir / f"clip-{speed}x.mp4")
                self.assertEqual(info["streams"][0]["r_frame_rate"], "30/1")
                for stream in info["streams"]:
                    self.assertAlmostEqual(float(stream["duration"]), seconds, delta=0.15)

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

    def test_wide_pixels_keep_their_shape(self):
        source = self.dir / "wide.mkv"
        ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x240:d=1", "-vf", "setsar=2", "-c:v", "libx264", source)
        self.run_script("video_to_gif.py", source, "--width", 320)
        stream = probe(self.dir / "wide.gif")["streams"][0]
        self.assertEqual((stream["width"], stream["height"]), (320, 120))

    def test_preview_when_sound_outlasts_the_picture(self):
        source = self.dir / "long.mkv"
        ffmpeg("-i", self.silent, "-f", "lavfi", "-t", 8, "-i", "anullsrc", "-c:v", "copy", source)
        self.assertIn("picture ends", self.run_script("preview_sheet.py", source))

    def test_speed_mute(self):
        self.run_script("change_speed.py", 2, self.clip, "--mute", "-o", self.dir)
        self.assertEqual(probe(self.dir / "clip-2x.mp4")["kinds"], ["video"])

    def test_trim(self):
        self.run_script("trim_video.py", self.clip, "--start", 2, "--end", 5, "--exact", "-o", "exact.mp4")
        self.assertAlmostEqual(probe(self.dir / "exact.mp4")["seconds"], 3, delta=0.1)
        self.run_script("trim_video.py", self.clip, "--end", 3, "-o", "fast.mp4")
        self.assertAlmostEqual(probe(self.dir / "fast.mp4")["seconds"], 3, delta=0.2)

    def test_join_mixed_clips(self):
        self.run_script("join_videos.py", self.clip, self.silent, self.clip, "-o", "all.mp4")
        info = probe(self.dir / "all.mp4")
        self.assertEqual((info["streams"][0]["width"], info["streams"][0]["height"]), (640, 360))
        for stream in info["streams"]:
            self.assertAlmostEqual(float(stream["duration"]), 14, delta=0.2)

    def test_extract_audio(self):
        for kind, ending in (("mp3", "mp3"), ("opus", "opus"), ("wav", "wav"), ("original", "m4a")):
            with self.subTest(kind):
                self.run_script("extract_audio.py", self.clip, "--format", kind, "-o", self.dir)
                info = probe(self.dir / f"clip.{ending}")
                self.assertEqual(info["kinds"], ["audio"])
                self.assertAlmostEqual(info["seconds"], 6, delta=0.15)

    def test_preview_sheet(self):
        text = self.run_script("preview_sheet.py", self.clip, "--columns", 3, "--rows", 2, "-o", "a%d.jpg")
        self.assertIn("Row 2", text)
        (self.dir / "a%d.jpg").rename(self.dir / "sheet.jpg")  # ffprobe would take %d for a number
        self.assertEqual(probe(self.dir / "sheet.jpg")["streams"][0]["width"], 3 * 320 + 2 * 6 + 12)

    def test_never_replaces_the_original(self):
        copy = self.dir / "clip.mp4"
        shutil.copy(str(self.clip), str(copy))
        before = copy.read_bytes()
        outputs = [copy]
        if os.name == "posix":
            (self.dir / "soft.mp4").symlink_to(copy)
            os.link(str(copy), str(self.dir / "hard.mp4"))
            outputs += [self.dir / "soft.mp4", self.dir / "hard.mp4"]
        for out in outputs:
            for script, extra in (("compress_video.py", []), ("change_speed.py", [2]), ("level_audio.py", []),
                                  ("trim_video.py", ["--end", 1]), ("join_videos.py", [copy])):
                with self.subTest(script=script, out=out.name):
                    self.run_script(script, *extra, copy, "-o", out, "--overwrite", ok=False)
        self.assertEqual(copy.read_bytes(), before)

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

    def silences(self, path):
        """Times when silence starts or ends, with gaps in the sound counted as silence."""
        text = subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-vn", "-af",
                               "aresample=async=1:first_pts=0,silencedetect=d=0.5", "-f", "null", "-"],
                              stderr=subprocess.PIPE).stderr.decode()
        return [float(part.split()[0]) for part in re.split("silence_(?:start|end): ", text)[1:]]

    def test_sound_stays_in_step_after_gaps(self):
        source = self.dir / "gaps.mkv"
        # Moves later sound back to leave gaps. aselect can't make them, because it drops nothing in ffmpeg 8.0.1.
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=160x120:r=25:d=20", "-f", "lavfi", "-i", "sine=440:d=16", "-af",
               "asetpts='PTS+2/TB*gte(PTS*TB,3)+2/TB*gte(PTS*TB,9)'", "-c:v", "libx264", "-c:a", "pcm_s16le", source)
        expected = self.silences(source)
        self.assertEqual(len(expected), 4)
        self.run_script("level_audio.py", source)
        self.run_script("change_speed.py", 1, source)
        for name in ("gaps-leveled.mkv", "gaps-1x.mp4"):
            with self.subTest(name):
                actual = self.silences(self.dir / name)
                self.assertEqual(len(actual), 4)
                for left, right in zip(actual, expected):
                    self.assertAlmostEqual(left, right, delta=0.06)

    def test_never_replaces_another_input(self):
        shutil.copy(str(self.clip), str(self.dir / "a.mp4"))
        ffmpeg("-i", self.clip, "-t", 2, self.dir / "a.mp3")
        before = (self.dir / "a.mp3").read_bytes()
        self.run_script("extract_audio.py", "a.mp4", "a.mp3", "--overwrite", ok=False)
        self.assertEqual((self.dir / "a.mp3").read_bytes(), before)

    def test_two_inputs_never_share_an_output(self):
        shutil.copy(str(self.clip), str(self.dir / "a.mp4"))
        shutil.copy(str(self.silent), str(self.dir / "a.mkv"))
        text = self.run_script("video_to_gif.py", "a.mp4", "a.mkv", "--overwrite", ok=False)
        self.assertIn("just made from another input", text)
        self.assertEqual(probe(self.dir / "a.gif")["streams"][0]["width"], 480)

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

    def test_level_audio_keeps_cover_art(self):
        ffmpeg("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", 1, self.dir / "cover.png")
        for ending in ("mp3", "m4a", "flac"):
            with self.subTest(ending):
                song = self.dir / f"song.{ending}"
                ffmpeg("-i", self.clip, "-i", self.dir / "cover.png", "-map", "0:a", "-map", 1, "-c:v", "copy",
                       "-disposition:v", "attached_pic", song)
                self.run_script("level_audio.py", song)
                self.assertEqual(sorted(probe(self.dir / f"song-leveled.{ending}")["kinds"]), ["audio", "video"])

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

    def test_gif_without_a_picture_explains_itself(self):
        self.assertIn("no picture", self.run_script("video_to_gif.py", self.clip, "--start", 5.995, "-o", self.dir, ok=False))

    @unittest.skipUnless(os.name == "posix", "needs Unix signals")
    def test_cleans_up_when_killed(self):
        source = self.dir / "big.mp4"
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=30", "-c:v", "libx264", "-preset", "ultrafast", source)
        for number in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(number):
                process = subprocess.Popen([sys.executable, str(SCRIPTS / "compress_video.py"), str(source),
                                            "--preset", "veryslow"], stderr=subprocess.DEVNULL)
                deadline = time.monotonic() + 20
                while not list(self.dir.glob(".partial*")) and time.monotonic() < deadline:
                    time.sleep(0.05)
                process.send_signal(number)
                self.assertEqual(process.wait(timeout=20), 1)
                self.assertEqual([p.name for p in self.dir.iterdir()], ["big.mp4"])


if __name__ == "__main__":
    unittest.main()
