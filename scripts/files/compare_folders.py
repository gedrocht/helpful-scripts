#!/usr/bin/env python3
"""Compare two folders, such as a copy with its original, and list what is missing or different. Changes nothing."""
import argparse
import os
import stat
import sys

from files_common import folder_argument, run, say

CLOCK_SLACK = 2  # seconds. FAT disks and zip files store times only that exactly.


def kind(info):
    """Return "folder", "file", "link" or "special file" for the result of lstat."""
    for name, test in (("folder", stat.S_ISDIR), ("file", stat.S_ISREG), ("link", stat.S_ISLNK)):
        if test(info.st_mode):
            return name
    return "special file"


def entries(folder):
    """Return {name: what lstat says} for a folder."""
    with os.scandir(folder) as found:
        # Not entry.stat(), which has no inode number on Windows.
        return {entry.name: os.lstat(entry.path) for entry in found}


def same_contents(first, second):
    """Tell whether two files hold the same bytes. Stops reading at the first difference."""
    with open(first, "rb") as one, open(second, "rb") as other:
        while True:
            left, right = one.read(1 << 20), other.read(1 << 20)
            if left != right:
                return False
            if not left:
                return True


def difference(first, second, infos, quick):
    """Return why two things with the same name aren't the same, or None if they are."""
    kinds = [kind(info) for info in infos]
    if kinds[0] != kinds[1]:
        return f"{kinds[0]} in the first folder, {kinds[1]} in the second"
    if kinds[0] == "link":
        return None if os.readlink(first) == os.readlink(second) else "the links lead to different places"
    if kinds[0] != "file" or os.path.samestat(*infos):
        return None  # special files have no contents to compare
    if infos[0].st_size != infos[1].st_size:
        return f"{infos[0].st_size:,} and {infos[1].st_size:,} bytes"
    if quick and abs(infos[0].st_mtime - infos[1].st_mtime) <= CLOCK_SLACK:
        return None
    return None if same_contents(first, second) else "same size, different contents"


def compare(first, second, quick=False):
    """Yield (what, path inside the folders, reason) for everything in either folder.

    what is "same", "different", "first" or "second" for something that only that folder has, or "error". A folder
    that only one side has is listed once, without what is in it.
    """
    todo = [""]
    while todo:
        inside = todo.pop()
        try:
            left, right = entries(os.path.join(first, inside)), entries(os.path.join(second, inside))
        except OSError as err:
            yield "error", inside or ".", err
            continue
        deeper = []
        for name in sorted({*left, *right}):
            path = os.path.join(inside, name)
            if name not in left or name not in right:
                here = left.get(name) or right.get(name)
                yield "first" if name in left else "second", path + (os.sep if kind(here) == "folder" else ""), None
                continue
            infos = left[name], right[name]
            if kind(infos[0]) == kind(infos[1]) == "folder":
                deeper.append(path)
                continue
            try:
                reason = difference(os.path.join(first, path), os.path.join(second, path), infos, quick)
            except OSError as err:
                yield "error", path, err
                continue
            yield "different" if reason else "same", path, reason
        todo += reversed(deeper)  # so that they come out in order


def show(args):
    """Print every difference and a summary. Exit with 1 if the folders aren't the same."""
    if os.path.samefile(args.first, args.second):
        sys.exit("Error: these are the same folder")
    counts = dict.fromkeys(("same", "different", "first", "second", "error"), 0)
    labels = {"first": "only in the first ", "second": "only in the second", "different": "different         "}
    for what, path, reason in compare(args.first, args.second, args.quick):
        counts[what] += 1
        if what == "error":
            print(f"could not compare {path}: {reason}", file=sys.stderr)
        elif what != "same":
            say(f"{labels[what]}  {path}" + (f"  ({reason})" if reason else ""))
    say(f"{counts['same']} the same, {counts['different']} different, {counts['first']} only in {args.first}, "
        f"{counts['second']} only in {args.second}.")
    if sum(counts.values()) > counts["same"]:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=folder_argument, help="the first folder, such as the original")
    parser.add_argument("second", type=folder_argument, help="the folder to compare it with, such as the copy")
    parser.add_argument("--quick", action="store_true",
                        help="don't read files that have the same size and date in both folders")
    args = parser.parse_args()
    run(lambda: show(args))


if __name__ == "__main__":
    main()
