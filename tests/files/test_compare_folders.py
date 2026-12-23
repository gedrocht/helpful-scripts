import os
import unittest

from tests.helpers import ScriptTest, lock, needs_locks, needs_symlinks


class CompareFoldersTest(ScriptTest):
    category = "files"

    def compare(self, *args, ok=True):
        return self.run_script("compare_folders.py", "one", "two", *args, ok=ok).replace("\\", "/")

    def test_same(self):
        self.make({"one/a": "1", "two/a": "1", "one/s/b": "", "two/s/b": "", "one/.h": "x", "two/.h": "x"})
        self.assertEqual(self.compare(), "3 the same, 0 different, 0 only in one, 0 only in two.\n")

    def test_every_kind_of_difference(self):
        self.make({"one/a": "1", "two/a": "2", "one/b": "1", "two/b": "12", "one/new/x": "", "one/new/y": "",
                   "two/s/only": "", "one/s/same": "", "two/s/same": "", "one/kind": "", "two/kind/z": ""})
        self.assertEqual(self.compare(ok=False), """\
different           a  (same size, different contents)
different           b  (1 and 2 bytes)
different           kind  (file in the first folder, folder in the second)
only in the first   new/
only in the second  s/only
1 the same, 3 different, 1 only in one, 1 only in two.
""")

    def test_big_files_are_read_to_the_end(self):
        start = "x" * (1 << 20)  # as much as it reads at a time
        self.make({"one/a": start + "1", "two/a": start + "2", "one/b": start + "1", "two/b": start + "1"})
        self.assertIn("different           a  (same size, different contents)\n1 the same, 1 different", self.compare(ok=False))

    def test_quick_trusts_size_and_date(self):
        self.make({"one/a": "1", "two/a": "2", "one/b": "1", "two/b": "2", "one/c": "3", "two/c": "3"})
        for name, when in (("one/a", 1000), ("two/a", 1001), ("one/b", 1000), ("two/b", 2000), ("one/c", 1), ("two/c", 9)):
            os.utime(self.dir / name, (when, when))
        self.assertIn("2 the same, 1 different", self.compare("--quick", ok=False))
        self.assertIn("1 the same, 2 different", self.compare(ok=False))

    @needs_symlinks
    def test_links_are_compared_but_not_followed(self):
        self.make({"one/a": "1", "two/a": "1"})
        (self.dir / "one/loop").symlink_to(".")
        (self.dir / "two/loop").symlink_to(".")
        self.assertIn("2 the same", self.compare())
        (self.dir / "one/x").symlink_to("a")
        (self.dir / "two/x").symlink_to("b")
        self.assertIn("the links lead to different places", self.compare(ok=False))

    @needs_locks
    def test_what_cant_be_read_isnt_the_same(self):
        self.make({"one/a": "1", "two/a": "1", "one/s/b": "1", "two/s/b": "1"})
        for name in ("one/a", "two/s"):
            self.addCleanup(lock(self.dir / name))
        text = self.compare(ok=False)
        self.assertIn("could not compare a:", text)
        self.assertIn("could not compare s:", text)
        self.assertIn("0 the same", text)

    def test_mistakes_are_explained(self):
        self.make({"one/a": ""})
        self.assertIn("not a folder: two", self.compare(ok=False))
        self.assertIn("same folder", self.run_script("compare_folders.py", "one", "./one", ok=False))
        self.assertIn("empty", self.run_script("compare_folders.py", "one", "", ok=False))


if __name__ == "__main__":
    unittest.main()
