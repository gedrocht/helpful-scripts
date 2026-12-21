import argparse
import contextlib
import io
import os
import signal
import subprocess
import sys
import unittest
from unittest import mock

from tests.helpers import ScriptTest, lock, needs_locks, needs_signals

import files_common
from files_common import carry_out, folder_argument, name_length, name_limit, path_argument, run, size_argument


class ArgumentTest(ScriptTest):
    def test_paths(self):
        self.assertEqual(path_argument(str(self.dir / "new")), self.dir / "new")
        self.assertEqual(folder_argument(str(self.dir)), self.dir)
        self.make({"file": "1"})
        for text, message in (("", "is empty"), (str(self.dir / "file"), "not a folder"),
                              (str(self.dir / "missing"), "not a folder"), (str(self.dir / "file" / "x"), "not a folder")):
            with self.subTest(text), self.assertRaisesRegex(argparse.ArgumentTypeError, message):
                folder_argument(text)

    def test_a_name_that_no_folder_can_have(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            folder_argument("x" * 5000)

    @needs_locks
    @unittest.skipUnless(os.name == "posix", "Windows only locks the list of names")
    def test_a_folder_inside_a_locked_one(self):
        (self.dir / "locked" / "inside").mkdir(parents=True)
        self.addCleanup(lock(self.dir / "locked"))
        with self.assertRaisesRegex(argparse.ArgumentTypeError, "can't open"):
            folder_argument(str(self.dir / "locked" / "inside"))

    def test_sizes(self):
        self.assertEqual([size_argument("0"), size_argument("12")], [0, 12])
        for text in ("-1", "1.5", "1KB", "", "nan"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                size_argument(text)

    def test_name_lengths(self):
        self.assertGreater(name_limit(self.dir), 100)
        with mock.patch.object(files_common.os, "pathconf", side_effect=OSError, create=True):
            self.assertEqual(name_limit(self.dir), 255)
        for platform, length in (("linux", 6), ("win32", 2), ("darwin", 2)):
            with self.subTest(platform), mock.patch.object(sys, "platform", platform):
                self.assertEqual(name_length("\u65e5\u672c"), length)


class StoppingTest(ScriptTest):
    def test_counts_a_file_that_was_done_just_before_the_signal(self):
        self.make({"a1": "1", "a2": "2", "a3": "3"})
        plan = [(self.dir / f"a{number}", self.dir / f"b{number}") for number in (1, 2, 3)]

        def rename(old, new):
            old.rename(new)
            if old.name == "a2":
                raise KeyboardInterrupt

        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "renaming 2 of 3"):
            carry_out(plan, rename, "renaming")

    def test_known_problems_take_one_line(self):
        for error, message in ((OSError("disk full"), "Error: disk full"), (KeyboardInterrupt(), "All stopped.")):
            with self.subTest(message), mock.patch.object(files_common.signal, "signal"), \
                    contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), self.assertRaises(SystemExit) as caught:
                run(mock.Mock(side_effect=error), stopped="All stopped.")
            self.assertEqual(caught.exception.code, message)

    @needs_signals
    def test_nohup_keeps_a_job_running(self):
        for name in ("SIGHUP", "SIGTERM"):
            number = getattr(signal, name)
            self.addCleanup(signal.signal, number, signal.getsignal(number))
        signal.signal(signal.SIGHUP, signal.SIG_IGN)  # what nohup does
        with mock.patch("sys.stdout"):
            run(lambda: None)
        self.assertEqual(signal.getsignal(signal.SIGHUP), signal.SIG_IGN)
        self.assertEqual(signal.getsignal(signal.SIGTERM), files_common.interrupt)


class SayTest(ScriptTest):
    def test_exits_cleanly_if_nobody_reads_the_output(self):
        # Without a new place for the output, Python 3.8 fails to write it at exit, with status 120. Newer ones may not.
        reader, writer = os.pipe()
        os.close(reader)
        folder = os.path.dirname(files_common.__file__)
        code = f"import sys; sys.path.insert(0, {folder!r}); from files_common import say; say('a'); say('b')"
        try:
            result = subprocess.run([sys.executable, "-c", code], stdout=writer, stderr=subprocess.PIPE)
        finally:
            os.close(writer)
        self.assertEqual((result.returncode, result.stderr), (0, b""))


if __name__ == "__main__":
    unittest.main()
