"""Checks the files of a release, the coverage badge, and that GitHub's settings fit the repository."""
import hashlib
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from tests.helpers import ROOT

from toolkit import VERSION


def load(name):
    spec = importlib.util.spec_from_file_location(f"website_{name}", ROOT / "website" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def has_git():
    """Tell whether Git can list the files. It can't in a copy without the .git folder, such as a release."""
    try:
        return subprocess.run(["git", "ls-files"], cwd=str(ROOT), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


@unittest.skipUnless(has_git(), "needs Git")
class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def test_a_release_works_by_itself(self):
        release = load("release")
        archive, *_ = made = release.pack(self.dir / "one")
        self.assertEqual([path.name for path in made], [
            f"helpful-scripts-{VERSION}.zip", "helpful-scripts-openapi.json", "helpful-scripts-postman.json", "SHA256SUMS"])
        self.assertEqual(archive.read_bytes(), release.pack(self.dir / "two")[0].read_bytes())
        for line in made[-1].read_text().splitlines():
            checksum, name = line.split("  ")
            self.assertEqual(hashlib.sha256((self.dir / "one" / name).read_bytes()).hexdigest(), checksum)
        with zipfile.ZipFile(str(archive)) as packed:
            names = packed.namelist()
            packed.extractall(str(self.dir / "out"))
        folder = self.dir / "out" / f"helpful-scripts-{VERSION}"
        self.assertEqual({name.split("/")[1] for name in names},
                         {"README.md", "docs", "helpful.cmd", "helpful.py", "scripts", "toolkit", "webapp"})
        for command in (["helpful.py", "--version"], ["webapp/server.py", "--help"], ["scripts/video/trim_video.py", "--help"]):
            result = subprocess.run([sys.executable, str(folder / command[0]), command[1]], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            self.assertEqual(result.returncode, 0, result.stdout)


class BadgeTest(unittest.TestCase):
    def test_badge(self):
        badge = load("badge")
        text = badge.badge("a < b", 97)
        self.assertEqual(ElementTree.fromstring(text).get("aria-label"), "a < b: 97%")
        self.assertEqual(len({badge.color(percent) for percent in (100, 90, 89, 75, 74, 0)}), 3)


class GitHubTest(unittest.TestCase):
    def test_every_kind_of_script_has_a_label_and_a_place_in_the_notes(self):
        labels = (ROOT / ".github" / "labeler.yml").read_text(encoding="utf-8")
        notes = (ROOT / ".github" / "release.yml").read_text(encoding="utf-8")
        for folder in (ROOT / "scripts").iterdir():
            if folder.is_dir() and folder.name != "__pycache__":
                self.assertIn(f'"scripts/{folder.name}/**"', labels)
                self.assertRegex(notes, rf"labels: \[.*\b{folder.name}\b")
        for pattern in re.findall(r'file: "(.+?)/\*\*"', labels):
            self.assertTrue((ROOT / pattern).is_dir(), pattern)

    def test_the_required_checks_keep_their_names(self):
        # main accepts a pull request only with these. Renaming one would block every merge.
        text = (ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
        for name in ("ubuntu-20-04", "ubuntu-latest", "other-systems"):
            self.assertRegex(text, rf"(?m)^  {name}:$")
        self.assertIn("windows-latest", text)


if __name__ == "__main__":
    unittest.main()
