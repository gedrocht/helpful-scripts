import argparse
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.audio.recordings import AudioScriptTest, recording
from tests.video.media import ffmpeg, probe

import split_audio
from split_audio import file_name, nearest_pause


class SplitAudioTest(AudioScriptTest):
    def book(self):
        """Make an audiobook with three chapters, one of them without a title."""
        notes = self.dir / "notes.txt"
        notes.write_text(";FFMETADATA1\ntitle=Book\n" + "".join(
            f"[CHAPTER]\nTIMEBASE=1/1\nSTART={start}\nEND={end}\n{title}"
            for start, end, title in ((0, 9, "title=1/3: Start?\n"), (9, 20, "title=Middle\n"), (20, 30, ""))))
        book = self.dir / "book.m4b"
        ffmpeg("-i", recording(), "-i", notes, "-map_metadata", 1, book)
        notes.unlink()
        return book

    def test_file_names_are_safe(self):
        self.assertEqual(file_name(' a/b\\c: "d"?\n .'), "a b c d")
        self.assertEqual(file_name("../.."), "")
        self.assertLessEqual(len(file_name("é" * 300).encode()), 120)

    def test_picks_the_longest_pause_in_reach(self):
        pauses = [(1, 9), (18, 19), (20, 22), (50, float("inf"))]
        self.assertEqual(nearest_pause(pauses, 20, 5), 21)
        self.assertIsNone(nearest_pause(pauses, 35, 5))
        self.assertIsNone(nearest_pause(pauses, 50, 5))

    def test_cuts_every_type_in_pauses_without_losing_anything(self):
        for kind in ("wav", "mp3", "m4a", "opus", "ogg", "flac"):
            with self.subTest(kind):
                out = self.dir / kind
                self.run_script("split_audio.py", recording(kind), "--every", 10, "-o", out)
                parts = [probe(path) for path in sorted(out.iterdir())]
                self.assertEqual([path.name for path in sorted(out.iterdir())],
                                 [f"speech-0{number}.{kind}" for number in (1, 2, 3)])
                # The pauses at 8-10 and 18-20 are nearest to 10 and 20 seconds.
                for part, seconds in zip(parts, (9, 10, 11)):
                    self.assertAlmostEqual(part["seconds"], seconds, delta=0.15)
                self.assertIn("Someone", str(parts[0]))

    def test_leftovers(self):
        text = self.run_script("split_audio.py", recording(), "--every", 14)
        self.assertIn("speech-02.wav", text)
        self.assertNotIn("speech-03.wav", text)  # 2 seconds would be left over
        self.assertIn("nothing saved", self.run_script("split_audio.py", self.tone, "--every", 60, "-o", "x"))
        self.assertFalse((self.dir / "x").exists())

    def test_parts_without_pauses(self):
        self.assertIn("no pause near", self.run_script("split_audio.py", self.tone, "--parts", 3, "-o", "x"))
        self.assertEqual(len(self.names()), 3)

    def test_chapters(self):
        self.run_script("split_audio.py", self.book(), "--chapters")
        folder = self.dir / "book-parts"
        names = ["book-01 1 3 Start.m4b", "book-02 Middle.m4b", "book-03.m4b"]
        self.assertEqual(sorted(path.name for path in folder.iterdir()), names)
        for name, seconds, title in zip(names, (9, 11, 10), ("1/3: Start?", "Middle", "Book")):
            info = probe(folder / name)
            self.assertAlmostEqual(info["seconds"], seconds, delta=0.15)
            self.assertEqual(info["format"]["tags"]["title"], title)
            self.assertEqual(info["format"]["tags"]["track"], f"{names.index(name) + 1}/3")

    def test_never_replaces_files_of_another_run(self):
        # Such as when the web app runs it twice at once.
        taken = self.dir / "out" / "speech-02.wav"
        write_parts = split_audio.write_parts

        def slowly(*args):
            write_parts(*args)
            taken.write_text("theirs")

        args = argparse.Namespace(inputs=[recording()], output=self.dir / "out", overwrite=False, parts=2, every=None,
                                  chapters=False)
        with mock.patch.object(split_audio, "write_parts", slowly), \
                self.assertRaisesRegex(split_audio.VideoError, "in the meantime"):
            split_audio.split(recording(), args)
        self.assertEqual((self.names(), taken.read_text()), (["out/speech-02.wav"], "theirs"))

    def test_never_replaces_files_unasked(self):
        taken = self.dir / "out" / "speech-02.wav"
        self.make({"out/speech-02.wav": "mine"})
        self.assertIn("already exists", self.run_script("split_audio.py", recording(), "--parts", 2, "-o", "out",
                                                        ok=False))
        self.assertEqual((self.names(), taken.read_text()), (["out/speech-02.wav"], "mine"))
        self.run_script("split_audio.py", recording(), "--parts", 2, "-o", "out", "--overwrite")
        self.assertGreater(taken.stat().st_size, 1000)
        # A part that is an input of the same run is an original too.
        size = taken.stat().st_size
        (self.dir / "speech.wav").write_bytes(recording().read_bytes())
        self.assertIn("replace the original", self.run_script(
            "split_audio.py", "speech.wav", taken, "--parts", 2, "-o", "out", "--overwrite", ok=False))
        self.assertEqual(taken.stat().st_size, size)

    def test_two_inputs_with_the_same_name_do_not_replace_each_other(self):
        self.make({"a/speech.wav": "", "b/speech.wav": ""})
        for folder, source in (("a", recording()), ("b", self.tone)):
            (self.dir / folder / "speech.wav").write_bytes(source.read_bytes())
        (self.dir / "out").mkdir()
        text = self.run_script("split_audio.py", "a/speech.wav", "b/speech.wav", "--parts", 2, "-o", "out",
                               "--overwrite", ok=False)
        self.assertIn("just made from another input", text)
        self.assertGreater(probe(self.dir / "out" / "speech-01.wav")["seconds"], 10)

    def test_tells_the_web_app_about_every_part(self):
        with mock.patch.dict(os.environ, HELPFUL_RESULTS=str(self.dir / "list")):
            self.run_script("split_audio.py", self.tone, "--parts", 2, "-o", "out")
        told = [json.loads(line) for line in (self.dir / "list").read_text().splitlines()]
        self.assertEqual([Path(name).name for name in told], ["tone-01.wav", "tone-02.wav"])
        self.assertTrue(all(Path(name).is_file() for name in told))

    def test_unusual_names(self):
        folder = "100%d - 5%" if os.name == "nt" else "a: 100%d - 5%"
        self.run_script("split_audio.py", self.tone, "--parts", 2, "-o", folder)
        self.assertEqual(len(self.names()), 2)

    def test_reports_a_damaged_original(self):
        source = self.dir / "cut.mp3"
        source.write_bytes(recording("mp3").read_bytes()[:-150000])
        self.assertIn("may be damaged", self.run_script("split_audio.py", source, "--parts", 2, ok=False))

    def test_explains_problems(self):
        self.make({"file": "x"})
        aac = self.dir / "a.aac"
        ffmpeg("-i", self.tone, aac)
        for text, args in (("no chapters", [recording(), "--chapters"]), ("this is a video", [self.clip, "--parts", 2]),
                           ("can't split .aac", [aac, "--parts", 2]), ("shorter than a second", [self.tone, "--parts", 9]), ("at least 5", [recording(), "--every", 1]),
                           ("is a file", [recording(), "--parts", 2, "-o", "file"])):
            with self.subTest(text):
                self.assertIn(text, self.run_script("split_audio.py", *args, ok=False))
        self.assertEqual(self.names(), ["a.aac", "file"])


if __name__ == "__main__":
    unittest.main()
