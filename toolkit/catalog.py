"""Finds the scripts and starts them.

Everything is read from the files themselves, so a new script shows up without changes here.
"""
import ast
import difflib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Problem(Exception):
    """Something worth explaining to the user in one line."""


class Script:
    """One script, with what its file says about it."""

    def __init__(self, path):
        """Read the file, but don't run it. That way a script that lacks a package is listed too."""
        self.path = path
        self.name, self.category = path.stem, path.parent.name
        text = path.read_text(encoding="utf-8")
        self.summary = ast.get_docstring(ast.parse(text)).splitlines()[0]
        self.previews = '"--apply"' in text  # changes nothing without it
        self.page = ROOT / "docs" / self.category / f"{self.name}.md"


def scripts():
    """Return every script, sorted by category and name."""
    return [Script(path) for path in sorted((ROOT / "scripts").glob("*/*.py")) if not path.stem.endswith("_common")]


def categories():
    """Return the names of the folders that hold scripts."""
    return sorted({path.parent.name for path in (ROOT / "scripts").glob("*/*.py")})


def find(name):
    """Return the script with this name. Raise Problem if there is none, with names that look like it.

    Dashes, capitals and .py don't matter, so compress-video and compress_video.py are the same script.
    """
    plain = Path(name).name.lower().replace("-", "_")
    plain = plain[:-3] if plain.endswith(".py") else plain
    known = {script.name: script for script in scripts()}
    if plain in known:
        return known[plain]
    close = difflib.get_close_matches(plain, known, n=3) or [other for other in known if plain and plain in other][:3]
    raise Problem(f"there is no script or command called {name}. "
                  + (f"Did you mean {' or '.join(close)}?" if close else '"helpful list" shows them all'))


def search(words):
    """Return the scripts whose name or summary has all the words, or else those whose page has them."""
    words = [word.lower() for word in " ".join(words).split()]
    everything = scripts()

    def matching(text_of):
        return [script for script in everything if all(word in text_of(script).lower() for word in words)]

    return (matching(lambda script: f"{script.category} {script.name} {script.summary}")
            or matching(lambda script: script.page.read_text(encoding="utf-8")))


def start(path, arguments):
    """Run a program in place of this one, and end with its exit code. Doesn't return."""
    command = [sys.executable, str(path), *arguments]
    if os.name == "posix":
        # The script takes over this process, so that signals such as Ctrl+C and kill reach it directly.
        os.execv(sys.executable, command)
    try:
        sys.exit(subprocess.call(command))
    except KeyboardInterrupt:
        sys.exit(1)  # the script got the Ctrl+C too, and has explained itself
