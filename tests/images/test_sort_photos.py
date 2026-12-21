import contextlib
import errno
import io
import os
import random
import signal
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from datetime import date
from pathlib import Path
from unittest import mock

from tests.helpers import (SCRIPTS, ScriptTest, lock, needs_locks, needs_signals, needs_symlinks, signal_when,
                           start_listening)
from tests.images.pictures import exif, jpeg, part

import sort_photos
from sort_photos import date_in_name, date_inside


def photo(taken="2021:03:04 12:00:00", extra=b""):
    """Build a photo that differs by its date and the extra bytes after it."""
    return jpeg(part(0xE1, b"Exif\0\0" + exif(taken=taken)), after=extra)


class SortPhotosTest(ScriptTest):
    category = "images"

    def add(self, name, data=None):
        path = self.dir / "in" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(photo() if data is None else data)
        return path

    def sort(self, *args, **options):
        return self.run_script("sort_photos.py", "in", "out", *args, **options)

    def test_dates_in_names(self):
        for name, expected in {"IMG_20210304_120000.jpg": date(2021, 3, 4), "2021-03-04 12.00.00.jpg": date(2021, 3, 4),
                               "20210304120000.jpg": date(2021, 3, 4), "IMG-20210304-WA0001.jpg": date(2021, 3, 4),
                               "IMG_1234.jpg": None, "20211304.jpg": None, "120210304.jpg": None, "2021-0304.jpg": None,
                               "2021030412.jpg": None, "scan 20219999 1999.12.31.jpg": date(1999, 12, 31)}.items():
            with self.subTest(name):
                self.assertEqual(date_in_name(Path(name)), expected)

    def test_dates_inside(self):
        for taken, expected in (("2021:03:04 12:00:00", date(2021, 3, 4)), ("0000:00:00 00:00:00", None), ("2999:01:01 00:00:00", None),
                               
                                ("1980:01:01 00:00:00", None), ("1985:07:01 00:00:00", date(1985, 7, 1)), (None, None)):
            self.assertEqual(date_inside(self.add("a.jpg", photo(taken))), expected)
        for data in (b"", b"\xff\xd8\xffnonsense", b"text"):
            self.assertIsNone(date_inside(self.add("a.jpg", data)))

    def test_previews_then_moves(self):
        self.add("a.jpg")
        self.add("deep/er/b.HEIC", b"....ftypheic..Exif\0\0" + exif(taken="2020:12:31 23:59:00"))
        self.add("IMG_20190501_1.png", b"x")
        self.add("unknown.jpg", b"x")
        self.add("notes_20190501.txt", b"x")
        before = self.names()
        self.assertIn("Preview only: 3", self.sort())
        self.assertEqual(self.names(), before)
        self.assertIn("no date found: unknown.jpg", self.sort("--apply"))
        self.assertEqual(self.names(), ["in/notes_20190501.txt", "in/unknown.jpg", "out/2019/2019-05/IMG_20190501_1.png",
                                        "out/2020/2020-12/b.HEIC", "out/2021/2021-03/a.jpg"])

    def test_layouts_and_copy(self):
        self.add("a.jpg")
        self.sort("--by", "day", "--copy", "--apply")
        self.sort("--by", "year", "--apply")
        self.assertEqual(self.names(), ["out/2021/2021-03-04/a.jpg", "out/2021/a.jpg"])

    def test_files_that_belong_together_stay_together(self):
        for name in ("IMG_1.JPG", "IMG_1.MOV", "IMG_1.JPG.xmp", "img_1.aae"):
            self.add(name, None if name.endswith("JPG") else name.encode())
        self.make({"out/2021/2021-03/IMG_1.MOV": "another"})
        self.sort("--apply")
        self.assertEqual(self.names(), [f"out/2021/2021-03/{name}" for name in (
            "IMG_1 (1).JPG", "IMG_1 (1).JPG.xmp", "IMG_1 (1).MOV", "IMG_1.MOV", "img_1 (1).aae")])

    def test_same_names_and_duplicates(self):
        self.add("1/a.jpg", photo(extra=b"first"))
        self.add("2/a.jpg", photo(extra=b"second"))
        self.add("3/a.jpg", photo(extra=b"first"))
        text = self.sort("--copy", "--apply")
        self.assertIn("is the same: 3", text)
        names = self.names()
        self.assertEqual(names[3:], ["out/2021/2021-03/a (1).jpg", "out/2021/2021-03/a.jpg"])
        self.assertIn("0 file(s) copied", self.sort("--copy", "--apply"))
        self.assertEqual(self.names(), names)

    def test_sorting_in_place_twice(self):
        self.add("a.jpg")
        self.add("sub/a.jpg", photo(extra=b"x"))
        for count in (2, 0):
            self.assertIn(f"{count} file(s) moved", self.run_script("sort_photos.py", "in", "in", "--apply"))
            self.assertEqual(self.names(), ["in/2021/2021-03/a (1).jpg", "in/2021/2021-03/a.jpg"])

    def test_leaves_a_destination_inside_the_source_alone(self):
        self.add("sorted/old.jpg")
        self.add("new.jpg")
        self.run_script("sort_photos.py", "in", "in/sorted", "--apply")
        self.assertEqual(self.names(), ["in/sorted/2021/2021-03/new.jpg", "in/sorted/old.jpg"])

    @needs_symlinks
    def test_leaves_links_and_hidden_files(self):
        self.add(".trash/a.jpg")
        self.add("._a.jpg")
        (self.dir / "in" / "link.jpg").symlink_to(self.dir / "in" / "._a.jpg")
        self.assertIn("0 file(s) moved", self.sort("--apply"))

    @needs_locks
    def test_moves_nothing_if_a_folder_cannot_be_read(self):
        self.add("a.jpg")
        self.add("locked/b.jpg")
        unlock = lock(self.dir / "in" / "locked")
        try:
            self.assertIn("Nothing sorted", self.sort("--apply", ok=False))
        finally:
            unlock()
        self.assertEqual(self.names(), ["in/a.jpg", "in/locked/b.jpg"])

    def test_moves_between_disks(self):
        source, place = self.add("a.jpg"), self.dir / "out" / "a.jpg"
        data, real = source.read_bytes(), os.rename

        def across(old, new):
            if Path(old) == source:
                raise OSError(errno.EXDEV, "another disk")
            real(old, new)

        # The disk numbers of the source and of the destination, which decide whether a copy is tried
        with mock.patch.object(sort_photos.os, "rename", across), \
                mock.patch.object(sort_photos, "disk", side_effect=[1, 2]):
            sort_photos.put(source, place, copy=False)
        self.assertEqual((self.names(), place.read_bytes()), (["out/a.jpg"], data))

    def test_a_bad_copy_never_costs_the_original(self):
        source, place = self.add("a.jpg"), self.dir / "out" / "a.jpg"
        with mock.patch.object(sort_photos, "same_contents", return_value=False), self.assertRaises(OSError):
            sort_photos.put(source, place, copy=True)
        self.assertEqual(self.names(), ["in/a.jpg"])
        self.make({"out/a.jpg": "new"})
        with self.assertRaises(FileExistsError):
            sort_photos.put(source, place, copy=False)

    def test_says_how_far_it_got(self):
        self.add("a.jpg")
        self.add("b.jpg", photo(extra=b"x"))
        for problem in (OSError("disk trouble"), KeyboardInterrupt()):
            output = io.TextIOWrapper(io.BytesIO())
            with mock.patch.object(sort_photos, "put", side_effect=[None, problem]), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output), \
                    mock.patch("sys.argv", ["x", str(self.dir / "in"), str(self.dir / "out"), "--apply"]), \
                    self.assertRaisesRegex(SystemExit, "after 1 of 2"):
                sort_photos.main()

    def many(self):
        """Make 1500 photos, and return a command that sorts them."""
        for number in range(1500):
            self.add(f"{number:04}.jpg", photo(extra=str(number).encode()))
        return [sys.executable, str(SCRIPTS / "images" / "sort_photos.py"), "in", "out", "--apply"]

    @needs_signals
    def test_finishes_when_nobody_reads_the_output(self):
        with subprocess.Popen(self.many(), cwd=str(self.dir), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as process:
            process.stdout.readline()
            process.stdout.close()
            self.assertEqual(process.stderr.read(), b"")
        self.assertEqual((process.returncode, len(list(self.dir.glob("out/*/*/*")))), (0, 1500))

    @needs_signals
    def test_says_how_far_it_got_when_the_connection_drops(self):
        with open(os.devnull, "w") as nowhere, subprocess.Popen(
                self.many(), cwd=str(self.dir), stdout=nowhere, stderr=subprocess.PIPE,
                preexec_fn=start_listening) as process:
            code, text = signal_when(process, (self.dir / "out").exists, signal.SIGHUP)
        moved = len(list(self.dir.glob("out/*/*/*")))
        self.assertEqual((code, text.strip()), (1, f"Stopped after {moved} of 1500 file(s) were moved."))
        self.assertEqual(len(self.names()), 1500)

    def test_refuses_empty_names(self):
        self.add("a.jpg")
        for names in (("", "out"), ("in", "")):
            self.assertIn("empty", self.run_script("sort_photos.py", *names, "--apply", ok=False))
        self.assertEqual(self.names(), ["in/a.jpg"])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_leaves_what_is_not_a_file(self):
        (self.dir / "in").mkdir()
        os.mkfifo(str(self.dir / "in" / "IMG_20210304.jpg"))  # reading one would wait forever
        self.assertIn("0 file(s) moved", self.sort("--apply", timeout=30))

    def test_needs_folders(self):
        self.assertIn("not a folder", self.sort(ok=False))
        self.add("a.jpg")
        self.make({"out": "a file"})
        self.assertIn("not a folder", self.sort(ok=False))

    def test_random_folders_lose_nothing(self):
        """Sort random trees full of name clashes, and check that every file's contents are still there."""
        rounds = int(os.environ.get("RANDOM_ROUNDS", 300)) // 10
        for seed in range(rounds):
            chance = random.Random(seed)
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as folder:
                source = Path(folder).resolve() / "in"
                for _ in range(chance.randint(1, 12)):
                    name = chance.choice(["a", "A", "a (1)", "IMG_20210304"]) + chance.choice([".jpg", ".JPG", ".mov"])
                    path = source / chance.choice(["", "x", "2021/2021-03"]) / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(photo(extra=bytes([chance.randint(0, 3)])))
                files = [path.read_bytes() for path in source.rglob("*") if path.is_file()]
                target = chance.choice([source, source.parent / "out", source / "x"])
                moves, duplicates, _ = sort_photos.plan_sort(source, target)
                for path, place in moves:
                    sort_photos.put(path, place, copy=False)
                left = [path.read_bytes() for path in source.parent.rglob("*") if path.is_file()]
                self.assertEqual(Counter(left), Counter(files))

    def test_only_says_that_nothing_was_sorted_if_that_is_so(self):
        self.make({"IMG_20210304_120000.jpg": "1", "unknown.jpg": "2"})

        def interrupted(text):
            if text.startswith("left alone"):
                raise KeyboardInterrupt

        for patch, message in ((mock.patch.object(sort_photos, "plan_sort", side_effect=KeyboardInterrupt),
                                "Stopped. Nothing sorted."),
                               (mock.patch.object(sort_photos, "say", interrupted), "Stopped.")):
            with self.subTest(message), patch, \
                    mock.patch("sys.argv", ["sort_photos.py", str(self.dir), str(self.dir / "sorted"), "--apply"]), \
                    mock.patch("files_common.signal.signal"), \
                    contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), self.assertRaises(SystemExit) as caught:
                sort_photos.main()
            self.assertEqual(caught.exception.code, message)
        self.assertFalse((self.dir / "IMG_20210304_120000.jpg").exists())


if __name__ == "__main__":
    unittest.main()
