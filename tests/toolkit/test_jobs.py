"""Tests for jobs, which run several scripts in order."""
import argparse
import contextlib
import os
import signal
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests.helpers import ROOT, needs_signals, signal_when, start_listening
from tests.toolkit import test_command

from toolkit import catalog, jobs


class JobTest(test_command.CommandTest):
    def setUp(self):
        super().setUp()
        self.folder = self.home / ".config" / "helpful-scripts"

    def job(self, text, name="n"):
        """Save a job."""
        self.make({f"home/.config/helpful-scripts/jobs/{name}.txt": text})

    def log(self):
        return (self.folder / "logs" / "n.log").read_bytes().decode().replace("\r\n", "\n")


class RunTest(JobTest):
    def test_a_backup_job(self):
        self.make({"home/Documents/a.txt": "1", "home/My files/b": "2"})
        self.job('# every night\n\nbackup_folder ~/Documents backups\nbackup_folder ~/"My files" backups\n'
                 "find_duplicates backups\n")
        text = self.helpful("job", "run", "n")
        self.assertIn("--- 3 of 3: find_duplicates backups\n0 set(s) of duplicates found.\n--- done", text)
        self.assertIn("=== n: everything worked", text)
        self.assertEqual(len(list((self.home / "backups").glob("*.zip"))), 2)
        self.assertEqual(self.log(), text)

    def test_stops_at_the_first_failure(self):
        self.job("find_duplicates missing\ntidy_folder .\ntidy_folder .\n")
        text = self.helpful("job", "run", "n", ok=False, code=1)
        self.assertIn("FAILED with code 2", text)
        self.assertIn("The other 2 step(s) were skipped.", text)
        self.assertNotIn("2 of 3", text)

    def test_try_carries_on(self):
        self.job("try find_duplicates missing\nfind_duplicates .\n")
        text = self.helpful("job", "run", "n", ok=False, code=1)
        self.assertIn("0 set(s)", text)
        self.assertIn("=== n: FAILED: find_duplicates", text)

    def test_quiet_prints_only_failures(self):
        self.job("find_duplicates .\n")
        self.assertEqual(self.helpful("job", "run", "n", "--quiet"), "")
        self.assertIn("everything worked", self.log())
        self.job("find_duplicates missing\n")
        text = self.helpful("job", "run", "n", "--quiet", ok=False)
        self.assertEqual((text.count("==="), text.count("not a folder")), (2, 1))  # not the first run

    def test_nothing_runs_if_a_line_is_wrong(self):
        self.make({"home/x/a.txt": ""})
        for line in ("tidyfolder .", "rm -rf x", "try", 'find_duplicates "x', "find_duplicates Ann's"):
            with self.subTest(line):
                self.job(f"tidy_folder x --apply\n{line}\n")
                self.assertIn("line 2: ", self.helpful("job", "run", "n", ok=False))
                self.assertTrue((self.home / "x/a.txt").exists())

    def test_previews_are_pointed_out(self):
        self.make({"home/x/a.txt": ""})
        self.job("tidy_folder x\n")
        self.assertIn("only showed a preview", self.helpful("job", "run", "n"))
        self.job("tidy_folder x --apply\n")
        self.assertNotIn("preview", self.helpful("job", "run", "n"))
        self.assertFalse((self.home / "x/a.txt").exists())

    def test_changes_are_never_called_a_preview(self):
        for option in ("--app", '"--apply"'):  # the scripts take these for --apply
            with self.subTest(option):
                self.make({"home/f/a.txt": "1"})
                self.job(f"bulk_rename f a b {option}\n")
                self.assertNotIn("preview", self.helpful("job", "check", "n"))
                self.assertNotIn("preview", self.helpful("job", "run", "n"))
                self.assertTrue((self.home / "f" / "b.txt").exists())
                (self.home / "f" / "b.txt").unlink()

    def test_apply_as_a_name_is_still_a_preview(self):
        self.make({"home/f/a.txt": "1"})
        self.job("bulk_rename f -- --apply b\nbulk_rename -- f --apply b\n")
        self.assertEqual(self.helpful("job", "check", "n").count("only shows a preview"), 2)

    def test_nothing_matches(self):
        self.job("summarize_table *.csv\n")
        self.assertIn("no file matches *.csv", self.helpful("job", "run", "n", ok=False))

    def test_the_same_job_runs_once_at_a_time(self):
        self.job("find_duplicates .\n")
        (self.folder / "logs").mkdir()
        with mock.patch.object(jobs, "LOGS", self.folder / "logs"), jobs.only_one("n"):
            self.assertIn("still running", self.helpful("job", "run", "n", ok=False))
        self.helpful("job", "run", "n")

    @unittest.skipUnless(os.name == "posix", "needs Unix permissions")
    def test_names_of_files_stay_private(self):
        self.job("find_duplicates .\n")
        self.helpful("job", "run", "n")
        self.assertEqual((self.folder / "logs").stat().st_mode & 0o77, 0)
        self.assertEqual((self.folder / "logs/n.log").stat().st_mode & 0o77, 0)

    def test_a_long_log_starts_again(self):
        self.make({"n.log": "x" * 100})
        with mock.patch.object(jobs, "LONGEST_LOG", 50):
            log = jobs.Log(self.dir / "n.log", True)
            log.line("new")
            log.close(False)
        self.assertEqual((self.dir / "n.log").read_bytes(), b"new\n")
        self.assertEqual((self.dir / "n.old.log").stat().st_size, 100)

    def start(self):
        """Start a job that takes long, because one of its files never ends."""
        os.mkfifo(self.home / "endless")
        self.make({"home/a.csv": "x\n1\n"})
        self.job("summarize_table a.csv\nfind_duplicates .\n")
        # A step that hangs until it is stopped: opening a pipe that nobody writes to.
        script = self.dir / "run.py"
        script.write_text(f"""import sys
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'scripts/files')!r}]
from pathlib import Path
from files_common import run
from toolkit import jobs
slow = Path({str(self.dir)!r}, "slow.py")
slow.write_text('''import os, signal, sys, time
open("{self.dir}/slow.pid", "w").write(str(os.getpid()))
def end(*_):
    print("cleaned up")
    sys.exit(1)
signal.signal(signal.SIGTERM, end)
print("started")
time.sleep(60)
''')
real = jobs.read
def read(name):
    steps = real(name)
    steps[0].script.path = slow
    return steps
jobs.read = read
class args: name, quiet = "n", True
run(lambda: jobs.run_job(args))
""")
        return subprocess.Popen([sys.executable, str(script)], env=self.environment, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, preexec_fn=start_listening)

    @needs_signals
    def test_a_job_that_was_ended_by_force_cant_run_beside_its_script(self):
        """The script carries on after kill -9, so the job counts as running until the script ends too."""
        def started():
            with contextlib.suppress(OSError):
                return "started\n" in self.log()

        signal_when(self.start(), started, signal.SIGKILL)
        self.assertIn("still running", self.helpful("job", "run", "n", ok=False))
        script = int((self.dir / "slow.pid").read_text())
        os.kill(script, signal.SIGKILL)
        self.job("find_duplicates .\n")
        deadline = time.monotonic() + 10
        with mock.patch.object(jobs, "LOGS", self.folder / "logs"):
            while time.monotonic() < deadline:
                with contextlib.suppress(catalog.Problem), jobs.only_one("n"):
                    return
        self.fail("the lock is still held")

    def test_being_told_twice_doesnt_leave_the_script_running(self):
        process, log = mock.Mock(), mock.Mock()
        process.communicate.side_effect = [KeyboardInterrupt, (b"cleaned up", None)]
        try:
            jobs.stop(process, log)
        except KeyboardInterrupt:  # which would end all the tests
            self.fail("the script was left running")
        process.terminate.assert_called_once_with()
        log.write.assert_called_once_with(b"cleaned up")

    def test_a_quiet_job_that_was_stopped_prints_its_output(self):
        """So that cron mails what it was doing, for example when the computer shuts down."""
        self.job("find_duplicates .\n")
        script = self.dir / "run.py"
        script.write_text(f"""import argparse, sys
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'scripts/files')!r}]
from toolkit import jobs
def stopped(*_):
    raise KeyboardInterrupt
jobs.run_step = stopped
try:
    jobs.run_job(argparse.Namespace(name="n", quiet=True))
except KeyboardInterrupt:
    pass
""")
        result = subprocess.run([sys.executable, str(script)], env=self.environment, capture_output=True)
        self.assertIn(b"--- 1 of 1: find_duplicates .", result.stdout, result.stderr)
        self.assertIn(b"=== n: stopped", result.stdout)

    @needs_signals
    def test_a_killed_job_stops_its_script(self):
        def started():
            with contextlib.suppress(OSError):
                return "started\n" in self.log()

        code, errors = signal_when(self.start(), started, signal.SIGTERM)
        self.assertEqual((code, errors.strip()), (1, "Stopped."))
        self.assertTrue(self.log().endswith("started\ncleaned up\n=== n: stopped\n"), self.log())


class LineTest(test_command.CommandTest):
    def expand(self, line):
        with mock.patch.dict(os.environ, self.environment), contextlib.ExitStack() as stack:
            old = os.getcwd()
            stack.callback(os.chdir, old)
            os.chdir(str(self.dir))
            return jobs.Step(1, f"tidy_folder {line}").arguments()

    def test_words(self):
        home = str(self.home)
        for line, words in ((r"a  b\c", ["a", r"b\c"]), ("'a b' \"\" c'd e'\"f\"", ["a b", "", "cd ef"]),
                            ("~ ~/x '~/x' ~ann a~", [home, f"{home}/x", "~/x", "~ann", "a~"]),
                            ('"Ann\'s [1]" [ab] $HOME #1', ["Ann's [1]", "[ab]", "$HOME", "#1"]),
                            ("--output='a b'", ["--output=a b"])):
            with self.subTest(line):
                self.assertEqual(self.expand(line), words)

    def test_file_names(self):
        self.make({"a 1.x": "", "a2.x": "", "-b.x": "", ".h.x": "", "[c]/d.x": "", "home/e.x": ""})
        self.assertEqual(self.expand("*.x"), [os.path.join(".", "-b.x"), "a 1.x", "a2.x"])
        self.assertEqual(self.expand("a?.x '*.x'"), ["a2.x", "*.x"])
        self.assertEqual(self.expand('"a "*'), ["a 1.x"])
        self.make({"[q]1": "", "q1": ""})
        self.assertEqual(self.expand('"[q]"*'), ["[q]1"])  # inside quotes, brackets are only brackets
        self.assertEqual([os.path.basename(name) for name in self.expand("[c]/* ~/*.x")], ["d.x", "e.x"])

    def test_names_and_times(self):
        self.assertEqual((jobs.job_name("night-1"), jobs.time_of_day("2:05"), jobs.time_of_day("23:59")),
                         ("night-1", (2, 5), (23, 59)))
        for parse, texts in ((jobs.job_name, ["", "../x", "a b", "-x", "a.b", "x\n"]),
                             (jobs.time_of_day, ["", "24:00", "2", "2:5", "2:60", "2:30pm"])):
            for text in texts:
                with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                    parse(text)


class ManageTest(JobTest):
    def test_new_list_and_check(self):
        self.assertIn("no jobs yet", self.helpful("job"))
        self.assertIn("n.txt", self.helpful("job", "new", "n"))
        path = self.folder / "jobs" / "n.txt"
        template = path.read_text()
        self.assertIn("exists already", self.helpful("job", "new", "n", ok=False))
        self.assertIn("is empty", self.helpful("job", "run", "n", ok=False))
        path.write_text(template + "find_duplicates .\ntidy_folder .\n")
        self.assertIn("  find_duplicates .\n  tidy_folder .\n", self.helpful("job", "list"))
        text = self.helpful("job", "check", "n")
        self.assertIn("find_duplicates .\n  OK\n", text)
        self.assertIn("only shows a preview", text)
        self.assertFalse((self.folder / "logs").exists())

    def test_check_finds_what_is_missing(self):
        for line in ("find_space nowhere", "convert_table none.csv --to json", "check_videos none", "trim_video none.mp4"):
            with self.subTest(line):
                self.job(line)
                self.assertRegex(self.helpful("job", "check", "n", ok=False), "WRONG: (not a folder|file not found): no")
        self.make({"home/a.csv": "a\n1\n"})
        self.job("convert_table a.csv --to json\nfind_space .\nhelpful find_space\n")
        self.assertIn("All 3 step(s) can run", self.helpful("job", "check", "n"))

    def test_one_bad_job_does_not_hide_the_others(self):
        self.job("find_space\n", "z")
        (self.folder / "jobs" / "a.txt").mkdir()
        text = self.helpful("job")
        self.assertIn("can't be read", text)
        self.assertIn("find_space", text)

    def test_check_finds_wrong_options(self):
        self.job("find_duplicates .\nfind_duplicates missing\nclean_table a.csv --sorted x\nsummarize_table *.csv\n"
                 "check_server --nope\n")
        text = self.helpful("job", "check", "n", ok=False)
        self.assertIn("WRONG: argument folder: not a folder: missing", text)
        self.assertIn("no file matches *.csv", text)
        self.assertIn("4 of 5 step(s) can't run.", text)

    def test_log(self):
        self.job("find_duplicates .\n")
        self.assertIn("hasn't run yet", self.helpful("job", "log", "n", ok=False))
        self.helpful("job", "run", "n")
        last = self.helpful("job", "run", "n")
        self.assertEqual(self.helpful("job", "log", "n"), last)

    def test_schedule(self):
        self.job("find_duplicates .\n")
        text = self.helpful("job", "schedule", "n", "2:05")
        self.assertIn("job run n --quiet", text)
        self.assertIn("02:05" if os.name == "nt" else "  5 2 * * * ", text)
        args = argparse.Namespace(name="n", time=(14, 0))
        with mock.patch.object(jobs, "read"), mock.patch.object(jobs, "say") as say:
            with mock.patch.object(jobs.os, "name", "nt"):
                jobs.schedule(args)
            self.assertIn("/ST 14:00", say.call_args[0][0])
            with mock.patch.object(jobs.os, "name", "posix"), mock.patch.object(jobs.sys, "executable", "/a b/100%"):
                jobs.schedule(args)
            self.assertIn(r"0 14 * * * '/a b/100\%' ", " ".join(call[0][0] for call in say.call_args_list))

    def test_the_line_for_cmd(self):
        line = jobs.for_cmd(["x", "/TR", subprocess.list2cmdline([r"C:\it's a & b\h.py", "job"]), "a&b"])
        self.assertEqual(line, r"""x /TR "\"C:\it's a ^& b\h.py\" job" a^&b""")

    @unittest.skipUnless(os.name == "nt", "needs Windows")
    def test_cmd_passes_the_line_on(self):
        show = self.dir / "show.py"
        show.write_text("import sys; print(ascii(sys.argv[1:]))")
        words = ["/TR", subprocess.list2cmdline([r"C:\it's a & (b)\h.py", "job", "run"]), "a&b", "c d"]
        result = subprocess.run(f'cmd /d /s /c "{jobs.for_cmd([sys.executable, str(show), *words])}"',
                                capture_output=True)
        self.assertEqual(result.stdout.decode().strip(), ascii(words), result.stderr)

    def test_mistakes_are_explained(self):
        self.assertIn("no job called x", self.helpful("job", "run", "x", ok=False))
        self.assertIn("use only letters", self.helpful("job", "new", "../x", ok=False))
        self.make({"home/.config/helpful-scripts/jobs/n.txt": ""})
        (self.folder / "jobs/n.txt").write_bytes(b"tidy_folder caf\xe9\n")
        self.assertIn("UTF-8", self.helpful("job", "run", "n", ok=False))
        (self.folder / "jobs/n.txt").write_bytes(b"\xef\xbb\xbffind_duplicates .\r\n")  # as Notepad saves it
        self.helpful("job", "run", "n")

    def test_problems_name_the_line(self):
        with self.assertRaisesRegex(catalog.Problem, "line 7: there is no script"):
            jobs.Step(7, "xyzzy")


if __name__ == "__main__":
    unittest.main()
