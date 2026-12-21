import contextlib
import io
import os
import unittest
from unittest import mock

from tests.helpers import ScriptTest, lock, needs_locks, needs_symlinks

import find_duplicates as script
from find_duplicates import find_duplicates


class FindDuplicatesTest(ScriptTest):
    category = "files"

    def test_matches_contents_not_just_size(self):
        self.make({"a": "same", "sub/b": "same", "c": "diff", "empty1": "", "empty2": ""})
        self.assertEqual(find_duplicates(self.dir), [[self.dir / "a", self.dir / "sub" / "b"]])

    def test_reads_large_files_to_the_end(self):
        start = "x" * (1024 * 1024)  # files are read in pieces of this size
        self.make({"a": start + "1", "b": start + "2", "c": start + "2"})
        self.assertEqual(find_duplicates(self.dir), [[self.dir / "b", self.dir / "c"]])

    def test_most_wasted_space_comes_first(self):
        self.make({"a1": "x", "a2": "x", "b1": "long text", "b2": "long text"})
        self.assertEqual([group[0].name for group in find_duplicates(self.dir)], ["b1", "a1"])

    def test_command_lists_copies_and_changes_nothing(self):
        self.make({"a": "same", "b": "same", "c": "x", "d": "x"})
        text = self.run_script("find_duplicates.py", self.dir, "--min-size", 2)
        self.assertIn("2 copies, 4 bytes each", text)
        self.assertIn("1 set(s) of duplicates found", text)
        self.assertEqual(self.names(), ["a", "b", "c", "d"])

    def test_source_must_be_a_folder(self):
        self.assertIn("not a folder", self.run_script("find_duplicates.py", "missing", ok=False))

    def test_ignores_hard_links(self):
        self.make({"a": "same"})
        os.link(self.dir / "a", self.dir / "b")
        self.assertEqual(find_duplicates(self.dir), [])

    @needs_symlinks
    def test_ignores_symbolic_links(self):
        self.make({"a": "same"})
        (self.dir / "b").symlink_to("a")
        outside = self.dir.parent / "outside"
        outside.write_text("same")
        (self.dir / "c").symlink_to(outside)
        (self.dir / "loop").symlink_to(self.dir, target_is_directory=True)
        self.assertEqual(find_duplicates(self.dir), [])

    def test_a_file_that_disappears_is_reported_and_skipped(self):
        self.make({"a": "same", "b": "same", "c": "same"})
        file_hash = script.file_hash

        def vanish(path):
            if path.name == "b":
                raise FileNotFoundError("gone")
            return file_hash(path)

        errors = io.StringIO()
        with mock.patch.object(script, "file_hash", vanish), contextlib.redirect_stderr(errors):
            self.assertEqual(find_duplicates(self.dir), [[self.dir / "a", self.dir / "c"]])
        self.assertIn("skipped", errors.getvalue())

    @needs_locks
    def test_an_unreadable_folder_is_reported(self):
        self.make({"locked/a": "same"})
        self.addCleanup(lock(self.dir / "locked"))
        self.assertIn("skipped", self.run_script("find_duplicates.py", self.dir))

    def test_unusual_names_do_not_crash_output(self):
        self.make({"\u65e5": "same", "\u672c": "same"})
        self.run_script("find_duplicates.py", self.dir, env={**os.environ, "PYTHONIOENCODING": "cp1252"})


    def test_refuses_wrong_input(self):
        for args, message in ((("",), "name is empty"), ((self.dir, "--min-size", -1), "not a whole number"),
                              ((self.dir, "--min-size", "1KB"), "not a whole number")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("find_duplicates.py", *args, ok=False))


if __name__ == "__main__":
    unittest.main()
