#!/usr/bin/env python3
"""Sort loose files into subfolders by type. Shows a preview unless --apply is given."""
import argparse
import os
import sys
from pathlib import Path

# Subfolder names and the extensions that go in them. Edit this to sort differently.
CATEGORIES = {
    "Images": "jpg jpeg png gif webp heic svg bmp tiff",
    "Documents": "pdf doc docx odt rtf txt md epub",
    "Spreadsheets": "xls xlsx csv tsv ods",
    "Presentations": "ppt pptx odp key",
    "Audio": "mp3 wav flac m4a ogg aac",
    "Video": "mp4 mov mkv avi webm",
    "Archives": "zip tar gz bz2 xz 7z rar",
    "Installers": "exe msi dmg pkg deb rpm appimage",
}
EXTENSIONS = {ext: name for name, exts in CATEGORIES.items() for ext in exts.split()}

# Unfinished downloads, which break if moved, and files that Windows keeps in place.
LEAVE_ALONE = (".crdownload", ".part", ".partial", ".download", ".opdownload", "desktop.ini", "thumbs.db")


def plan_moves(folder):
    """Return (source, destination) pairs that never overwrite an existing file.

    Raise ValueError if a file has the name of a subfolder that is needed.
    """
    folder = Path(folder)
    taken, plan = set(), []
    for source in sorted(folder.iterdir()):
        if source.is_symlink() or not source.is_file() or source.name.startswith("."):
            continue
        if source.name.lower().endswith(LEAVE_ALONE):
            continue
        category = EXTENSIONS.get(source.suffix.lower().lstrip("."), "Other")
        target = folder / category / source.name
        if os.path.lexists(target.parent) and not target.parent.is_dir():
            raise ValueError(f"a file is named {category!r}, which is needed as a folder. Rename it first")
        number = 1
        # "taken" holds names planned in this run, without case because Windows and macOS usually ignore it.
        while os.path.lexists(target) or str(target).casefold() in taken:
            target = folder / category / f"{source.stem} ({number}){source.suffix}"
            number += 1
        taken.add(str(target).casefold())
        plan.append((source, target))
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--apply", action="store_true", help="move the files")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")  # don't crash on unusual file names
    if not args.folder.is_dir():
        parser.error(f"not a folder: {args.folder}")
    try:
        plan = plan_moves(args.folder)
    except (ValueError, OSError) as err:
        sys.exit(f"Nothing moved: {err}")
    for done, (source, target) in enumerate(plan):
        print(f"{source.name} -> {target.relative_to(args.folder)}")
        if args.apply:
            try:
                target.parent.mkdir(exist_ok=True)
                source.rename(target)
            except OSError as err:
                sys.exit(f"Stopped after moving {done} of {len(plan)} file(s): {err}")
    print(f"{len(plan)} file(s) moved." if args.apply
          else f"Preview only: {len(plan)} file(s) would be moved. Add --apply to do it.")


if __name__ == "__main__":
    main()
