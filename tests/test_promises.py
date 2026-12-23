"""Promises that every script which saves files makes, tried with each of them.

A new script has to be added to EXAMPLES, or the first test fails.
"""
import concurrent.futures
import copy
import functools
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT, ScriptTest
from tests.images.pictures import PIL
from tests.video.media import HAVE_FFMPEG, ffmpeg

# How to use each script on one small file: the type of that file, and what the script needs besides it.
EXAMPLES = {
    "audio": {
        "audio_effects": ("wav", "echo"),
        "clean_audio": ("wav",),
        "draw_audio": ("wav", "wave"),
        "join_audio": ("wav",),
        "split_audio": ("wav", "--parts", "2"),
        "trim_audio": ("wav", "--end", "1"),
        "trim_silence": ("wav",),
    },
    "data": {
        "clean_table": ("csv",),
        "convert_table": ("csv", "--to", "json"),
    },
    "images": {
        "adjust_images": ("png", "--brightness", "10"),
        "animate_images": ("png",),
        "carve_images": ("png", "--width", "60"),
        "image_effects": ("png", "sepia"),
        "make_collage": ("png",),
        "remove_photo_info": ("jpg",),
        "shrink_images": ("png", "--max-size", "40"),
    },
    "video": {
        "add_captions": ("mp4", "--text", "Hello"),
        "add_watermark": ("mp4", "--text", "Hello"),
        "change_sound": ("mp4", "--mute"),
        "change_speed": ("mp4", "2"),
        "compress_video": ("mp4",),
        "convert_video": ("mp4", "--to", "mkv"),
        "extract_audio": ("mp4",),
        "join_videos": ("mp4",),
        "level_audio": ("mp4",),
        "make_slideshow": ("png", "--seconds", "1", "--size", "720p"),
        "preview_sheet": ("mp4",),
        "remove_black_bars": ("mp4",),
        "resize_video": ("mp4", "--width", "64"),
        "rotate_video": ("mp4", "left"),
        "stabilize_video": ("mp4",),
        "trim_video": ("mp4", "--end", "1"),
        "video_effects": ("mp4", "sepia"),
        "video_to_gif": ("mp4",),
    },
}

# Scripts that save in another way with some options, which has to keep the same promises.
OTHER_WAYS = {
    "add_captions --switchable": ("mp4", "--text", "Hello", "--switchable"),
    "trim_video --remove": ("mp4", "--remove", "0.5-1"),
    "video_effects --try-at": ("mp4", "sepia", "--try-at", "1"),
}

JOIN = ("join_audio", "join_videos", "animate_images")  # they need at least two files
# Everything here means something to a shell, to ffmpeg's filters, or to a format string.
AWKWARD = "é 100%d it's [1],;="


@functools.lru_cache(maxsize=None)
def samples():
    """Make one small file of each type, and return {type: contents}."""
    made = {"csv": b"name,age\nAnn,30\nBob,31\n"}
    if not HAVE_FFMPEG:
        return made
    with tempfile.TemporaryDirectory() as folder:
        # The black edge is for remove_black_bars, and the high quality leaves something to do for compress_video.
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=128x80:r=10:d=2,pad=128:112:0:16", "-f", "lavfi", "-i", "sine=440:d=2",
               "-c:v", "libx264", "-crf", 1, "-pix_fmt", "yuv420p", "-c:a", "aac", f"{folder}/a.mp4")
        # The pause in the middle is for trim_silence.
        ffmpeg("-f", "lavfi", "-i", "sine=440:d=3,volume=0:enable='between(t,1,2)'", f"{folder}/a.wav")
        for kind in ("png", "jpg"):
            ffmpeg("-f", "lavfi", "-i", "testsrc2=s=80x64", "-frames:v", 1, "-update", 1, f"{folder}/a.{kind}")
        for path in Path(folder).iterdir():
            made[path.suffix[1:]] = path.read_bytes()
    return made


def scripts_that_save():
    """Return {category: names} of the scripts that have an --overwrite option."""
    result = subprocess.run([sys.executable, str(ROOT / "webapp" / "describe.py")], check=True, stdout=subprocess.PIPE)
    found = {}
    for script in json.loads(result.stdout.decode()):
        if any(option["name"] == "overwrite" for option in script["options"]):
            found.setdefault(script["category"], set()).add(script["id"])
    return found


class PromisesTest(ScriptTest):
    def try_each(self, category, check):
        """Call a check for every script in a category, each with a folder of its own that holds one file."""
        # GitHub sets CI. There, missing software must fail the tests instead of quietly skipping most of them.
        if not os.environ.get("CI"):
            if category != "data" and not HAVE_FFMPEG:
                self.skipTest("ffmpeg is not installed")
            if category == "images" and not (PIL and importlib.util.find_spec("numpy")):
                self.skipTest("Pillow or NumPy is not installed")
        samples()  # now, so that it isn't made several times at once

        ways = {**EXAMPLES[category], **(OTHER_WAYS if category == "video" else {})}

        def attempt(way):
            script = way.split()[0]
            kind, *needs = ways[way]
            own = copy.copy(self)  # the same test, but in another folder
            own.category, own.dir = category, self.dir / way.replace(" ", "")
            own.dir.mkdir()
            name = f"{AWKWARD}.{kind}"
            (own.dir / name).write_bytes(samples()[kind])
            check(own, f"{script}.py", [*needs, "--overwrite", *[name] * (2 if script in JOIN else 1)], name)

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for way, tried in {way: pool.submit(attempt, way) for way in ways}.items():
                with self.subTest(way):
                    tried.result()

    def contents(self):
        return {name: (self.dir / name).read_bytes() for name in self.names()}

    def check_results(self, script, command, name):
        """A result is replaced only if that is asked for, and never if it is an original of the same run."""
        original = self.contents()
        self.run_script(script, *command)
        made = self.contents()
        self.assertEqual(made[name], original[name])
        results = sorted(made.keys() - original.keys())
        self.assertTrue(results, "it made nothing")
        self.assertFalse([result for result in results if "partial" in result])

        # Other contents, because the same ones could have been made again.
        (self.dir / results[0]).write_bytes(b"precious")
        before = self.contents()
        text = self.run_script(script, *(word for word in command if word != "--overwrite"), ok=False)
        self.assertIn("--overwrite", text)
        self.assertEqual(self.contents(), before)
        if script not in ("trim_audio.py", "trim_video.py", "add_captions.py"):  # which take only one file
            # With real contents again, because nonsense would be refused anyway. The date shows whether it was replaced.
            (self.dir / results[0]).write_bytes(made[results[0]])
            os.utime(self.dir / results[0], (1000, 1000))
            self.run_script(script, *command, results[0], ok=False)
            self.assertEqual((self.dir / results[0]).stat().st_mtime, 1000)

    def check_originals(self, script, command, name):
        """The original is never replaced, and a file that can't be read leaves nothing behind."""
        before = self.contents()
        if script != "split_audio.py":  # which makes several files, so it takes only a folder
            text = self.run_script(script, "-o", name, *command, ok=False)
            self.assertRegex(text, "replace the original|must end in")
            self.assertEqual(self.contents(), before)
        (self.dir / name).write_bytes(b"\0nonsense" * 100)
        before = self.contents()
        self.run_script(script, *command, ok=False)
        self.assertEqual(self.contents(), before)

    def test_every_script_that_saves_a_file_is_tried(self):
        self.assertEqual({category: set(scripts) for category, scripts in EXAMPLES.items()}, scripts_that_save())

    def test_results_are_kept_audio(self):
        self.try_each("audio", PromisesTest.check_results)

    def test_results_are_kept_data(self):
        self.try_each("data", PromisesTest.check_results)

    def test_results_are_kept_images(self):
        self.try_each("images", PromisesTest.check_results)

    def test_results_are_kept_video(self):
        self.try_each("video", PromisesTest.check_results)

    def test_originals_are_kept_audio(self):
        self.try_each("audio", PromisesTest.check_originals)

    def test_originals_are_kept_data(self):
        self.try_each("data", PromisesTest.check_originals)

    def test_originals_are_kept_images(self):
        self.try_each("images", PromisesTest.check_originals)

    def test_originals_are_kept_video(self):
        self.try_each("video", PromisesTest.check_originals)


if __name__ == "__main__":
    unittest.main()
