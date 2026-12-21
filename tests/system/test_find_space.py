import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ScriptTest, lock, needs_locks, needs_symlinks

import find_space
from find_space import biggest_folders, deleted_but_open, human, scan


class FindSpaceTest(ScriptTest):
    category = "system"

    def big(self, name, kilobytes):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(os.urandom(kilobytes * 1024))
        return path

    def test_sizes_in_words(self):
        for size, text in {0: "0 bytes", 999: "999 bytes", 1500: "1.5 KB", 2.5e9: "2.5 GB", 3e15: "3000.0 TB"}.items():
            self.assertEqual(human(size), text)

    def test_finds_the_biggest(self):
        self.big("a/deep/er/large", 800)
        self.big("b/small", 100)
        sizes, files, unreadable = scan(self.dir, 1)
        self.assertEqual([path for _, path in files], [str(self.dir / "a" / "deep" / "er" / "large")])
        self.assertEqual(unreadable, [])
        self.assertAlmostEqual(sizes[str(self.dir)], 900 * 1024, delta=50 * 1024)
        # "a" and "a/deep" are only big because of "er".
        names = [Path(folder).name for _, folder in biggest_folders(sizes, 10)]
        self.assertEqual(names, ["work", "er", "b"])

    def test_stays_on_one_disk(self):
        self.big("other/large", 500)
        lstat = os.lstat

        def other_disk(path):
            info = lstat(path)
            if Path(path).name == "other":
                return os.stat_result((*info[:2], info.st_dev + 1, *info[3:]))
            return info

        with mock.patch.object(find_space.os, "lstat", other_disk):
            self.assertEqual(list(scan(self.dir, 9)[0]), [str(self.dir)])

    def test_hard_links_count_once(self):
        os.link(str(self.big("a", 500)), str(self.dir / "b"))
        sizes, files, _ = scan(self.dir, 9)
        self.assertLess(sizes[str(self.dir)], 600 * 1024)
        self.assertEqual(len(files), 1)

    @needs_symlinks
    def test_links_are_not_followed(self):
        (self.dir / "loop").symlink_to(self.dir, target_is_directory=True)
        self.big("a", 10)
        self.assertEqual(len(scan(self.dir, 9)[0]), 1)

    @unittest.skipUnless(sys.platform.startswith("linux"), "files with holes differ between systems")
    def test_holes_take_no_space(self):
        with open(self.dir / "holes", "wb") as file:
            file.truncate(10 ** 9)
        self.assertLess(scan(self.dir, 9)[0][str(self.dir)], 10 ** 6)

    @needs_locks
    def test_says_what_it_could_not_read(self):
        self.make({"locked/a": "1"})
        unlock = lock(self.dir / "locked")
        try:
            self.assertIn("1 folder(s) can't be read", self.run_script("find_space.py", self.dir))
        finally:
            unlock()

    @unittest.skipUnless(sys.platform.startswith("linux"), "needs /proc")
    def test_deleted_files_that_are_still_open(self):
        path = self.big("log", 300)
        with subprocess.Popen([sys.executable, "-c", "import sys; f = open(sys.argv[1]); print(1, flush=True); input()",
                               str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as holder:
            holder.stdout.readline()
            path.unlink()
            found = [item for item in deleted_but_open(self.dir.stat().st_dev) if item[2] == str(path)]
            elsewhere = [item for item in deleted_but_open(self.dir.stat().st_dev + 1) if item[2] == str(path)]
            text = self.run_script("find_space.py", self.dir)
            holder.communicate(b"\n")
        self.assertEqual(len(found), 1)
        self.assertEqual(elsewhere, [])
        self.assertGreaterEqual(found[0][0], 300 * 1024)
        self.assertIn(f"held by python3 (process {holder.pid})" if "python3 " in found[0][1] else str(holder.pid), text)

    def test_prints_a_report(self):
        self.big("a/large", 200)
        text = self.run_script("find_space.py", self.dir, "--top", 1)
        self.assertIn("Biggest folders", text)
        self.assertIn("large", text)

    def test_wrong_options(self):
        self.assertIn("empty", self.run_script("find_space.py", "", ok=False))
        self.assertIn("not a folder", self.run_script("find_space.py", "missing", ok=False))
        self.assertIn("at least 1", self.run_script("find_space.py", self.dir, "--top", 0, ok=False))


if __name__ == "__main__":
    unittest.main()
