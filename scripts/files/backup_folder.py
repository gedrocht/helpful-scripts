#!/usr/bin/env python3
"""Save a folder as a dated zip file. Older backups are kept."""
import argparse
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from files_common import folder_argument, path_argument, run, say


def left_out(path, reason):
    """Say on stderr that something is not in the backup."""
    print(f"not backed up ({reason}): {path}", file=sys.stderr)


def storable(name, others):
    """Return a name that a zip file can hold, which has to be valid Unicode.

    Old files can have names in another encoding. Each byte that doesn't fit becomes a % and its number, such as
    caf%E9.txt, with underscores added if others already has that name.
    """
    new = "".join(f"%{ord(char) & 0xFF:02X}" if "\ud800" <= char <= "\udfff" else char for char in name)
    while new != name and new in others:
        new += "_"
    return new


def add_everything(archive, source):
    """Add source and all it contains to an open zip file."""
    def failed(err):
        # os.walk skips folders that it can't read silently, unless it is told otherwise.
        if not isinstance(err, FileNotFoundError):
            raise err
        left_out(err.filename, "removed during the backup")

    disk = source.stat().st_dev
    stored = {str(source): Path(storable(source.name, ()))}  # the name in the zip file for every folder
    for root, folders, names in os.walk(source, onerror=failed):
        inside = stored.pop(root)
        others = {*folders, *names}
        subfolders = set(folders)  # quicker to search than a list
        # Add the folder itself too, so that empty folders are kept.
        for name in ("", *folders, *names):
            path = Path(root, name)
            new = inside
            if name:
                new = inside / storable(name, others)
                others.add(new.name)
            try:
                if name in subfolders:
                    if path.is_symlink():
                        left_out(path, "link to a folder")
                    stored[str(path)] = new
                    continue
                if not name or path.is_file():
                    archive.write(path, new)
                elif os.path.lexists(path):
                    left_out(path, "broken link or special file")
                    continue
                else:
                    left_out(path, "removed during the backup")
                    continue
            except FileNotFoundError:
                left_out(path, "removed during the backup")
                continue
            if name and new.name != name:
                print(f"stored as {new.name}, because its name isn't valid text: {path}", file=sys.stderr)
    # An unmounted disk leaves an empty folder behind, and then every file on it seems to have been deleted.
    # Only the disk is compared, because on network disks such as sshfs a folder's own number can change by itself.
    if not source.is_dir() or source.stat().st_dev != disk:
        raise FileNotFoundError(f"{source} was removed or unmounted during the backup")


def backup(source, destination, now=None):
    """Zip source into destination, check the result, and return the zip's path.

    Raise OSError if anything can't be read, so that no backup is silently incomplete. Links to folders, broken
    links, special files and files that are deleted in the meantime are left out and listed on stderr.
    """
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination == source or source in destination.parents:
        raise ValueError("the backup location can't be inside the folder being backed up")
    destination.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M%S")
    target = destination / f"{source.name}_{stamp}.zip"
    if target.exists():
        raise ValueError(f"{target} already exists")
    # An unfinished zip never has the final name, so it can't be mistaken for a good backup.
    partial = target.with_suffix(".zip.partial")
    # Only the owner may read it, because the folder can hold files that others may not read. "x" refuses a file that
    # exists, so two backups in the same second can't write to one file.
    file = open(partial, "xb", opener=lambda path, flags: os.open(path, flags, 0o600))
    try:
        with file, zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
            add_everything(archive, source)
        with zipfile.ZipFile(partial) as archive:
            if bad := archive.testzip():
                raise OSError(f"backup check failed on {bad}")
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def save(args):
    """Make the backup and print where it is."""
    try:
        target = backup(args.source, args.destination)
    except (ValueError, OSError, zipfile.BadZipFile) as err:
        sys.exit(f"Backup failed: {err}")
    except KeyboardInterrupt:
        sys.exit("Backup stopped. Nothing was saved.")
    say(f"Saved {target} ({target.stat().st_size:,} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=folder_argument, help="folder to back up")
    parser.add_argument("destination", type=path_argument, help="folder to put the zip file in")
    args = parser.parse_args()
    run(lambda: save(args))


if __name__ == "__main__":
    main()
