import contextlib
import io
import os
import signal
import subprocess
import sys
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from tests.helpers import SCRIPTS, ScriptTest, needs_signals, signal_when, start_listening

import prune_backups
from backup_folder import backup
from prune_backups import choose_kept, find_backups


def nightly(days):
    """Return made-up backups for this many nights up to 2026-12-21, newest first."""
    last = datetime(2026, 12, 21, 2, 30)
    return [(last - timedelta(days=day), last - timedelta(days=day)) for day in range(days)]


class PruneBackupsTest(ScriptTest):
    category = "files"

    def zips(self, *names):
        for name in names:
            with zipfile.ZipFile(self.dir / name, "w") as archive:
                archive.writestr("a", "1")

    def test_keeps_some_of_each_age(self):
        kept = choose_kept(nightly(800), 3, daily=7, weekly=4, monthly=12)
        self.assertEqual(list(kept)[:7], [when for when, _ in nightly(7)])
        self.assertEqual(sum(reason == "monthly" for reason in kept.values()), 11)  # this month's is kept anyway
        self.assertEqual(min(kept), datetime(2026, 1, 31, 2, 30))
        self.assertLess(len(kept), 23)

    def test_keeping_is_stable_when_run_every_night(self):
        # Deleting each night must leave the same backups as deleting once, or the older ones never build up.
        left = []
        for when, path in reversed(nightly(500)):
            left = [(when, path), *left]
            kept = choose_kept(left, 3, daily=7, weekly=4, monthly=12)
            left = [item for item in left if item[1] in kept]
        self.assertGreaterEqual(sum(1 for month in {(when.year, when.month) for when, _ in left}), 12)

    def test_several_backups_in_one_day(self):
        times = [datetime(2026, 1, 2, hour) for hour in (20, 15, 10, 5)] + [datetime(2026, 1, 1)]
        kept = choose_kept([(when, when) for when in times], 1, daily=2, weekly=0, monthly=0)
        self.assertEqual(list(kept), [times[0], times[4]])

    def test_finds_what_backup_folder_writes(self):
        self.make({"my_docs/a": "1"})
        path = backup(self.dir / "my_docs", self.dir / "out", datetime(2026, 1, 2, 3, 4, 5))
        self.assertEqual(find_backups(self.dir / "out"), {"my_docs": [(datetime(2026, 1, 2, 3, 4, 5), path)]})

    def test_previews_then_deletes_only_backups(self):
        others = ["photos.zip", "a_2026-01-01.zip", "a_2026-13-01_000000.zip", "a_2026-01-01_000000.zip.partial"]
        self.zips("a_2026-01-03_000000.zip", "a_2026-01-02_000000.zip", "a_2026-01-01_000000.zip",
                  "b_2025-01-01_000000.zip", *others)
        (self.dir / "c_2020-01-01_000000.zip").mkdir()
        before = self.names()
        options = [self.dir, "--latest", 1, "--daily", 2, "--weekly", 0, "--monthly", 0]
        self.assertIn("Preview only: 1", self.run_script("prune_backups.py", *options))
        self.assertEqual(self.names(), before)
        self.assertIn("1 backup(s) deleted", self.run_script("prune_backups.py", *options, "--apply"))
        self.assertEqual(set(before) - set(self.names()), {"a_2026-01-01_000000.zip"})

    def test_name(self):
        self.zips("a_2026-01-02_000000.zip", "a_2026-01-01_000000.zip", "b_2026-01-02_000000.zip",
                  "b_2026-01-01_000000.zip")
        none = ["--latest", 1, "--daily", 0, "--weekly", 0, "--monthly", 0, "--apply"]
        self.run_script("prune_backups.py", self.dir, "--name", "a", *none)
        self.assertEqual(len(self.names()), 3)
        self.assertIn("No backups", self.run_script("prune_backups.py", self.dir, "--name", "x", ok=False))

    def test_a_damaged_backup_does_not_push_out_a_good_one(self):
        self.zips("a_2026-01-01_000000.zip")
        self.make({"a_2026-01-02_000000.zip": "cut off"})
        text = self.run_script("prune_backups.py", self.dir, "--latest", 1, "--daily", 1, "--weekly", 1,
                               "--monthly", 1, "--apply", ok=False)
        self.assertIn("CAN'T OPEN a_2026-01-02", text)
        self.assertEqual(len(self.names()), 2)

    def test_refuses_dangerous_or_wrong_amounts(self):
        self.zips("a_2026-01-01_000000.zip")
        for option in (["--latest", 0], ["--daily", -1], ["--weekly", "x"]):
            self.run_script("prune_backups.py", self.dir, *option, "--apply", ok=False)
        self.assertIn("not a folder", self.run_script("prune_backups.py", "missing", ok=False))
        self.assertEqual(len(self.names()), 1)

    def test_refuses_an_empty_folder_name(self):
        self.zips("a_2026-01-02_000000.zip", "a_2026-01-01_000000.zip")
        self.assertIn("empty", self.run_script("prune_backups.py", "", "--latest", 1, "--daily", 0, "--weekly", 0,
                                               "--monthly", 0, "--apply", ok=False))
        self.assertEqual(len(self.names()), 2)

    def test_wrong_dates_do_not_push_out_good_backups(self):
        self.zips("a_2026-01-01_000000.zip", "a_2026-01-02_000000.zip", "a_2999-01-01_000000.zip")
        self.assertIn("future", self.run_script("prune_backups.py", self.dir, "--latest", 1, "--daily", 0,
                                                "--weekly", 0, "--monthly", 0, "--apply"))
        self.assertEqual(self.names(), ["a_2026-01-02_000000.zip", "a_2999-01-01_000000.zip"])

    def many(self):
        """Make 1500 backups, and return a command that deletes all but one."""
        self.zips("a_2026-01-01_000000.zip")
        data = (self.dir / "a_2026-01-01_000000.zip").read_bytes()
        for number in range(1500):
            (self.dir / f"a_2025-01-01_{number // 60:04}{number % 60:02}.zip").write_bytes(data)
        return [sys.executable, str(SCRIPTS / "files" / "prune_backups.py"), str(self.dir), "--latest", "1",
                "--daily", "0", "--weekly", "0", "--monthly", "0", "--apply"]

    @needs_signals
    def test_finishes_when_nobody_reads_the_output(self):
        command = self.many()
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            process.stdout.readline()
            process.stdout.close()
            self.assertEqual(process.stderr.read(), b"")
        self.assertEqual((process.returncode, len(self.names())), (0, 1))

    @needs_signals
    def test_says_how_far_it_got_when_stopped(self):
        command = self.many()
        with open(os.devnull, "w") as nowhere, \
                subprocess.Popen(command, stdout=nowhere, stderr=subprocess.PIPE, preexec_fn=start_listening) as process:
            code, text = signal_when(process, lambda: len(os.listdir(self.dir)) < 1490, signal.SIGHUP)
        self.assertEqual(code, 1)
        self.assertRegex(text, r"^Stopped\. \d+ backup")

    def test_carries_on_if_one_cannot_be_deleted(self):
        self.zips(*(f"a_2026-01-0{day}_000000.zip" for day in (1, 2, 3)))
        delete = Path.unlink

        def fail_on_second(path):
            if "01-02" in path.name:
                raise OSError("in use")
            delete(path)

        out, err = io.TextIOWrapper(io.BytesIO()), io.TextIOWrapper(io.BytesIO())
        with mock.patch.object(Path, "unlink", fail_on_second), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err), self.assertRaises(SystemExit), \
                mock.patch("sys.argv", ["x", str(self.dir), "--latest", "1", "--daily", "0", "--weekly", "0",
                                        "--monthly", "0", "--apply"]):
            prune_backups.main()
        self.assertEqual(self.names(), ["a_2026-01-02_000000.zip", "a_2026-01-03_000000.zip"])

    def test_counts_what_it_deleted_if_stopped_at_the_last_line(self):
        self.zips("photos_2026-12-20_023000.zip", "photos_2026-12-21_023000.zip")

        def interrupted(text):
            if "MB freed" in text:
                raise KeyboardInterrupt

        with mock.patch.object(prune_backups, "say", interrupted), \
                mock.patch("sys.argv", ["prune_backups.py", str(self.dir), "--latest", "1", "--daily", "0",
                                        "--weekly", "0", "--monthly", "0", "--apply"]), \
                mock.patch("files_common.signal.signal"), \
                contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), self.assertRaises(SystemExit) as caught:
            prune_backups.main()
        self.assertEqual(caught.exception.code, "Stopped. 1 backup(s) deleted.")


if __name__ == "__main__":
    unittest.main()
