"""Tests for the helpful command: finding, explaining and starting scripts, and setting up."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, SCRIPTS, ScriptTest, needs_symlinks, start_listening

sys.path.insert(0, str(ROOT))

import helpful
from toolkit import catalog, setup


class CommandTest(ScriptTest):
    """Gives every test a home folder of its own."""

    def setUp(self):
        super().setUp()
        self.home = self.dir / "home"
        self.home.mkdir()
        self.environment = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home)}

    def helpful(self, *args, ok=True, code=None, **changes):
        """Run the command. Return all it printed."""
        result = subprocess.run([sys.executable, str(ROOT / "helpful.py"), *map(str, args)], cwd=str(self.dir),
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env={**self.environment, **changes})
        text = result.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        self.assertEqual(result.returncode == 0, ok, text)
        if code is not None:
            self.assertEqual(result.returncode, code, text)
        self.assertNotIn("Traceback", text)
        return text


class CatalogTest(CommandTest):
    def test_lists_every_script(self):
        text = self.helpful()
        for path in SCRIPTS.glob("*/*.py"):
            self.assertEqual(f"  {path.stem} " in text, not path.stem.endswith("_common"), path.stem)
        self.assertEqual(text, self.helpful("list"))
        self.assertNotIn("compress_video", self.helpful("list", "files"))
        self.helpful("list", "nothing", ok=False)

    def test_finds_by_what_a_script_does(self):
        self.assertIn("find_duplicates", self.helpful("find", "identical"))
        text = self.helpful("find", "PHOTOS", "date")
        self.assertIn("sort_photos", text)
        self.assertNotIn("shrink_images", text)
        self.assertIn("verify_files", self.helpful("find", "wedding"))  # only its page mentions this
        self.assertIn('"helpful list"', self.helpful("find", "xyzzy", ok=False))

    def test_names_can_be_typed_in_many_ways(self):
        for name in ("tidy_folder", "tidy-folder", "Tidy_Folder.py", "scripts/files/tidy_folder.py"):
            self.assertEqual(catalog.find(name).name, "tidy_folder")
        for name, message in (("compres_video", "compress_video"), ("gif", "video_to_gif"), ("xyzzy", "helpful list"),
                              ("", "helpful list")):
            with self.subTest(name), self.assertRaisesRegex(catalog.Problem, message):
                catalog.find(name)

    def test_no_script_is_hidden_by_a_command(self):
        self.assertEqual(helpful.make_parser()[1] & {script.name for script in catalog.scripts()}, set())

    def test_previews_are_known(self):
        self.assertEqual({script.name for script in catalog.scripts() if script.previews},
                         {"bulk_rename", "tidy_folder", "prune_backups", "sort_photos"})

    def test_version(self):
        self.assertRegex(self.helpful("--version"), r"^helpful scripts \d+\.\d+\.\d+\n$")

    def test_shows_the_page(self):
        self.assertTrue(self.helpful("docs", "tidy_folder").startswith("# tidy_folder.py"))


class StartTest(CommandTest):
    def test_a_script_gets_everything_as_it_was_typed(self):
        self.make({"a/x--help.txt": "", "a/y z.txt": ""})
        self.helpful("bulk_rename", "--apply", "--", "a", "--help", " %&")
        self.assertEqual(self.names(), ["a/x %&.txt", "a/y z.txt"])

    def test_exit_codes_and_help_are_those_of_the_script(self):
        self.assertIn("usage: tidy_folder.py", self.helpful("tidy_folder", "--help"))
        self.helpful("tidy_folder", "missing", code=2, ok=False)
        self.helpful("summarize_table", "missing", code=1, ok=False)
        self.assertIn("--folder PATH", self.helpful("web", "--help"))

    def test_help_can_come_first(self):
        self.assertEqual(self.helpful("help"), self.helpful("--help"))
        self.assertEqual(self.helpful("HELP", "tidy_folder"), self.helpful("tidy_folder", "--help"))
        self.assertEqual(self.helpful("List"), self.helpful("list"))

    def test_mistakes_are_explained(self):
        self.assertIn("Did you mean tidy_folder?", self.helpful("tidyfolder", ok=False))
        self.helpful("--nonsense", ok=False)
        self.assertIn("examples:", self.helpful("--help"))

    @unittest.skipUnless(sys.platform.startswith("linux"), "needs /proc")
    def test_a_signal_reaches_the_script(self):
        """The script takes the place of the command. Otherwise killing the command would leave the script behind."""
        process = subprocess.Popen([sys.executable, str(ROOT / "helpful.py"), "web", "--folder", str(self.dir), "--port",
                                    "0"], env=self.environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   preexec_fn=start_listening)
        self.addCleanup(process.stdout.close)
        for line in process.stdout:
            if line.startswith(b"Folders:"):
                break
        running = Path(f"/proc/{process.pid}/cmdline").read_bytes()
        process.terminate()
        self.assertEqual((process.stdout.read(), process.wait(20)), (b"Stopped.\n", 0))
        self.assertIn(b"server.py", running)

    def test_without_exec(self):
        with mock.patch.object(catalog.os, "name", "nt"), mock.patch.object(catalog.subprocess, "call", return_value=3) \
                as call, self.assertRaises(SystemExit) as end:
            catalog.start("x.py", ["a"])
        self.assertEqual((end.exception.code, call.call_args[0][0][1:]), (3, ["x.py", "a"]))
        with mock.patch.object(catalog.os, "name", "nt"), \
                mock.patch.object(catalog.subprocess, "call", side_effect=KeyboardInterrupt), \
                self.assertRaises(SystemExit) as end:
            catalog.start("x.py", [])
        self.assertEqual(end.exception.code, 1)

    @unittest.skipUnless(os.name == "nt", "needs Windows")
    def test_the_windows_command(self):
        result = subprocess.run(["cmd", "/c", str(ROOT / "helpful.cmd"), "find", "identical"], capture_output=True)
        self.assertIn(b"find_duplicates", result.stdout, result.stderr)


class SetupTest(CommandTest):
    def test_doctor(self):
        with tempfile.TemporaryDirectory() as empty:
            text = self.helpful("doctor", PATH=empty, ok=False)
        self.assertIn("MISSING  ffmpeg", text)
        self.assertIn("optional gifsicle", text)

    def test_doctor_when_everything_is_there(self):
        with mock.patch.object(setup, "ffmpeg_version", return_value="4.2.7"), mock.patch.object(setup, "say") as say, \
                mock.patch.object(setup.importlib.util, "find_spec"), mock.patch.object(setup.shutil, "which"):
            setup.doctor(None)
        self.assertEqual(say.call_args[0][0], "Every script has what it needs.")

    def test_doctor_names_each_thing_that_is_missing(self):
        # What is missing, what is said about it, and how many things that makes.
        for gone, line, count in (("ffmpeg", "MISSING  ffmpeg", 1), ("ffprobe", "MISSING  ffmpeg", 1),
                                  ("PIL", "MISSING  Pillow", 1), ("numpy", "optional NumPy", 0),
                                  ("gifsicle", "optional gifsicle", 0), ("helpful", "optional helpful", 0)):
            with self.subTest(gone), mock.patch.object(setup, "say") as say, \
                    mock.patch.object(setup.subprocess, "run") as run, \
                    mock.patch.object(setup.importlib.util, "find_spec", side_effect=lambda name, gone=gone: name != gone or None), \
                    mock.patch.object(setup.shutil, "which", side_effect=lambda name, gone=gone: name != gone or None):
                run.return_value = mock.Mock(returncode=0, stdout=b"ffmpeg version 4.2.7-0ubuntu0.1 Copyright")
                if count:
                    with self.assertRaisesRegex(SystemExit, "^1 thing"):
                        setup.doctor(None)
                else:
                    setup.doctor(None)
                text = "\n".join(call[0][0] for call in say.call_args_list)
                self.assertRegex(text, line)
                self.assertEqual(len(re.findall("^(?:MISSING|optional)", text, re.M)), 1, text)
                self.assertEqual("OK       ffmpeg 4.2.7-0ubuntu0.1" in text, not gone.startswith("ff"))

    def test_doctor_with_a_broken_ffmpeg(self):
        with mock.patch.object(setup.shutil, "which"), mock.patch.object(setup.subprocess, "run", side_effect=OSError):
            self.assertIsNone(setup.ffmpeg_version())

    @unittest.skipUnless(os.name == "posix", "Windows has no folder for commands")
    @needs_symlinks
    def test_install_and_remove(self):
        link = self.home / ".local/bin/helpful"
        self.assertIn("isn't installed", self.helpful("install", "--remove"))
        self.assertIn(".profile", self.helpful("install"))
        self.assertNotIn(".profile", self.helpful("install", PATH=f"{link.parent}:{os.environ['PATH']}"))
        result = subprocess.run([str(link), "find", "identical"], capture_output=True, env=self.environment)
        self.assertIn(b"find_duplicates", result.stdout, result.stderr)
        link.unlink()
        link.symlink_to("/old/place/helpful.py")  # the scripts were moved
        self.helpful("install")
        self.assertEqual(link.resolve(), ROOT / "helpful.py")
        self.helpful("install", "--remove")
        self.assertFalse(os.path.lexists(link))

    @unittest.skipUnless(os.name == "posix", "Windows has no folder for commands")
    def test_somebody_elses_command_is_left_alone(self):
        self.make({"home/.local/bin/helpful": "mine"})
        for args in (["install"], ["install", "--remove"]):
            self.assertIn("left alone", self.helpful(*args, ok=False))
        self.assertEqual((self.home / ".local/bin/helpful").read_text(), "mine")

    def test_install_on_windows_only_explains(self):
        with mock.patch.object(setup.os, "name", "nt"), mock.patch.object(setup, "say") as say:
            setup.install(mock.Mock(remove=False))
            self.assertTrue(setup.typed().startswith("python "))
        self.assertIn(str(ROOT), " ".join(call[0][0] for call in say.call_args_list))


if __name__ == "__main__":
    unittest.main()
