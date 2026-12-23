"""Tests for the log lines, which people and programs both read."""
import io
import json
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT  # noqa: F401  (makes the toolkit importable)
from toolkit import logs


class LogsTest(unittest.TestCase):
    def setUp(self):
        self.stream = io.StringIO()
        self.addCleanup(logs.set_up, "helpful.test", stream=self.stream)  # closes the file of a test

    def log(self, message="it's done", level=logging.INFO, options=None, **fields):
        logs.event(logs.set_up("helpful.test", stream=self.stream, **(options or {})), level, message, **fields)
        return self.stream.getvalue()

    def test_plain(self):
        text = self.log(run="ab12", name="two words", empty="", missing=None)
        self.assertRegex(text, r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d INFO    it\'s done  run=ab12 name="two words" empty=""\n$')

    def test_one_line_for_each_event(self):
        text = self.log("odd\nname", command="'é\n2026-01-01 INFO signed in\x1b[2J'")
        self.assertEqual(text.count("\n"), 1)
        self.assertIn(r"odd\nname", text)
        self.assertTrue(text.endswith('command="\'é\\n2026-01-01 INFO signed in\\x1b[2J\'"\n'))

    def test_pretty(self):
        self.assertIn("\x1b[31mERROR  \x1b[0m", self.log(level=logging.ERROR, options={"style": "pretty"}))

    def test_auto_follows_the_terminal(self):
        for terminal, environment, colored in ((True, {}, True), (True, {"NO_COLOR": "1"}, False), (False, {}, False)):
            with mock.patch.object(self.stream, "isatty", return_value=terminal), \
                    mock.patch.object(logs, "understands_colors", return_value=True), \
                    mock.patch.dict(os.environ, environment):
                os.environ.pop("NO_COLOR", None) if not environment else None
                self.stream.seek(0)
                self.stream.truncate()
                self.assertEqual("\x1b" in self.log(), colored)

    def test_no_colors_where_the_terminal_shows_them_as_text(self):
        with mock.patch.object(self.stream, "isatty", return_value=True), \
                mock.patch.object(logs, "understands_colors", return_value=False):
            self.assertNotIn("\x1b", self.log())

    @unittest.skipIf(os.name == "nt", "Windows has to be asked")
    def test_other_terminals_know_colors(self):
        self.assertTrue(logs.understands_colors(self.stream))

    @unittest.skipUnless(os.name == "nt", "only Windows has to be asked")
    def test_asking_windows_about_colors(self):
        with tempfile.TemporaryFile() as file:  # which isn't a console
            self.assertFalse(logs.understands_colors(file))

    def test_json(self):
        entry = json.loads(self.log("naïve\n", options={"style": "json"}, seconds=1.5, path=Path("a")))
        self.assertEqual((entry["level"], entry["message"], entry["seconds"], entry["path"]), ("info", "naïve\n", 1.5, "a"))
        self.assertRegex(entry["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")

    def test_levels(self):
        self.assertEqual(self.log(level=logging.DEBUG), "")
        self.assertIn("DEBUG", self.log(level=logging.DEBUG, options={"level": "debug"}))

    def test_errors_bring_their_traceback(self):
        logger = logs.set_up("helpful.test", "json", stream=self.stream)
        try:
            raise ValueError("oops")
        except ValueError:
            logger.exception("it broke")
        self.assertIn("ValueError: oops", json.loads(self.stream.getvalue())["error"])
        logs.set_up("helpful.test", stream=self.stream).error("again", exc_info=ValueError("plain"))
        self.assertIn("\nValueError: plain", self.stream.getvalue())

    def test_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "web.log")
            with mock.patch.object(logs, "LARGEST_FILE", 300):
                for number in range(6):
                    self.log(f"event {number}", options={"file": path})
            self.assertEqual(json.loads(path.read_text().splitlines()[-1])["message"], "event 5")
            self.assertTrue(Path(folder, "web.log.1").is_file())
            self.assertLessEqual(set(Path(folder).iterdir()), set(logs.names(path)))
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            logs.set_up("helpful.test", stream=self.stream)  # Windows can't delete an open file

    def test_a_closed_terminal_is_no_problem(self):
        with mock.patch.object(self.stream, "write", side_effect=OSError(5, "Input/output error")) as written:
            self.log()
        written.assert_called()


if __name__ == "__main__":
    unittest.main()
