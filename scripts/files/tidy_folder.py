#!/usr/bin/env python3
"""Sort loose files into subfolders by type. Shows a preview unless --apply is given."""
import argparse
import os
import sys
from pathlib import Path

from files_common import carry_out, folder_argument, name_length, name_limit, run, say

# Subfolder names and the extensions that go in them. Edit this to sort differently.
CATEGORIES = {
    "Images": "jpg jpeg png gif webp heic svg bmp tif tiff",
    "Documents": "pdf doc docx odt rtf txt md epub",
    "Spreadsheets": "xls xlsx csv tsv ods",
    "Presentations": "ppt pptx odp",
    "Audio": "mp3 wav flac m4a ogg opus aac wma",
    "Video": "mp4 m4v mov mkv avi webm wmv mpg mpeg",
    "Archives": "zip tar gz bz2 xz 7z rar",
    "Installers": "exe msi dmg pkg deb rpm appimage",
}
EXTENSIONS = {ext: name for name, exts in CATEGORIES.items() for ext in exts.split()}

# Unfinished downloads, which break if moved, and files that Windows keeps in place.
LEAVE_ALONE = (".crdownload", ".part", ".partial", ".download", ".opdownload", "desktop.ini", "thumbs.db")


def numbered(name, number, longest):
    """Return a name such as "photo (1).jpg", with its end cut off if it would be longer than the system allows."""
    stem, suffix = Path(name).stem, Path(name).suffix
    while stem and name_length(f"{stem} ({number}){suffix}") > longest:
        stem = stem[:-1]
    return f"{stem} ({number}){suffix}"


def plan_moves(folder):
    """Return (source, destination) pairs that never overwrite an existing file.

    Raise ValueError if a file has the name of a subfolder that is needed.
    """
    folder = Path(folder)
    taken, plan = set(), []
    longest = name_limit(folder)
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
            target = folder / category / numbered(source.name, number, longest)
            number += 1
        taken.add(str(target).casefold())
        plan.append((source, target))
    return plan


def move(source, target):
    """Move one file, and make its folder first if needed."""
    target.parent.mkdir(exist_ok=True)
    source.rename(target)


def tidy(args):
    """Show where the files go, and move them if --apply is given."""
    try:
        plan = plan_moves(args.folder)
    except (ValueError, OSError) as err:
        sys.exit(f"Nothing moved: {err}")
    except KeyboardInterrupt:
        sys.exit("Stopped. Nothing moved.")
    carry_out(plan, move if args.apply else lambda source, target: None, "moving" if args.apply else "listing")
    say(f"{len(plan)} file(s) moved." if args.apply
        else f"Preview only: {len(plan)} file(s) would be moved. Add --apply to do it.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=folder_argument)
    parser.add_argument("--apply", action="store_true", help="move the files")
    args = parser.parse_args()
    # "$FOLDER/" is the whole disk if FOLDER isn't set, and loose files there, such as a swap file, have to stay.
    if args.folder.resolve() == Path(args.folder.resolve().anchor):
        parser.error("won't tidy the top folder of a disk, because the system may need files there")
    run(lambda: tidy(args))


if __name__ == "__main__":
    main()
