import argparse
import contextlib
import io
import json
import os
import signal
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

from tests.helpers import ScriptTest, lock, needs_locks, needs_symlinks
from tests.video.media import VideoScriptTest, codecs, colors, ffmpeg, sides, turn

import stabilize_video
import video_common
from video_common import (CrashError, Media, VideoError, audio_codec, audio_options, check_length,
                          choose_output, clock, even, even_size, filter_value, h264, has_filter, number, redraw, require, run, run_each, safe_output,
                          subtitle_options, timestamp, track_names)


def media(path="a.mkv", duration=10, video=None, audio=(), subtitles=()):
    """What ffprobe would have said about a file, without the file."""
    made = Media.__new__(Media)
    made.path, made.duration, made.video = Path(path), duration, video
    made.audio, made.subtitles = list(audio), list(subtitles)
    return made


class ParsingTest(unittest.TestCase):
    def test_timestamps(self):
        for text, seconds in {"90": 90, "1:30": 90, "0:01:30.5": 90.5}.items():
            self.assertEqual(timestamp(text), seconds)
        for text in ("", "abc", "-5", "1:75", "1:2:3:4", "nan", "inf"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                timestamp(text)

    def test_numbers(self):
        self.assertEqual(number(1, 5, int)("5"), 5)
        for text in ("0", "6", "2.5", "x"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                number(1, 5, int)(text)
        with self.assertRaises(argparse.ArgumentTypeError):
            number(1, 5)("nan")

    def test_clock(self):
        self.assertEqual([clock(0), clock(90.9), clock(3661)], ["0:00:00", "0:01:30", "1:01:01"])


class CrashTest(unittest.TestCase):
    def test_a_crash_is_not_an_ordinary_error(self):
        for code, kind in ((-11, CrashError), (0xC0000005, CrashError), (1, VideoError)):
            with self.subTest(code), mock.patch("subprocess.run", return_value=mock.Mock(returncode=code)):
                with self.assertRaises(VideoError) as caught:
                    video_common.ffmpeg("a.mp4")
                self.assertIs(type(caught.exception), kind)

    def test_stabilizing_survives_one_crash(self):
        for problems, worked in (([CrashError("x"), None], True), ([CrashError("x"), CrashError("x")], False),
                                 ([VideoError("x")], False)):
            args = argparse.Namespace(strength="light", keep_edges=False, output=None, inputs=[], overwrite=False)
            made = mock.Mock(return_value=media(video={"width": 64, "height": 64}))
            with self.subTest(problems), mock.patch.multiple(
                    stabilize_video, Media=made, has_filter=mock.Mock(return_value=True),
                    ffmpeg=mock.DEFAULT, note=mock.DEFAULT, redraw=mock.Mock(side_effect=problems)):
                with contextlib.nullcontext() if worked else self.assertRaises(VideoError):
                    stabilize_video.stabilize(Path("a.mp4"), args)


class OptionsTest(unittest.TestCase):
    def test_even(self):
        self.assertEqual([even(value) for value in (0, 1, 2, 3.1, 101, 102)], [2, 2, 2, 4, 100, 102])

    def test_audio_options(self):
        tracks = [{"channels": 6}, {}]
        self.assertEqual(audio_options(tracks, ".mp4"), ["-c:a:0", "aac", "-b:a:0", "384k", "-c:a:1", "aac", "-b:a:1", "128k"])
        self.assertEqual(audio_options(tracks[:1], ".wav"), ["-c:a:0", "pcm_s16le"])


class MediaTest(unittest.TestCase):
    def test_frame_rate(self):
        for rates, expected in ((("30000/1001", "60/1"), Fraction(30000, 1001)),
                                (("0/0", "25/1"), 25),  # unknown average
                                (("0/0", "90000/1"), 30),  # nonsense, so a usual rate instead
                                (("x", "1000/1"), 30)):
            with self.subTest(rates):
                video = dict(zip(("avg_frame_rate", "r_frame_rate"), rates))
                self.assertEqual(media(video=video).fps(), expected)

    def test_display_size(self):
        for extra, expected in (({}, (720, 480)),
                                ({"sample_aspect_ratio": "2:1"}, (1440, 480)),
                                ({"sample_aspect_ratio": "0:1"}, (720, 480)),
                                ({"sample_aspect_ratio": "1:0"}, (720, 480)),
                                ({"tags": {"rotate": "90"}}, (480, 720)),
                                ({"tags": {"rotate": "180"}}, (720, 480)),
                                ({"side_data_list": [{"rotation": -90}]}, (480, 720))):
            with self.subTest(extra):
                self.assertEqual(media(video={"width": 720, "height": 480, **extra}).display_size(), expected)

    def test_length_of_tracks(self):
        plain, matroska = {"duration": "4.5"}, {"tags": {"DURATION": "00:01:30.500000000"}}
        self.assertEqual(media().length([plain]), 4.5)
        self.assertEqual(media().length([plain, matroska]), 90.5)
        self.assertEqual(media(duration=7).length([plain, {}]), 7)
        self.assertIsNone(media().length([]))

    def test_missing_parts(self):
        for check in ("need_video", "need_audio"):
            with self.subTest(check), self.assertRaises(VideoError):
                getattr(media(), check)()
        for duration in (None, 0):
            with self.subTest(duration), self.assertRaises(VideoError):
                media(duration=duration).need_duration()
        self.assertEqual(media().need_duration(), 10)

    def test_hdr_is_mentioned(self):
        for transfer, mentioned in (("smpte2084", True), ("arib-std-b67", True), ("bt709", False)):
            errors = io.StringIO()
            with self.subTest(transfer), contextlib.redirect_stderr(errors):
                media(video={"color_transfer": transfer}).warn_if_hdr()
                self.assertEqual("HDR" in errors.getvalue(), mentioned)


class OptionTest(unittest.TestCase):
    def test_subtitles(self):
        text, picture, mp4 = {"codec_name": "subrip"}, {"codec_name": "dvd_subtitle"}, {"codec_name": "mov_text"}
        for path, tracks, kind, codec in (("a.mkv", [text], ".mkv", "copy"), ("a.mkv", [text], ".mp4", "mov_text"),
                                          ("a.mp4", [mp4], ".mkv", "srt"), ("a.avi", [picture], ".mkv", "copy"),
                                          ("a.mkv", [text, picture], ".mp4", None), ("a.mkv", [], ".mp4", None)):
            with self.subTest(path=path, kind=kind, codec=codec), contextlib.redirect_stderr(io.StringIO()) as errors:
                options = subtitle_options(media(path, subtitles=tracks), kind)
                self.assertEqual(options[-1:], [codec] if codec else [])
                self.assertEqual("not carried over" in errors.getvalue(), bool(tracks) and not codec)

    def test_audio_codecs(self):
        for kind, channels, expected in ((".MP3", 2, ["libmp3lame", "192k"]), (".webm", 2, ["libopus", "128k"]),
                                         (".opus", 8, ["libopus", "510k"]), (".flac", 2, ["flac", None]),
                                         (".wav", 2, ["pcm_s16le", None]), (".mp4", 1, ["aac", "128k"]),
                                         (".mp4", 6, ["aac", "384k"])):
            with self.subTest(kind=kind, channels=channels):
                self.assertEqual(audio_codec(kind, channels), expected)

    def test_track_names(self):
        tracks = [{}, {"tags": {"language": "fre", "title": "Notes", "other": "x"}}]
        self.assertEqual(track_names(tracks),
                         ["-metadata:s:a:1", "language=fre", "-metadata:s:a:1", "title=Notes"])

    def test_video_plays_nearly_everywhere(self):
        self.assertEqual(h264(18)[-2:], ["-pix_fmt", "yuv420p"])


class OutputTest(ScriptTest):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(video_common, "WRITTEN", [])
        patch.start()
        self.addCleanup(patch.stop)

    def test_choose_output(self):
        source = self.dir / "a.mov"
        for output, expected in ((None, self.dir / "a-new.mp4"), (self.dir, self.dir / "a-new.mp4"),
                                 (Path("b.mkv"), Path("b.mkv"))):
            with self.subTest(output):
                self.assertEqual(choose_output(source, output, "-new", ".mp4"), expected)
        with self.assertRaisesRegex(VideoError, "not an existing folder"):
            choose_output(source, self.dir / "missing", "-new", ".mp4")

    def test_the_web_app_learns_what_was_made(self):
        results = self.dir / "list"
        with mock.patch.dict(os.environ, {"HELPFUL_RESULTS": str(results)}):
            for name in ("a.mp4", "é.mp4"):
                with safe_output(self.dir / name, [], False) as partial:
                    partial.write_text("x")
            with self.assertRaises(VideoError), safe_output(self.dir / "b.mp4", [], False):
                pass
        self.assertEqual([json.loads(line) for line in results.read_text().splitlines()],
                         [str(self.dir / "a.mp4"), str(self.dir / "é.mp4")])
        with mock.patch.dict(os.environ, {"HELPFUL_RESULTS": str(self.dir / "missing" / "list")}):
            with safe_output(self.dir / "c.mp4", [], False) as partial:  # which must work all the same
                partial.write_text("x")
        self.assertTrue((self.dir / "c.mp4").exists())

    def test_result_appears_only_on_success(self):
        target = self.dir / "a.mp4"
        with safe_output(target, [], False) as partial:
            partial.write_text("new")
            self.assertFalse(target.exists())
        self.assertEqual(target.read_text(), "new")

    def test_failure_leaves_the_old_result(self):
        self.make({"a.mp4": "old"})
        target = self.dir / "a.mp4"
        for error in (RuntimeError, KeyboardInterrupt):
            with self.subTest(error), self.assertRaises(error), safe_output(target, [], True) as partial:
                partial.write_text("half")
                raise error
        for text in (None, ""):
            with self.subTest(text), self.assertRaisesRegex(VideoError, "produced nothing"), \
                    safe_output(target, [], True) as partial:
                if text is not None:
                    partial.write_text(text)
        self.assertEqual(self.names(), ["a.mp4"])
        self.assertEqual(target.read_text(), "old")

    def test_refuses_unsafe_targets(self):
        self.make({"source.mp4": "1", "done.mp4": "2", "old.mp4": "3", "folder/x": "4"})
        video_common.WRITTEN.append(self.dir / "done.mp4")
        for name, overwrite, message in (("source.mp4", True, "replace the original"), ("folder", True, "is a folder"),
                                         ("done.mp4", True, "just made from another"), ("no/a.mp4", True, "folder not"),
                                         ("old.mp4", False, "already exists")):
            with self.subTest(name), self.assertRaisesRegex(VideoError, message), \
                    safe_output(self.dir / name, [self.dir / "source.mp4"], overwrite):
                self.fail("the script would have gone ahead")

    def test_a_file_that_appears_in_the_meantime_needs_overwrite_too(self):
        # Such as from two runs in the web app at once.
        for overwrite, kept in ((False, "theirs"), (True, "ours")):
            target = self.dir / "a.mp4"
            with self.subTest(overwrite), contextlib.suppress(VideoError) if overwrite else \
                    self.assertRaisesRegex(VideoError, "in the meantime"):
                with safe_output(target, [], overwrite) as partial:
                    partial.write_text("ours")
                    target.write_text("theirs")
            self.assertEqual([(path.name, path.read_text()) for path in self.dir.iterdir()], [("a.mp4", kept)])

    @needs_symlinks
    def test_a_broken_link_needs_overwrite_too(self):
        (self.dir / "a.mp4").symlink_to("missing")
        with self.assertRaisesRegex(VideoError, "already exists"), safe_output(self.dir / "a.mp4", [], False):
            self.fail("the script would have gone ahead")

    @unittest.skipUnless(os.name == "posix", "needs Unix signals")
    def test_nohup_keeps_a_job_running(self):
        for name in ("SIGHUP", "SIGTERM"):
            number = getattr(signal, name)
            self.addCleanup(signal.signal, number, signal.getsignal(number))
        signal.signal(signal.SIGHUP, signal.SIG_IGN)  # what nohup does
        # Standard output may be replaced by the test runner, so leave it out of this.
        with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            video_common.prepare()
        self.assertEqual(signal.getsignal(signal.SIGHUP), signal.SIG_IGN)
        self.assertEqual(signal.getsignal(signal.SIGTERM), video_common.stop)

    def test_missing_tool_says_how_to_install_it(self):
        with self.assertRaisesRegex(VideoError, "sudo apt install some-package"):
            require("no-such-tool", "some-package")

    def test_run_shows_known_problems_in_one_line(self):
        for error, message in ((VideoError("too odd"), "Error: too odd"), (OSError("disk full"), "Error: disk full"),
                               (KeyboardInterrupt(), "Stopped.")):
            with self.subTest(message), mock.patch.object(video_common, "prepare"):
                with self.assertRaises(SystemExit) as caught:
                    run(mock.Mock(side_effect=error))
                self.assertEqual(caught.exception.code, message)

    def test_run_each(self):
        args = argparse.Namespace(inputs=["a", "b", "c"], output=None)
        action = mock.Mock(side_effect=[None, VideoError("too odd"), None])
        with mock.patch.object(video_common, "prepare"), contextlib.redirect_stderr(io.StringIO()) as errors:
            with self.assertRaises(SystemExit) as caught:
                run_each(args, action)
            self.assertEqual(caught.exception.code, 1)
            self.assertEqual(action.call_count, 3)
            self.assertEqual(errors.getvalue(), "Error: b: too odd\n")
            with self.assertRaisesRegex(SystemExit, "Stopped"):
                run_each(args, mock.Mock(side_effect=KeyboardInterrupt))
            args.output = self.dir / "one.mp4"
            with self.assertRaisesRegex(SystemExit, "must be an existing folder"):
                run_each(args, action)


class RealFileTest(VideoScriptTest):
    def test_reads_a_real_file(self):
        found = Media(self.clip)
        self.assertEqual((found.display_size(), found.fps(), len(found.audio)), ((640, 360), 30, 1))
        self.assertAlmostEqual(found.duration, 6, delta=0.1)

    def test_cover_art_is_not_a_video(self):
        ffmpeg("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", 1, self.dir / "cover.png")
        ffmpeg("-i", self.tone, "-i", self.dir / "cover.png", "-map", 0, "-map", 1, "-disposition:v", "attached_pic",
               self.dir / "song.mp3")
        self.assertIsNone(Media(self.dir / "song.mp3").video)

    def test_refuses_what_is_not_media(self):
        self.make({"a.mp4": "text"})
        for name, message in (("a.mp4", "can't read"), ("missing.mp4", "not found")):
            with self.subTest(name), self.assertRaisesRegex(VideoError, message):
                Media(self.dir / name)

    def test_check_length(self):
        check_length(self.clip, 6)
        check_length(self.clip, None)
        with self.assertRaisesRegex(VideoError, "may be damaged"):
            check_length(self.clip, 12)

    def test_redraw(self):
        source = self.dir / "a.mkv"
        ffmpeg("-i", self.clip, "-i", self.tone, "-map", "0:v", "-map", "0:a", "-map", "1:a", "-t", 1, "-vf",
               "scale=321:241,setsar=2,format=yuv444p", "-c:v", "libx264", source)
        args = argparse.Namespace(overwrite=False)
        media = Media(source)
        self.assertEqual(even_size(media), (642, 240))
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            redraw(media, self.dir / "b.mp4", "[in]negate[out]", args)
        self.assertIn("642x240", printed.getvalue())
        self.assertEqual((codecs(self.dir / "b.mp4"), sides(self.dir / "b.mp4")), (["h264", "aac", "aac"], (642, 240)))
        with self.assertRaisesRegex(VideoError, "would replace the original"):
            redraw(media, source, "[in]null[out]", argparse.Namespace(overwrite=True))
        with self.assertRaisesRegex(VideoError, "must end in"):
            redraw(media, self.dir / "b.webm", "[in]null[out]", args)

    def test_redraw_gets_an_upright_picture(self):
        turn(self.clip, self.dir / "a.mp4")
        media = Media(self.dir / "a.mp4")
        self.assertIn(media.rotation(), (90, 270))
        with contextlib.redirect_stdout(io.StringIO()):
            redraw(media, self.dir / "b.mp4", "[in]null[out]", argparse.Namespace(overwrite=False))
        self.assertEqual((sides(self.dir / "b.mp4"), Media(self.dir / "b.mp4").rotation()), ((360, 640), 0))
        for one, two in zip(colors(self.dir / "a.mp4", 1, 2, 2), colors(self.dir / "b.mp4", 1, 2, 2)):
            for before, after in zip(one, two):
                self.assertAlmostEqual(before, after, delta=8)

    def test_file_names_in_filters(self):
        name = "it's, [odd]; 100%=a.srt"
        self.make({name: "1\n00:00:00,000 --> 00:00:09,000\nHello\n"})
        ffmpeg("-i", self.clip, "-t", 0.1, "-vf", f"subtitles=filename={filter_value((self.dir / name).as_posix())}",
               self.dir / "a.mp4")

    def test_has_filter(self):
        self.assertTrue(has_filter("scale"))
        self.assertFalse(has_filter("scal"))

    def test_says_why_a_file_cannot_be_used(self):
        self.make({"notes.txt": "dear diary\n" * 50, "folder.mp4/x": ""})
        for name, message in (("notes.txt", "a text file|can't read"), ("folder.mp4", "is a folder")):
            with self.subTest(name), self.assertRaisesRegex(VideoError, message):
                Media(self.dir / name)

    @needs_locks
    def test_says_if_a_file_is_locked(self):
        self.make({"a.mp4": "1"})
        self.addCleanup(lock(self.dir / "a.mp4"))
        with self.assertRaisesRegex(VideoError, "permission|can't read"):  # Windows can't tell in advance
            Media(self.dir / "a.mp4")


if __name__ == "__main__":
    unittest.main()
