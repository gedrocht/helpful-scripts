import contextlib
import io
import json
import os
import unittest
from unittest import mock

from tests.helpers import ScriptTest, lock, needs_locks, needs_symlinks

import verify_files


class VerifyFilesTest(ScriptTest):
    category = "files"

    def verify(self, *args, ok=True):
        return self.run_script("verify_files.py", "f", *args, ok=ok)

    def damage(self, name, text):
        """Change a file without changing its date, as a failing disk does."""
        path = self.dir / name
        info = path.stat()
        path.write_text(text)
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))

    def save(self, name, text):
        path = self.dir / name
        info = path.stat()
        path.write_text(text)
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 10 ** 10))

    def test_first_time_and_nothing_wrong(self):
        self.make({"f/a": "1", "f/s/b": "2"})
        self.assertIn("2 file(s) noted", self.verify())
        self.assertEqual(self.verify(), "2 good, 0 new, 0 changed, 0 damaged, 0 missing.\n")
        self.assertEqual(self.names(), ["f/.file-checks.json", "f/a", "f/s/b"])

    def test_tells_damage_from_changes(self):
        self.make({"f/a": "1", "f/b": "2", "f/c": "3", "f/d": "4", "f/e": "5"})
        self.verify()
        self.damage("f/a", "x")
        self.damage("f/b", "")
        self.save("f/c", "new")
        (self.dir / "f/d").unlink()
        self.make({"f/n": "n"})
        text = self.verify(ok=False)
        self.assertTrue(text.startswith("changed  c\nDAMAGED  a\nDAMAGED  b\nMISSING  d\n"
                                        "1 good, 1 new, 1 changed, 2 damaged, 1 missing.\n"), text)
        # Reported until somebody has looked.
        self.assertIn("3 good, 0 new, 0 changed, 2 damaged, 1 missing.", self.verify(ok=False))
        self.assertIn("now matches", self.verify("--accept"))
        self.assertIn("5 good, 0 new, 0 changed, 0 damaged, 0 missing.", self.verify())

    def test_a_restored_file_is_good_again(self):
        self.make({"f/a": "1", "f/b": "2"})
        self.verify()
        self.damage("f/a", "x")
        self.verify(ok=False)
        self.make({"f/a": "1"})  # with a new date
        self.assertIn("2 good", self.verify())

    def test_an_unmounted_disk_isnt_a_success(self):
        (self.dir / "f").mkdir()
        self.assertIn("Is the disk mounted?", self.verify(ok=False))
        self.assertEqual(self.names(), [])

    def test_a_damaged_list_is_never_replaced(self):
        self.make({"f/a": "1"})
        for text in ("", "[]", "{", '{"files": 3}', '{"files": {"a": 1}}', '{"files": {"a": [1]}}', "[" * 100_000):
            with self.subTest(text[:20]):
                self.make({"f/.file-checks.json": text})
                self.assertIn("is damaged. Delete it", self.verify(ok=False))
                self.assertEqual((self.dir / "f/.file-checks.json").read_text(), text)

    @needs_symlinks
    def test_links_are_left_out(self):
        self.make({"f/a": "1", "f/b": "1", "other/x": "1"})
        (self.dir / "f/link").symlink_to("../other")
        (self.dir / "f/file").symlink_to("a")
        self.assertIn("2 file(s) noted", self.verify())
        (self.dir / "f/b").unlink()
        (self.dir / "f/b").symlink_to("a")
        self.assertIn("1 good, 0 new, 0 changed, 0 damaged, 0 missing", self.verify())

    @needs_locks
    @unittest.skipUnless(os.name == "posix", "needs Unix permissions")
    def test_a_folder_that_can_only_be_listed(self):
        self.make({"f/a": "1", "f/s/b": "2"})
        self.verify()
        (self.dir / "f/s").chmod(0o444)
        self.addCleanup((self.dir / "f/s").chmod, 0o755)
        text = self.verify(ok=False)
        self.assertIn("can't read s/b", text)
        self.assertIn(" 0 missing.", text)

    @needs_locks
    def test_locked_isnt_missing(self):
        self.make({"f/a": "1", "f/s/b": "2", "f/c": "3"})
        self.verify()
        unlocks = [lock(self.dir / name) for name in ("f/a", "f/s")]
        text = self.verify("--accept", ok=False)
        self.assertIn("1 good, 0 new, 0 changed, 0 damaged, 0 missing", text)
        self.assertIn("can't read a:", text)
        for unlock in unlocks:
            unlock()
        self.assertIn("3 good", self.verify())

    def test_a_list_that_cant_be_saved_stops_it_before_the_work(self):
        self.make({"f/a": "1"})
        args = mock.Mock(folder=self.dir / "f", accept=False)
        with mock.patch.object(verify_files, "write_list", side_effect=PermissionError), \
                mock.patch.object(verify_files, "compare") as compare, self.assertRaises(PermissionError):
            verify_files.verify(args)
        compare.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "needs Unix permissions")
    def test_only_the_owner_can_read_the_list(self):
        self.make({"f/a": "1"})
        self.verify()
        self.assertEqual((self.dir / "f/.file-checks.json").stat().st_mode & 0o777, 0o600)

    def test_a_file_that_is_being_written_is_skipped(self):
        self.make({"f/a": "1", "f/b": "2"})
        self.verify()
        before = json.loads((self.dir / "f/.file-checks.json").read_text())["files"]
        states = iter([[1, 1], [2, 2], [3, 3], [3, 3]])
        with mock.patch.object(verify_files, "state", lambda path: next(states)), \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            files, groups = verify_files.compare(self.dir / "f", before, None)
        self.assertIn("being changed right now: a", errors.getvalue())
        self.assertEqual((files["a"], groups["good"]), (before["a"], ["b"]))

    def test_a_failed_save_keeps_the_old_list(self):
        self.make({"f/a": "1"})
        self.verify()
        path = self.dir / "f/.file-checks.json"
        old = path.read_bytes()
        with mock.patch.object(verify_files.json, "dump", side_effect=OSError("disk full")), self.assertRaises(OSError):
            verify_files.write_list(path, {})
        self.assertEqual((path.read_bytes(), self.names()), (old, ["f/.file-checks.json", "f/a"]))


if __name__ == "__main__":
    unittest.main()
