#!/usr/bin/env python3
"""Rename many files with find and replace. Shows a preview unless --apply is given."""
import argparse
import os
import re
import sys
from pathlib import Path

from files_common import carry_out, folder_argument, name_length, name_limit, run, say


def plan_renames(folder, find, replace, regex=False):
    """Return (old, new) paths. Raise ValueError if any rename would be unsafe."""
    pattern = re.compile(find if regex else re.escape(find))
    # A function is used as it is. As a string, backslashes in it would have a special meaning.
    replacement = replace if regex else (lambda _match: replace)
    plan = []
    entries = sorted(Path(folder).iterdir())
    existing = {p.name for p in entries}
    longest = name_limit(folder)
    # Hidden files are left alone, because programs look for their settings under those exact names.
    for old in (p for p in entries if p.is_file() and not p.name.startswith(".")):
        new_name = pattern.sub(replacement, old.name)
        if new_name == old.name:
            continue
        if new_name in ("", ".", "..") or "/" in new_name or "\\" in new_name:
            raise ValueError(f"{old.name!r} would get an invalid name: {new_name!r}")
        if new_name.startswith("."):
            raise ValueError(f"{old.name!r} would become a hidden file: {new_name!r}")
        if name_length(new_name) > longest:
            raise ValueError(f"the new name for {old.name!r} is too long ({name_length(new_name)}, at most {longest})")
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


def rename(args):
    """Show the new names, and rename the files if --apply is given."""
    try:
        plan = plan_renames(args.folder, args.find, args.replace, args.regex)
    except (OSError, ValueError, re.error, IndexError) as err:
        sys.exit(f"Nothing renamed: {err}")
    except KeyboardInterrupt:
        sys.exit("Stopped. Nothing renamed.")
    carry_out(plan, Path.rename if args.apply else lambda old, new: None, "renaming" if args.apply else "listing")
    say(f"{len(plan)} file(s) renamed." if args.apply
        else f"Preview only: {len(plan)} file(s) would be renamed. Add --apply to do it.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=folder_argument)
    parser.add_argument("find", help="text to look for in each file name")
    parser.add_argument("replace", help="text to put in its place")
    parser.add_argument("--regex", action="store_true", help="treat FIND as a regular expression")
    parser.add_argument("--apply", action="store_true", help="rename the files")
    args = parser.parse_args()
    if not args.find:
        parser.error("FIND can't be empty")
    run(lambda: rename(args))


if __name__ == "__main__":
    main()
