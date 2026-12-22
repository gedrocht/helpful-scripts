import contextlib
import io
import os
import signal
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import SCRIPTS, ScriptTest, lock, needs_locks, needs_signals, needs_symlinks, signal_when, \
    start_listening

import bulk_rename
from bulk_rename import plan_renames


class BulkRenameTest(ScriptTest):
    category = "files"

    def test_hidden_files_are_left_alone(self):
        self.make({".bashrc": "settings", "bash notes.txt": "notes"})
        self.assertEqual([(old.name, new.name) for old, new in plan_renames(self.dir, "bash", "shell")],
                         [("bash notes.txt", "shell notes.txt")])

    def test_files_do_not_become_hidden(self):
        self.make({"IMG.jpg": "photo"})
        with self.assertRaisesRegex(ValueError, "hidden"):
            plan_renames(self.dir, "IMG", "")

    def test_previews_then_applies(self):
        self.make({"IMG_1.jpg": "1", "other.txt": "2"})
        self.assertIn("Preview only: 1", self.run_script("bulk_rename.py", self.dir, "IMG_", "trip-"))
        self.assertEqual(self.names(), ["IMG_1.jpg", "other.txt"])
        self.assertIn("1 file(s) renamed", self.run_script("bulk_rename.py", self.dir, "IMG_", "trip-", "--apply"))
        self.assertEqual(self.names(), ["other.txt", "trip-1.jpg"])

    def test_plain_text_is_literal(self):
        self.make({"a.txt": "1"})
        self.assertEqual([new.name for _, new in plan_renames(self.dir, ".", "-")], ["a-txt"])
        self.assertEqual([new.name for _, new in plan_renames(self.dir, "a", "$1")], ["$1.txt"])

    def test_regex_can_reuse_groups(self):
        self.make({"2026-12.txt": "1"})
        self.run_script("bulk_rename.py", self.dir, r"(\d+)-(\d+)", r"\2-\1", "--regex", "--apply")
        self.assertEqual(self.names(), ["12-2026.txt"])

    def test_folders_keep_their_names(self):
        self.make({"old/old.txt": "1"})
        self.assertEqual(plan_renames(self.dir, "old", "new"), [])

    def test_refuses_collisions(self):
        self.make({"a1": "1", "a2": "2", "b": "3"})
        text = self.run_script("bulk_rename.py", self.dir, r"\d", "", "--regex", "--apply", ok=False)
        self.assertIn("would both become 'a'", text)
        with self.assertRaisesRegex(ValueError, "already exists"):
            plan_renames(self.dir, "a1", "b")
        self.assertEqual(self.names(), ["a1", "a2", "b"])

    def test_refuses_names_that_differ_only_in_case(self):
        self.make({"a1": "1", "A2": "2"})
        with self.assertRaisesRegex(ValueError, "would both become"):
            plan_renames(self.dir, r"\d", "", regex=True)

    def test_refuses_invalid_names(self):
        self.make({"a": "1"})
        for name in ("", ".", "..", "sub/a", "sub\\a"):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "invalid name"):
                plan_renames(self.dir, "a", name)

    def test_refuses_wrong_input(self):
        self.make({"a": "1"})
        for args, message in (((self.dir / "a", "a", "b"), "not a folder"),
                              ((self.dir, "", "b"), "can't be empty"),
                              ((self.dir, "(", "b", "--regex"), "Nothing renamed"),
                              ((self.dir, "a", r"\7", "--regex"), "Nothing renamed")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("bulk_rename.py", *args, "--apply", ok=False))
        self.assertEqual(self.names(), ["a"])

    def test_says_how_far_it_got_if_a_rename_fails(self):
        self.make({"a1": "1", "a2": "2"})
        rename = Path.rename

        def fail_on_second(old, new):
            if old.name == "a2":
                raise OSError("disk trouble")
            return rename(old, new)

        output = io.TextIOWrapper(io.BytesIO())
        with mock.patch.object(Path, "rename", fail_on_second), contextlib.redirect_stdout(output), \
                mock.patch("sys.argv", ["bulk_rename.py", str(self.dir), "a", "b", "--apply"]), \
                self.assertRaisesRegex(SystemExit, "after renaming 1 of 2 .*disk trouble"):
            bulk_rename.main()
        self.assertEqual(self.names(), ["a2", "b1"])

    def test_never_replaces_a_hard_link(self):
        # These two names are one file. Renaming one to the other once deleted a name.
        self.make({"real": "precious"})
        os.link(self.dir / "real", self.dir / "hard_real")
        with self.assertRaises(ValueError):
            plan_renames(self.dir, "hard_", "")
        self.assertEqual(self.names(), ["hard_real", "real"])

    @needs_symlinks
    def test_never_replaces_a_symbolic_link(self):
        self.make({"real": "precious"})
        (self.dir / "link_real").symlink_to("real")
        (self.dir / "broken").symlink_to("missing")
        for find, replace in (("link_", ""), ("real", "broken")):
            with self.subTest(find), self.assertRaises(ValueError):
                plan_renames(self.dir, find, replace)
        self.assertEqual((self.dir / "real").read_text(), "precious")

    def test_can_change_only_case(self):
        self.make({"photo.JPG": "1"})
        self.run_script("bulk_rename.py", self.dir, "JPG", "jpg", "--apply")
        self.assertEqual([p.name for p in self.dir.iterdir()], ["photo.jpg"])

    def test_unusual_names_do_not_crash_output(self):
        self.make({"\u65e51": "1"})
        self.run_script("bulk_rename.py", self.dir, "1", "2", "--apply", env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(self.names(), ["\u65e52"])

    def test_accepts_text_starting_with_dash(self):
        self.make({"a-copy.txt": "1"})
        self.run_script("bulk_rename.py", "--apply", "--", self.dir, "-copy", "")
        self.assertEqual(self.names(), ["a.txt"])


    def test_refuses_names_that_are_too_long(self):
        self.make({"a1": "1", "a2" + "x" * 240: "2"})
        text = self.run_script("bulk_rename.py", self.dir, "a", "y" * 100, "--apply", ok=False)
        self.assertIn("is too long", text)
        self.assertEqual(self.names(), ["a1", "a2" + "x" * 240])

    def test_an_empty_folder_name_is_not_the_current_folder(self):
        self.make({"a": "1"})
        self.assertIn("name is empty", self.run_script("bulk_rename.py", "", "a", "b", "--apply", ok=False))
        self.assertEqual(self.names(), ["a"])

    def test_finishes_if_nobody_reads_the_output(self):
        self.make({f"a{number}": "" for number in range(300)})
        process = subprocess.Popen([sys.executable, str(SCRIPTS / "files" / "bulk_rename.py"), str(self.dir), "a", "b",
                                    "--apply"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.stdout.close()  # what head does when it has enough
        errors = process.stderr.read()
        process.stderr.close()
        self.assertEqual((process.wait(timeout=20), errors), (0, b""))
        self.assertEqual({name[0] for name in self.names()}, {"b"})

    @needs_signals
    def test_says_how_far_it_got_when_stopped(self):
        self.make({f"a{number:05}": "" for number in range(20000)})
        process = subprocess.Popen([sys.executable, str(SCRIPTS / "files" / "bulk_rename.py"), str(self.dir), "a", "b",
                                    "--apply"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, preexec_fn=start_listening)
        code, errors = signal_when(process, (self.dir / "b00100").exists, signal.SIGHUP)
        done = sum(name.startswith("b") for name in self.names())
        self.assertLess(done, 20000)
        self.assertEqual((code, errors), (1, f"Stopped after renaming {done} of 20000 file(s)\n"))

    @needs_locks
    def test_explains_a_locked_folder(self):
        self.make({"locked/inside/a": "1"})
        unlock = lock(self.dir / "locked")
        try:
            self.assertIn("Nothing renamed", self.run_script("bulk_rename.py", "locked", "a", "b", ok=False))
        finally:
            unlock()

    def test_only_says_that_nothing_was_renamed_if_that_is_so(self):
        self.make({"a": "1"})
        planner = "plan_renames"
        for name, message in ((planner, "Stopped. Nothing renamed."), ("carry_out", "Stopped.")):
            with self.subTest(name), mock.patch.object(bulk_rename, name, side_effect=KeyboardInterrupt), \
                    mock.patch("sys.argv", ["bulk_rename.py", str(self.dir), "a", "b", "--apply"]), \
                    mock.patch("files_common.signal.signal"), \
                    contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), self.assertRaises(SystemExit) as caught:
                bulk_rename.main()
            self.assertEqual(caught.exception.code, message)


if __name__ == "__main__":
    unittest.main()
