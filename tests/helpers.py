"""What the tests for all scripts share."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
# Each script finds its shared code in its own folder, so the tests that import scripts need those folders too.
for folder in SCRIPTS.iterdir():
    if folder.is_dir():
        sys.path.insert(0, str(folder))


def can_make_symlinks():
    """Windows allows them only for administrators or in developer mode."""
    with tempfile.TemporaryDirectory() as folder:
        try:
            Path(folder, "link").symlink_to("missing")
        except OSError:
            return False
    return True


needs_symlinks = unittest.skipUnless(can_make_symlinks(), "this account can't make symbolic links")
# An administrator on Unix can read everything, so nothing can be locked.
needs_locks = unittest.skipIf(os.name == "posix" and os.geteuid() == 0, "root can read locked files")


def lock(path):
    """Make a file or folder unreadable, and return a function that undoes it."""
    if os.name == "nt":
        def access(*change):
            subprocess.run(["icacls", str(path), *change], check=True, stdout=subprocess.DEVNULL)
        access("/deny", "*S-1-1-0:(RD)")  # Everyone, read data or list folder
        return lambda: access("/remove:d", "*S-1-1-0")
    mode = path.stat().st_mode
    path.chmod(0)
    return lambda: path.chmod(mode)


class ScriptTest(unittest.TestCase):
    """Gives every test an empty folder and a way to run scripts in it."""

    category = None  # subfolder of scripts/

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Resolved, because macOS puts temporary folders behind a link and Windows shortens their names.
        self.dir = Path(temp.name).resolve() / "work"
        self.dir.mkdir()

    def run_script(self, script, *args, ok=True, **options):
        """Run a script. Fail if it crashes, or if its success isn't what ok says. Return all it printed."""
        result = subprocess.run([sys.executable, str(SCRIPTS / self.category / script), *map(str, args)],
                                cwd=str(self.dir), stdin=subprocess.DEVNULL, capture_output=True, **options)
        text = (result.stdout + result.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
        self.assertEqual(result.returncode == 0, ok, text)
        self.assertNotIn("Traceback", text)
        return text

    def names(self):
        return sorted(p.relative_to(self.dir).as_posix() for p in self.dir.rglob("*") if p.is_file())

    def make(self, files):
        """Create files from a dictionary of names and contents."""
        for name, text in files.items():
            path = self.dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
