#!/usr/bin/env python3
"""Delete old backups made by backup_folder.py, keeping some of each age. Shows a preview unless --apply is given."""
import argparse
import re
import sys
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from files_common import folder_argument, run, say

# Only names that backup_folder.py writes, so that no other zip file is ever deleted.
BACKUP_NAME = re.compile(r"(.+)_(\d{4}-\d\d-\d\d_\d{6})\.zip", re.S)
AGES = {"daily": "%Y-%m-%d", "weekly": "%G-%V", "monthly": "%Y-%m"}  # %G-%V is the year and week number


def find_backups(folder):
    """Return {backed up folder's name: [(time, path), ...]} with the newest backup first."""
    backups = {}
    for path in Path(folder).iterdir():
        match = BACKUP_NAME.fullmatch(path.name)
        if not match or path.is_symlink() or not path.is_file():
            continue
        try:
            when = datetime.strptime(match[2], "%Y-%m-%d_%H%M%S")
        except ValueError:
            continue  # looks like a date, but isn't one
        backups.setdefault(match[1], []).append((when, path))
    return {name: sorted(found, reverse=True) for name, found in sorted(backups.items())}


def choose_kept(backups, latest, **amounts):
    """Return {path: reason} for the backups to keep, from a list with the newest first.

    amounts says how many days, weeks and months to keep one backup for, by the names in AGES. Only days,
    weeks and months that have a backup count, so a long break doesn't use them up.
    """
    kept = {path: "latest" for _, path in backups[:latest]}
    for age, amount in amounts.items():
        periods = []
        for when, path in backups:
            period = when.strftime(AGES[age])
            if period not in periods:
                if len(periods) == amount:
                    break
                periods.append(period)
                kept.setdefault(path, age)
    return kept


def is_whole(path):
    """Tell whether a zip file can be opened. One that was cut off while copying can't."""
    try:
        with zipfile.ZipFile(path) as archive:
            return bool(archive.namelist())
    except (OSError, zipfile.BadZipFile):
        return False


def count(text):
    """Parse a whole number from 0, for argparse."""
    value = int(text)
    if value < 0:
        raise ValueError
    return value


def prune(args):
    """Show which backups stay and which go, and delete those if --apply is given. Exit with 1 if one can't be."""
    backups = find_backups(args.folder)
    if args.name is not None:
        backups = {name: found for name, found in backups.items() if name == args.name}
    if not backups:
        sys.exit(f"No backups made by backup_folder.py found in {args.folder}")

    deleted = freed = 0
    failed = False
    # A day of slack, because the computer that made a backup may be in another time zone.
    limit = datetime.now() + timedelta(days=1)
    try:
        for name, found in backups.items():
            broken = {path for _, path in found if not is_whole(path)}
            future = {path for when, path in found if when > limit}
            # Damaged backups and those with a wrong date must not take the place of good ones.
            good = [(when, path) for when, path in found if path not in broken | future]
            kept = choose_kept(good, args.latest, daily=args.daily, weekly=args.weekly, monthly=args.monthly)
            kept.update(dict.fromkeys(future, "dated in the future, so check it yourself"))
            say(f"{name}: {len(found)} backup(s)")
            for _, path in found:
                if path in broken:
                    say(f"  CAN'T OPEN {path.name} (left alone, look at it yourself)")
                    failed = True
                    continue
                if path in kept:
                    say(f"  keep    {path.name} ({kept[path]})")
                    continue
                try:
                    size = path.stat().st_size
                    if args.apply:
                        path.unlink()
                except OSError as err:
                    print(f"  could not delete {path.name}: {err}", file=sys.stderr)
                    failed = True
                    continue
                deleted += 1
                freed += size
                say(f"  delete  {path.name}")
        say(f"{deleted} backup(s) deleted, {freed / 1e6:,.1f} MB freed." if args.apply else
            f"Preview only: {deleted} backup(s) would be deleted, {freed / 1e6:,.1f} MB. Add --apply to do it.")
    except KeyboardInterrupt:
        sys.exit(f"Stopped. {deleted if args.apply else 0} backup(s) deleted.")
    if failed:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=folder_argument, help="folder with the zip files")
    parser.add_argument("--latest", type=count, default=3, help="always keep this many of the newest (default: 3)")
    parser.add_argument("--daily", type=count, default=7, help="days to keep one backup for (default: 7)")
    parser.add_argument("--weekly", type=count, default=4, help="weeks to keep one backup for (default: 4)")
    parser.add_argument("--monthly", type=count, default=12, help="months to keep one backup for (default: 12)")
    parser.add_argument("--name", help="only backups of the folder with this name")
    parser.add_argument("--apply", action="store_true", help="delete the files")
    args = parser.parse_args()
    if args.latest < 1:
        parser.error("--latest must be at least 1, so that a backup is always left")
    run(lambda: prune(args), stopped="Stopped. Nothing deleted.")


if __name__ == "__main__":
    main()
