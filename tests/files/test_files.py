import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "files"
sys.path.insert(0, str(SCRIPTS))

from backup_folder import backup
from bulk_rename import plan_renames
from find_duplicates import find_duplicates
from tidy_folder import plan_moves

needs_links = unittest.skipIf(os.name == "nt", "making links needs extra rights on Windows")
needs_permissions = unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "needs a non-admin Unix user")


def run(script, *args):
    return subprocess.run([sys.executable, SCRIPTS / script, *map(str, args)],
                          capture_output=True, text=True)


class ScriptTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name, "work")
        self.dir.mkdir()

    def make(self, **files):
        for name, text in files.items():
            (self.dir / name.replace("__", ".")).write_text(text)

    def names(self):
        return sorted(p.relative_to(self.dir).as_posix() for p in self.dir.rglob("*") if p.is_file())

    def test_all_scripts_have_help(self):
        for script in SCRIPTS.glob("*.py"):
            with self.subTest(script.name):
                self.assertEqual(run(script.name, "--help").returncode, 0)

    def test_duplicates_match_contents_not_just_size(self):
        self.make(a="same", b="same", c="diff", d="")
        self.assertEqual(find_duplicates(self.dir), [[self.dir / "a", self.dir / "b"]])

    def test_rename_previews_then_applies(self):
        self.make(IMG_1__jpg="1", other__txt="2")
        self.assertIn("Preview only: 1", run("bulk_rename.py", self.dir, "IMG_", "trip-").stdout)
        self.assertEqual(self.names(), ["IMG_1.jpg", "other.txt"])
        run("bulk_rename.py", self.dir, "IMG_", "trip-", "--apply")
        self.assertEqual(self.names(), ["other.txt", "trip-1.jpg"])

    def test_rename_plain_text_is_literal(self):
        self.make(a__txt="1")
        plan = plan_renames(self.dir, ".", "-")
        self.assertEqual([new.name for _, new in plan], ["a-txt"])

    def test_rename_refuses_collisions(self):
        self.make(a1="1", a2="2", b="3")
        result = run("bulk_rename.py", self.dir, r"\d", "", "--regex", "--apply")
        self.assertNotEqual(result.returncode, 0)
        with self.assertRaises(ValueError):
            plan_renames(self.dir, "a1", "b")
        self.assertEqual(self.names(), ["a1", "a2", "b"])

    def test_tidy_previews_then_moves_without_overwriting(self):
        self.make(photo__JPG="new", mystery="x")
        (self.dir / "Images").mkdir()
        (self.dir / "Images" / "photo.JPG").write_text("old")
        before = self.names()
        run("tidy_folder.py", self.dir)
        self.assertEqual(self.names(), before)
        run("tidy_folder.py", self.dir, "--apply")
        self.assertEqual(self.names(), ["Images/photo (1).JPG", "Images/photo.JPG", "Other/mystery"])
        self.assertEqual((self.dir / "Images" / "photo.JPG").read_text(), "old")

    def test_backup_round_trip(self):
        self.make(a__txt="hello")
        target = backup(self.dir, self.dir.parent / "backups", datetime(2026, 1, 2, 3, 4, 5))
        self.assertEqual(target.name, "work_2026-01-02_030405.zip")
        with zipfile.ZipFile(target) as archive:
            self.assertEqual(archive.read("work/a.txt"), b"hello")

    def test_backup_refuses_to_write_inside_source(self):
        with self.assertRaises(ValueError):
            backup(self.dir, self.dir / "backups")

    @needs_links
    def test_rename_never_replaces_a_linked_file(self):
        self.make(real="precious")
        (self.dir / "link_real").symlink_to("real")
        os.link(self.dir / "real", self.dir / "hard_real")
        (self.dir / "x_broken").symlink_to("missing")
        (self.dir / "broken").symlink_to("missing")
        for prefix in ("link_", "hard_"):
            with self.subTest(prefix), self.assertRaises(ValueError):
                plan_renames(self.dir, prefix, "")
        with self.assertRaises(ValueError):
            plan_renames(self.dir, "real", "broken")
        self.assertEqual((self.dir / "real").read_text(), "precious")

    def test_rename_can_change_only_case(self):
        self.make(photo__JPG="1")
        run("bulk_rename.py", self.dir, "JPG", "jpg", "--apply")
        self.assertEqual([p.name for p in self.dir.iterdir()], ["photo.jpg"])

    def test_rename_accepts_text_starting_with_dash(self):
        (self.dir / "a-copy.txt").write_text("1")
        run("bulk_rename.py", "--apply", "--", self.dir, "-copy", "")
        self.assertEqual(self.names(), ["a.txt"])

    def test_tidy_moves_nothing_if_a_file_blocks_a_folder(self):
        self.make(a__pdf="1", Other="2")
        result = run("tidy_folder.py", self.dir, "--apply")
        self.assertIn("Nothing moved", result.stderr)
        self.assertEqual(self.names(), ["Other", "a.pdf"])

    def test_tidy_leaves_unfinished_downloads(self):
        self.make(film__crdownload="1", film__part="2")
        self.assertEqual(plan_moves(self.dir), [])

    @needs_links
    def test_duplicates_ignore_hard_links(self):
        self.make(a="same")
        os.link(self.dir / "a", self.dir / "b")
        self.assertEqual(find_duplicates(self.dir), [])

    def test_unusual_names_do_not_crash_output(self):
        for name in ("\u65e5", "\u672c"):
            (self.dir / name).write_text("same")
        result = subprocess.run([sys.executable, SCRIPTS / "find_duplicates.py", self.dir],
                                capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(result.returncode, 0, result.stderr)

    @needs_links
    def test_backup_reports_links_it_leaves_out(self):
        (self.dir / "linked").symlink_to(self.dir.parent)
        (self.dir / "broken").symlink_to("missing")
        result = run("backup_folder.py", self.dir, self.dir.parent / "backups")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr.count("not backed up"), 2)

    @needs_permissions
    def test_unreadable_folder_is_never_silent(self):
        locked = self.dir / "locked"
        locked.mkdir()
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)
        result = run("backup_folder.py", self.dir, self.dir.parent / "backups")
        self.assertIn("Backup failed", result.stderr)
        self.assertEqual(list((self.dir.parent / "backups").iterdir()), [])
        self.assertIn("skipped", run("find_duplicates.py", self.dir).stderr)


if __name__ == "__main__":
    unittest.main()
