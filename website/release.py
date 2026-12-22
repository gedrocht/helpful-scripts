#!/usr/bin/env python3
"""Pack the scripts, the helpful command, the web app and the documentation into one .zip file for a release."""
import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from toolkit import VERSION

# What nobody needs for running the scripts.
LEFT_OUT = ("tests/", "website/", ".github/", ".git", "CLAUDE.md", "pyproject.toml", "requirements-dev.txt")


def contents():
    """Return the files that belong into a release, as Git knows them: no results, passwords or other leftovers."""
    listed = subprocess.run(["git", "ls-files", "-z", "--stage"], cwd=str(ROOT), stdout=subprocess.PIPE, check=True)
    files = []
    for line in listed.stdout.decode("utf-8").split("\0"):
        about, _, name = line.partition("\t")
        if name and not name.startswith(LEFT_OUT):
            files.append((name, about.startswith("100755")))
    return files


def pack(output):
    """Write the .zip file, the two descriptions of the API and a list of checksums. Return their paths."""
    output.mkdir(parents=True, exist_ok=True)
    folder = f"helpful-scripts-{VERSION}"
    made = [output / f"{folder}.zip"]
    with zipfile.ZipFile(str(made[0]), "w", zipfile.ZIP_DEFLATED) as archive:
        for name, runs in contents():
            # The same date for all, so that packing the same files twice gives the same .zip file.
            entry = zipfile.ZipInfo(f"{folder}/{name}", (2020, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.create_system = 3  # Linux, which is where the next line means something
            entry.external_attr = (0o100755 if runs else 0o100644) << 16
            archive.writestr(entry, (ROOT / name).read_bytes())
    for name in ("openapi.json", "postman.json"):
        made.append(output / f"helpful-scripts-{name}")
        shutil.copyfile(str(ROOT / "docs" / "api" / name), str(made[-1]))
    sums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in made)
    made.append(output / "SHA256SUMS")
    made[-1].write_bytes(sums.encode())
    return made


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "dist", help="folder for the files (default: dist)")
    pack(parser.parse_args().output)
    print(f"version={VERSION}")  # in the form that GitHub's workflows read


if __name__ == "__main__":
    main()
