#!/usr/bin/env python3
"""Save a folder as a dated zip file. Older backups are kept."""
import argparse
import os
import zipfile
from datetime import datetime
from pathlib import Path


def backup(source, destination, now=None):
    """Zip source into destination, check the result, and return the zip's path."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination == source or source in destination.parents:
        raise ValueError("the backup location can't be inside the folder being backed up")
    destination.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M%S")
    target = destination / f"{source.name}_{stamp}.zip"
    if target.exists():
        raise ValueError(f"{target} already exists")
    partial = target.with_suffix(".zip.partial")
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
            for root, _, names in os.walk(source):
                archive.write(root, Path(root).relative_to(source.parent))
                for name in names:
                    path = Path(root, name)
                    if path.is_file():
                        archive.write(path, path.relative_to(source.parent))
        with zipfile.ZipFile(partial) as archive:
            if bad := archive.testzip():
                raise OSError(f"backup check failed on {bad}")
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="folder to back up")
    parser.add_argument("destination", type=Path, help="folder to put the zip file in")
    args = parser.parse_args()
    if not args.source.is_dir():
        parser.error(f"not a folder: {args.source}")
    try:
        target = backup(args.source, args.destination)
    except (ValueError, OSError) as err:
        parser.exit(1, f"Backup failed: {err}\n")
    print(f"Saved {target} ({target.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
