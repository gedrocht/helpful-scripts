import contextlib
import io
import os
import shutil
import signal
import subprocess
import sys
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest import mock

from tests.helpers import SCRIPTS, ScriptTest, lock, needs_locks, needs_signals, needs_symlinks, signal_when, \
    start_listening

import backup_folder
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


    @unittest.skipUnless(os.name == "posix", "Windows has no such permissions")
    def test_only_the_owner_can_read_a_backup(self):
        self.make({"key": "secret"})
        old = os.umask(0)  # the most generous setting
        try:
            target = backup(self.dir, self.backups, NOW)
        finally:
            os.umask(old)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    @needs_signals
    def test_leaves_nothing_behind_when_killed(self):
        (self.dir / "big").write_bytes(os.urandom(1_000_000) * 60)

        def half_done():
            return any(path.stat().st_size > 1_000_000 for path in self.backups.glob("*.partial"))

        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            with self.subTest(number):
                process = subprocess.Popen([sys.executable, str(SCRIPTS / "files" / "backup_folder.py"), str(self.dir),
                                            str(self.backups)], stderr=subprocess.PIPE, preexec_fn=start_listening)
                code, errors = signal_when(process, half_done, number)
                self.assertEqual((code, errors), (1, "Backup stopped. Nothing was saved.\n"))
                self.assertEqual(list(self.backups.iterdir()), [])

    def test_two_backups_never_write_to_one_file(self):
        self.make({"a.txt": "hello"})
        self.backups.mkdir()
        other = self.backups / "work_2026-01-02_030405.zip.partial"
        other.write_text("being written")
        with self.assertRaises(FileExistsError):
            backup(self.dir, self.backups, NOW)
        self.assertEqual(other.read_text(), "being written")

    def backup_with_surprise(self, name, surprise):
        """Back up while something happens just before the file with this name is added. Return the notes."""
        write = zipfile.ZipFile.write

        def write_after_surprise(archive, path, *args):
            if Path(path).name == name:
                surprise()
            return write(archive, path, *args)

        with mock.patch.object(zipfile.ZipFile, "write", write_after_surprise), \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            backup(self.dir, self.backups, NOW)
        return errors.getvalue()

    def test_carries_on_if_files_are_deleted_meanwhile(self):
        self.make({"a.log": "1", "b.log": "2", "c.log": "3", "sub/d.log": "4"})

        def clean_up():
            (self.dir / "a.log").unlink()
            (self.dir / "b.log").unlink()
            shutil.rmtree(str(self.dir / "sub"))

        notes = self.backup_with_surprise(self.dir.name, clean_up)
        self.assertEqual(notes.count("removed during the backup"), 3, notes)
        with zipfile.ZipFile(self.backups / "work_2026-01-02_030405.zip") as archive:
            self.assertEqual([name for name in archive.namelist() if name.endswith(".log")], ["work/c.log"])

    def test_fails_if_the_disk_is_unmounted(self):
        # What is left then is an empty folder on another disk.
        self.make({"a.log": "1"})
        with self.assertRaisesRegex(FileNotFoundError, "unmounted during the backup"):
            self.backup_after_change("a.log", st_dev=1)
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_a_folder_whose_number_changes_is_still_the_same(self):
        # This happens on network disks such as sshfs, when the system runs low on memory.
        self.make({"a.log": "1"})
        self.backup_after_change("a.log", st_ino=1)
        self.assertEqual(len(list(self.backups.iterdir())), 1)

    def backup_after_change(self, name, **changes):
        """Back up while the numbers that the system gives for the folder change by this much."""
        stat, changed = Path.stat, []

        def changed_stat(path, **options):
            info = stat(path, **options)
            if not changed or path != self.dir:
                return info
            fields = {field: getattr(info, field) + changes.get(field, 0) for field in ("st_mode", "st_dev", "st_ino")}
            return mock.Mock(**fields)

        with mock.patch.object(Path, "stat", changed_stat):
            self.backup_with_surprise(name, lambda: changed.append(True))

    def test_fails_if_the_whole_folder_disappears(self):
        self.make({"a.log": "1"})
        with self.assertRaisesRegex(FileNotFoundError, "removed or unmounted during the backup"):
            self.backup_with_surprise("a.log", lambda: shutil.rmtree(str(self.dir)))
        self.assertEqual(list(self.backups.iterdir()), [])

    @unittest.skipUnless(sys.platform == "linux", "only Linux allows such names")
    def test_stores_names_that_are_not_unicode(self):
        self.make({"caf%E9.txt": "other"})
        folder = os.fsencode(self.dir) + b"/d\xe9p\xf4t"
        os.mkdir(folder)
        for path, text in ((os.fsencode(self.dir) + b"/caf\xe9.txt", "1"), (folder + b"/\xff.txt", "2")):
            with open(path, "w") as file:
                file.write(text)
        text = self.run_script("backup_folder.py", self.dir, self.backups)
        self.assertIn("stored as caf%E9.txt_", text)
        [target] = self.backups.iterdir()
        with zipfile.ZipFile(target) as archive:
            for name, expected in (("caf%E9.txt", b"other"), ("caf%E9.txt_", b"1"), ("d%E9p%F4t/%FF.txt", b"2")):
                self.assertEqual(archive.read(f"work/{name}"), expected)

    def test_refuses_an_empty_name(self):
        for args in (("", self.backups), (self.dir, "")):
            self.assertIn("name is empty", self.run_script("backup_folder.py", *args, ok=False))
        self.assertEqual(self.names(), [])

    def test_only_says_that_nothing_was_saved_if_that_is_so(self):
        self.make({"a": "1"})
        for name, message in (("backup", "Backup stopped. Nothing was saved."), ("say", "Stopped.")):
            with self.subTest(name), mock.patch.object(backup_folder, name, side_effect=KeyboardInterrupt), \
                    mock.patch("sys.argv", ["backup_folder.py", str(self.dir), str(self.backups)]), \
                    mock.patch("files_common.signal.signal"), \
                    contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), self.assertRaises(SystemExit) as caught:
                backup_folder.main()
            self.assertEqual(caught.exception.code, message)


if __name__ == "__main__":
    unittest.main()
