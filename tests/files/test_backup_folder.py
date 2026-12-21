import contextlib
import io
import os
import unittest
import zipfile
from datetime import datetime
from unittest import mock

from tests.helpers import ScriptTest, lock, needs_locks, needs_symlinks

from backup_folder import backup

NOW = datetime(2026, 1, 2, 3, 4, 5)


class BackupFolderTest(ScriptTest):
    category = "files"

    def setUp(self):
        super().setUp()
        self.backups = self.dir.parent / "backups"

    def test_round_trip(self):
        self.make({"a.txt": "hello", "sub/b.txt": "there"})
        (self.dir / "empty").mkdir()
        target = backup(self.dir, self.backups, NOW)
        self.assertEqual(target.name, "work_2026-01-02_030405.zip")
        with zipfile.ZipFile(target) as archive:
            self.assertEqual(archive.read("work/a.txt"), b"hello")
            self.assertEqual(archive.read("work/sub/b.txt"), b"there")
            self.assertIn("work/empty/", archive.namelist())

    def test_command_reports_the_zip(self):
        self.make({"a.txt": "hello"})
        text = self.run_script("backup_folder.py", self.dir, self.backups)
        [target] = self.backups.iterdir()
        self.assertIn(f"Saved {target}", text)

    def test_unusual_names_do_not_crash_output(self):
        folder = self.dir / "\u65e5"
        folder.mkdir()
        self.run_script("backup_folder.py", folder, self.backups, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(len(list(self.backups.iterdir())), 1)

    def test_refuses_to_write_inside_source(self):
        for destination in (self.dir, self.dir / "backups"):
            with self.subTest(destination), self.assertRaises(ValueError):
                backup(self.dir, destination)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_never_replaces_an_older_backup(self):
        self.make({"a.txt": "old"})
        target = backup(self.dir, self.backups, NOW)
        before = target.read_bytes()
        self.make({"a.txt": "new"})
        with self.assertRaisesRegex(ValueError, "already exists"):
            backup(self.dir, self.backups, NOW)
        self.assertEqual(target.read_bytes(), before)

    def test_a_backup_that_fails_its_check_is_not_kept(self):
        self.make({"a.txt": "hello"})
        with mock.patch.object(zipfile.ZipFile, "testzip", return_value="work/a.txt"):
            with self.assertRaisesRegex(OSError, "check failed on work/a.txt"):
                backup(self.dir, self.backups, NOW)
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_accepts_dates_that_zip_cannot_store(self):
        self.make({"old.txt": "hello"})
        os.utime(self.dir / "old.txt", (0, 0))  # 1970, but zip files start at 1980
        with zipfile.ZipFile(backup(self.dir, self.backups, NOW)) as archive:
            self.assertEqual(archive.read("work/old.txt"), b"hello")

    def test_source_must_be_a_folder(self):
        self.assertIn("not a folder", self.run_script("backup_folder.py", "missing", self.backups, ok=False))
        self.assertFalse(self.backups.exists())

    @needs_symlinks
    def test_reports_links_it_leaves_out(self):
        (self.dir / "linked").symlink_to(self.dir.parent, target_is_directory=True)
        (self.dir / "broken").symlink_to("missing")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            backup(self.dir, self.backups, NOW)
        self.assertEqual(errors.getvalue().count("not backed up"), 2)

    @needs_locks
    def test_an_unreadable_file_or_folder_stops_it(self):
        self.make({"file.txt": "1", "folder/inside.txt": "2"})
        for name in ("file.txt", "folder"):
            with self.subTest(name):
                unlock = lock(self.dir / name)
                try:
                    text = self.run_script("backup_folder.py", self.dir, self.backups, ok=False)
                finally:
                    unlock()
                self.assertIn("Backup failed", text)
                self.assertEqual(list(self.backups.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
