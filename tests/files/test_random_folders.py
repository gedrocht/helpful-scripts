"""Run the file scripts on many random folders, and check that no file is ever lost or changed."""
import contextlib
import io
import os
import random
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from unittest import mock

from tests.helpers import can_make_symlinks

import backup_folder
import bulk_rename
import find_duplicates
import sort_photos
import tidy_folder

# The weekly check on GitHub asks for more rounds.
ROUNDS = int(os.environ.get("RANDOM_ROUNDS", "300"))
# Chosen to collide with each other, with the folders that the scripts make, and after renaming.
NAMES = ["a", "b", "A", "ab", "aa", "Other", "Images", "a.pdf", "b.pdf", "A.PDF", "x.jpg", "x (1).jpg", "a.tar.gz",
         "ba", "bb.pdf", ".hid", "q.part", "2021-03-04.jpg", "IMG_20210304_120000.jpg", "2021"]
LINKS = can_make_symlinks()


def fill(folder, rng):
    for name in rng.sample(NAMES, rng.randint(1, 9)):
        path, kind = folder / name, rng.random()
        if os.path.lexists(path):  # "a" and "A" are one file on Windows and macOS
            continue
        if kind < 0.15 and LINKS:
            path.symlink_to(rng.choice(NAMES))
        elif kind < 0.25 and name in ("Images", "Other", "2021"):
            path.mkdir()
            (path / rng.choice(NAMES)).write_text(f"inside {name}")
        else:
            path.write_text(rng.choice(["same", f"{name}!"]))


def contents(folder):
    """Count what the folder holds, whatever the names: file contents and where links point."""
    found = Counter()
    for root, folders, names in os.walk(folder):
        for path in (Path(root, name) for name in folders + names):
            if path.is_symlink():
                found["link", os.readlink(path)] += 1
            elif path.is_file():
                found["file", path.read_bytes()] += 1
    return found


def run_main(script, *args):
    """Run a script in this process, which is much faster. Refusing to act is fine, but crashing is not."""
    output, errors = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
    with mock.patch("sys.argv", [script.__name__, *map(str, args)]), contextlib.redirect_stdout(output), \
            contextlib.redirect_stderr(errors), contextlib.suppress(SystemExit):
        script.main()


class RandomFolderTest(unittest.TestCase):
    def test_no_file_is_ever_lost_or_changed(self):
        for seed in range(ROUNDS):
            rng = random.Random(seed)
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as temp:
                folder, backups = Path(temp, "work"), Path(temp, "backups")
                folder.mkdir()
                fill(folder, rng)
                before = contents(folder)
                runs = [(find_duplicates, folder), (backup_folder, folder, backups), (tidy_folder, folder, "--apply"),
                        (bulk_rename, folder, rng.choice(["a", "b", ".pdf", "A", "x"]),
                         rng.choice(["", "a", "b", ".jpg", "A"]), "--apply"),
                        (sort_photos, folder, folder, "--apply")]
                rng.shuffle(runs)
                for script, *args in runs:
                    run_main(script, *args)
                    self.assertEqual(contents(folder), before, script.__name__)
                    if script is backup_folder:
                        self.check_backup(folder, backups)

    def check_backup(self, folder, backups):
        [target] = backups.iterdir()
        with zipfile.ZipFile(target) as archive:
            for path in folder.rglob("*"):
                if path.is_file():
                    self.assertEqual(archive.read(path.relative_to(folder.parent).as_posix()), path.read_bytes())


if __name__ == "__main__":
    unittest.main()
