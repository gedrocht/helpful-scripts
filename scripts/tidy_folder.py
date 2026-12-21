#!/usr/bin/env python3
"""Sort loose files into subfolders by type. Shows a preview unless --apply is given."""
import argparse
from pathlib import Path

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


def plan_moves(folder):
    """Return (source, destination) pairs that never overwrite an existing file."""
    folder = Path(folder)
    taken, plan = set(), []
    for source in sorted(folder.iterdir()):
        if source.is_symlink() or not source.is_file() or source.name.startswith("."):
            continue
        category = EXTENSIONS.get(source.suffix.lower().lstrip("."), "Other")
        target = folder / category / source.name
        number = 1
        while target.exists() or str(target).casefold() in taken:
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
    if not args.folder.is_dir():
        parser.error(f"not a folder: {args.folder}")
    plan = plan_moves(args.folder)
    for source, target in plan:
        print(f"{source.name} -> {target.relative_to(args.folder)}")
        if args.apply:
            target.parent.mkdir(exist_ok=True)
            source.rename(target)
    print(f"{len(plan)} file(s) moved." if args.apply
          else f"Preview only: {len(plan)} file(s) would be moved. Add --apply to do it.")


if __name__ == "__main__":
    main()
