#!/usr/bin/env python3
"""List files with identical contents. Never deletes anything."""
import argparse
import hashlib
import os
import sys
from collections import defaultdict
from pathlib import Path

from files_common import folder_argument, run, say, size_argument


def file_hash(path):
    """Return the SHA-256 of a file, read in pieces so that big files don't fill the memory."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(folder, min_size=1):
    """Return groups (lists of paths) of identical files, most wasted space first.

    Leaves out links and files under min_size bytes. Unreadable files are skipped and listed on stderr.
    """
    by_size = defaultdict(list)
    seen = set()

    def skipped_folder(err):
        print(f"skipped {err.filename}: {err}", file=sys.stderr)

    for root, _, names in os.walk(folder, onerror=skipped_folder):
        for name in names:
            path = Path(root, name)
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                info = path.stat()
            except OSError as err:
                print(f"skipped {path}: {err}", file=sys.stderr)
                continue
            # Hard links are one file under several names, so they waste no space.
            if info.st_size >= min_size and (info.st_dev, info.st_ino) not in seen:
                seen.add((info.st_dev, info.st_ino))
                by_size[info.st_size].append(path)

    # Only files of the same size can be identical, so read just those.
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = defaultdict(list)
        for path in paths:
            try:
                by_hash[file_hash(path)].append(path)
            except OSError as err:
                print(f"skipped {path}: {err}", file=sys.stderr)
        groups += [(size * (len(g) - 1), sorted(g)) for g in by_hash.values() if len(g) > 1]
    groups.sort(key=lambda item: (-item[0], item[1]))
    return [group for _, group in groups]


def show(folder, min_size):
    """Print every group of identical files."""
    groups = find_duplicates(folder, min_size)
    for group in groups:
        say(f"{len(group)} copies, {group[0].stat().st_size:,} bytes each:")
        for path in group:
            say(f"  {path}")
    say(f"{len(groups)} set(s) of duplicates found.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=folder_argument)
    parser.add_argument("--min-size", type=size_argument, default=1, metavar="BYTES",
                        help="ignore files smaller than this (default: 1)")
    args = parser.parse_args()
    run(lambda: show(args.folder, args.min_size))


if __name__ == "__main__":
    main()
