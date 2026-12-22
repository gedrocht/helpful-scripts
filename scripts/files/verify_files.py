#!/usr/bin/env python3
"""Notice files that get damaged or disappear over the years, by comparing them with a list from the last check."""
import argparse
import json
import os
import stat
import sys
from pathlib import Path, PurePosixPath

from files_common import folder_argument, run, say
from find_duplicates import file_hash

LIST = ".file-checks.json"
HOW_TO_START_AGAIN = "Delete it to start again with a new list"


def read_list(path):
    """Return {path inside the folder: [size, time, hash]}, or None if there is no list. Exit if it is damaged."""
    try:
        files = json.loads(path.read_text(encoding="utf-8"))["files"]
        if all(len(entry) == 3 for entry in files.values()):
            return files
    except FileNotFoundError:
        return None
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        pass
    sys.exit(f"Error: {path} is damaged. {HOW_TO_START_AGAIN}")


def write_list(path, files):
    """Save the list. The old one stays until the new one is complete."""
    partial = path.with_name(f"{path.name}.partial-{os.getpid()}")
    try:
        # Only the owner may read it, because it names every file, also in folders that others can't open.
        with open(partial, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
            # Names that aren't valid Unicode are fine here, because JSON writes them as numbers.
            json.dump({"about": "Made by verify_files.py", "files": files}, file, indent=0)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def find_files(folder, failed):
    """Yield the path inside the folder of every file, without links. Call failed(path, error) for locked folders."""
    def locked(err):
        failed(Path(err.filename).relative_to(folder).as_posix(), err)

    for root, folders, names in os.walk(folder, onerror=locked):
        folders.sort()
        for name in sorted(names):
            path = Path(root, name)
            inside = path.relative_to(folder).as_posix()
            if inside != LIST and not inside.startswith(f"{LIST}.partial-") and not os.path.islink(path):
                yield inside


def state(path):
    """Return [size, time] of a file. Damage changes neither, but saving a file changes at least the time."""
    info = path.stat()
    return [info.st_size, info.st_mtime_ns]


def compare(folder, old, failed):
    """Check every file. Return the new list, and the paths that are good, new, changed or damaged.

    Files that can't be read keep what the old list says about them.
    """
    files, groups = {}, {"good": [], "new": [], "changed": [], "damaged": []}
    for inside in find_files(folder, failed):
        path = folder / inside
        known = old.get(inside)
        try:
            # Not is_file, which either stops the check or says no for a file in a folder that can't be entered.
            if not stat.S_ISREG(path.stat().st_mode):
                continue  # a special file, such as a socket
            before = state(path)
            digest = file_hash(path)
            busy = state(path) != before
        except FileNotFoundError:
            continue  # deleted in the meantime
        except OSError as err:
            failed(inside, err)
            continue
        if busy:
            print(f"skipped, because it is being changed right now: {inside}", file=sys.stderr)
            if known:
                files[inside] = known
            continue
        files[inside] = [*before, digest]
        if not known:
            groups["new"].append(inside)
        elif known[2] != digest:
            # The date says whether somebody saved the file since. If not, nothing should have changed.
            groups["damaged" if known[1] == before[1] else "changed"].append(inside)
        else:
            groups["good"].append(inside)
    return files, groups


def verify(args):
    """Check a folder and update its list. Exit with 1 if a file is damaged, missing or can't be read."""
    target = args.folder / LIST
    old = read_list(target)
    # Now, because reading every file can take hours, and all of that is lost if the list can't be saved.
    write_list(target.with_name(f"{LIST}.partial-test"), {})
    target.with_name(f"{LIST}.partial-test").unlink(missing_ok=True)  # another check can run at the same time
    unreadable = []

    def failed(inside, err):
        unreadable.append(inside)
        print(f"can't read {inside}: {err.strerror or err}", file=sys.stderr)

    files, groups = compare(args.folder, old or {}, failed)
    if not files and not old:
        sys.exit(f"Error: there are no files to check in {args.folder}. Is the disk mounted?" if not unreadable else 1)
    # What is inside a locked folder isn't missing, only out of sight.
    locked = set(unreadable)
    hidden = [inside for inside in (old or {}) if inside not in files
              and (inside in locked or any(str(parent) in locked for parent in PurePosixPath(inside).parents))]
    files.update((inside, old[inside]) for inside in hidden)
    missing = [inside for inside in (old or {}) if inside not in files and not os.path.islink(args.folder / inside)]

    for inside in groups["changed"]:
        say(f"changed  {inside}")
    for inside in groups["damaged"]:
        say(f"DAMAGED  {inside}")
    for inside in missing:
        say(f"MISSING  {inside}")
    if not args.accept:
        # They stay in the list, so that every later check reports them too until somebody has looked.
        files.update((inside, old[inside]) for inside in [*groups["damaged"], *missing])
    write_list(target, files)

    if old is None:
        say(f"{len(files)} file(s) noted in {target}. Run this again later to check them.")
    else:
        say(f"{len(groups['good'])} good, {len(groups['new'])} new, {len(groups['changed'])} changed, "
            f"{len(groups['damaged'])} damaged, {len(missing)} missing.")
    if args.accept:
        say("The list now matches the folder.")
    elif groups["damaged"] or missing:
        say("Get damaged and missing files back from a backup. If this is how it should be, add --accept.")
    if unreadable or not args.accept and (groups["damaged"] or missing):
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=folder_argument, help="folder to check, with everything in it")
    parser.add_argument("--accept", action="store_true",
                        help="take damaged and missing files as they are now, and stop reporting them")
    args = parser.parse_args()
    run(lambda: verify(args), stopped="Stopped. The list from the last check is unchanged.")


if __name__ == "__main__":
    main()
