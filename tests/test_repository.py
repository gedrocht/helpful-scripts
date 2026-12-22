"""Rules that every script in the repository follows."""
import ast
import shutil
import subprocess
import sys
import unittest

from tests.helpers import ROOT, SCRIPTS

EVERY_FILE = sorted(SCRIPTS.rglob("*.py"))
# Files with names that end in _common hold code that scripts import.
COMMANDS = [path for path in EVERY_FILE if not path.stem.endswith("_common")]


class RepositoryTest(unittest.TestCase):
    def test_scripts_are_found(self):
        self.assertGreaterEqual(len(COMMANDS), 27)

    def test_every_script_has_its_own_tests(self):
        for path in EVERY_FILE:
            with self.subTest(path.name):
                self.assertTrue((ROOT / "tests" / path.parent.name / f"test_{path.name}").is_file())

    def test_every_script_explains_itself(self):
        for path in COMMANDS:
            with self.subTest(path.name):
                result = subprocess.run([sys.executable, str(path), "--help"], capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("#!/usr/bin/env python3\n"))
                summary = ast.get_docstring(ast.parse(text)).splitlines()[0]
                self.assertIn(summary, " ".join(result.stdout.decode().split()))

    def test_line_endings_are_saved_the_way_git_expects(self):
        # Otherwise every new copy of the repository says that a file was changed.
        result = subprocess.run(["git", "ls-files", "--eol"], cwd=str(ROOT), capture_output=True) \
            if (ROOT / ".git").exists() and shutil.which("git") else None
        if not result or result.returncode:
            self.skipTest("this isn't a copy made with git")
        self.assertEqual([line for line in result.stdout.decode().splitlines() if line.startswith(("i/crlf", "i/mixed"))], [])

    def test_every_script_is_in_the_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for path in EVERY_FILE:
            with self.subTest(path.name):
                self.assertIn(f"`{path.name}`", readme)

    def test_every_script_parses_as_python_3_8(self):
        for path in [*EVERY_FILE, *(ROOT / "toolkit").glob("*.py"), *(ROOT / "webapp").glob("*.py"), ROOT / "helpful.py"]:
            with self.subTest(path.name):
                ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 8))


if __name__ == "__main__":
    unittest.main()
