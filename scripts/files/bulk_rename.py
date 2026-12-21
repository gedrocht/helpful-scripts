#!/usr/bin/env python3
"""Rename many files with find and replace. Shows a preview unless --apply is given."""
import argparse
import os
import re
import sys
from pathlib import Path


def plan_renames(folder, find, replace, regex=False):
    """Return (old, new) paths. Raise ValueError if any rename would be unsafe."""
    pattern = re.compile(find if regex else re.escape(find))
    # A function is used as it is. As a string, backslashes in it would have a special meaning.
    replacement = replace if regex else (lambda _match: replace)
    plan = []
    entries = sorted(Path(folder).iterdir())
    existing = {p.name for p in entries}
    for old in (p for p in entries if p.is_file()):
        new_name = pattern.sub(replacement, old.name)
        if new_name == old.name:
            continue
        if new_name in ("", ".", "..") or "/" in new_name or "\\" in new_name:
            raise ValueError(f"{old.name!r} would get an invalid name: {new_name!r}")
        plan.append((old, old.with_name(new_name)))

    seen = {}
    for old, new in plan:
        # Compare without case, because Windows and macOS usually ignore it.
        key = new.name.casefold()
        if key in seen:
            raise ValueError(f"{seen[key].name!r} and {old.name!r} would both become {new.name!r}")
        seen[key] = old
        # Where case is ignored, "a" also exists as "A". Only then may the new name exist.
        only_case_differs = key == old.name.casefold() and new.name not in existing
        # lexists also sees broken links, which exists() calls missing.
        if os.path.lexists(new) and not only_case_differs:
            raise ValueError(f"{new.name!r} already exists")
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("find", help="text to look for in each file name")
    parser.add_argument("replace", help="text to put in its place")
    parser.add_argument("--regex", action="store_true", help="treat FIND as a regular expression")
    parser.add_argument("--apply", action="store_true", help="rename the files")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")  # don't crash on unusual file names
    if not args.folder.is_dir():
        parser.error(f"not a folder: {args.folder}")
    if not args.find:
        parser.error("FIND can't be empty")
    try:
        plan = plan_renames(args.folder, args.find, args.replace, args.regex)
    except (ValueError, re.error, IndexError) as err:
        sys.exit(f"Nothing renamed: {err}")
    for done, (old, new) in enumerate(plan):
        print(f"{old.name} -> {new.name}")
        if args.apply:
            try:
                old.rename(new)
            except OSError as err:
                sys.exit(f"Stopped after renaming {done} of {len(plan)} file(s): {err}")
    print(f"{len(plan)} file(s) renamed." if args.apply
          else f"Preview only: {len(plan)} file(s) would be renamed. Add --apply to do it.")


if __name__ == "__main__":
    main()
