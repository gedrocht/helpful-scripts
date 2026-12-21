import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from backup_folder import backup
from bulk_rename import plan_renames
from find_duplicates import find_duplicates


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


if __name__ == "__main__":
    unittest.main()
