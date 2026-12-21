#!/usr/bin/env python3
"""Sort photos into folders by the date they were taken. Shows a preview unless --apply is given."""
import argparse
import filecmp
import mmap
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path

from image_common import CAMERA_IFD, DATE_DIGITIZED, DATE_TAKEN, DamagedImage, find_exif, read_tags

PHOTOS = set("jpg jpeg png heic heif webp avif tif tiff gif dng cr2 nef arw orf rw2".split())
# Videos, and files that cameras and editing programs keep beside a photo.
COMPANIONS = set("mp4 mov m4v avi 3gp aae xmp".split())
LAYOUTS = {"year": "{0:%Y}", "month": "{0:%Y}/{0:%Y-%m}", "day": "{0:%Y}/{0:%Y-%m-%d}"}
# Such as IMG_20210304_120000, 2021-03-04 12.00.00 and Screenshot_2021-03-04. The separators must match.
NAME_DATE = re.compile(r"(?<!\d)((?:19|20)\d\d)([-_.]?)(\d\d)\2(\d\d)(?!\d(?!\d{5}(?!\d)))")


def make_date(year, month, day):
    """Return a date, or None if it isn't a real one, or is what a camera writes when its clock isn't set."""
    try:
        found = date(int(year), int(month), int(day))
    except ValueError:
        return None
    return None if found in (date(1970, 1, 1), date(1980, 1, 1)) or found.year < 1900 else found


def date_inside(path):
    """Return the date that the camera stored in the photo, or None."""
    try:
        with open(path, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            exif = find_exif(data)
    except (ValueError, DamagedImage):  # an empty file can't be mapped
        return None
    main = read_tags(exif)
    camera = read_tags(exif, main[CAMERA_IFD]) if CAMERA_IFD in main else {}
    for tag in (DATE_TAKEN, DATE_DIGITIZED):
        match = re.match(r"(\d{4}):(\d\d):(\d\d)", str(camera.get(tag, "")))
        if match and make_date(*match.groups()):
            return make_date(*match.groups())
    return None


def date_in_name(path):
    """Return the date in the file name, or None."""
    for match in NAME_DATE.finditer(path.name):
        found = make_date(match[1], match[3], match[4])
        if found:
            return found
    return None


def find_files(source, destination):
    """Return the photos and companions in source and its subfolders. Hidden folders and links are left out."""
    found = []

    def fail(error):
        raise error

    for root, folders, names in os.walk(source, onerror=fail):
        # Sorted files are left alone, unless the folder is being sorted in place.
        folders[:] = sorted(name for name in folders if not name.startswith(".")
                            and (source == destination or Path(root, name) != destination))
        for name in sorted(names):
            path = Path(root, name)
            kind = path.suffix.lower().lstrip(".")
            if (kind in PHOTOS or kind in COMPANIONS) and not name.startswith(".") and not path.is_symlink():
                found.append(path)
    return found


def group_files(paths):
    """Put files that belong together in one list, such as IMG_1.HEIC, IMG_1.MOV and IMG_1.HEIC.xmp."""
    groups = {}
    for path in paths:
        stem = path.stem
        if path.suffix.lower() in (".xmp", ".aae") and Path(stem).suffix.lower().lstrip(".") in PHOTOS:
            stem = Path(stem).stem
        groups.setdefault((path.parent, stem.casefold()), []).append((path, stem))
    return list(groups.values())


def same_contents(first, second):
    """Tell whether two files hold the same bytes."""
    return first.is_file() and second.is_file() and filecmp.cmp(str(first), str(second), shallow=False)


def plan_sort(source, destination, layout="month"):
    """Return (moves, duplicates, undated). Moves and duplicates are (file, place) pairs.

    No move replaces a file. A duplicate is a file whose exact copy already is, or will be, in its place.
    """
    moves, duplicates, undated = [], [], []
    taken = {}  # places used in this run, without case because Windows and macOS usually ignore it
    for group in group_files(find_files(source, destination)):
        photos = [path for path, _ in group if path.suffix.lower().lstrip(".") in PHOTOS]
        when = (next(filter(None, map(date_inside, photos)), None)
                or next(filter(None, (date_in_name(path) for path, _ in group)), None))
        if not when:
            undated += [path for path, _ in group]
            continue
        folder = destination / LAYOUTS[layout].format(when)
        number = 0
        while True:
            mark = f" ({number})" if number else ""
            places = [(path, folder / f"{stem}{mark}{path.name[len(stem):]}") for path, stem in group]
            # All files of a group get the same number, so that they stay together.
            free = [(path, place) for path, place in places
                    if not os.path.lexists(place) and str(place).casefold() not in taken]
            there = [(path, place) for path, place in places if (path, place) not in free
                     and same_contents(path, taken.get(str(place).casefold(), place))]
            if len(free) + len(there) == len(places):
                break
            number += 1
        for path, place in free:
            taken[str(place).casefold()] = path
            moves.append((path, place))
        duplicates += [(path, place) for path, place in there if path != place]
    return moves, duplicates, undated


def disk(path):
    """Return a number for the disk that a file or folder is on."""
    return path.stat().st_dev


def put(path, place, copy):
    """Move or copy one file. The new file gets its name only when it is complete."""
    place.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(place):
        raise FileExistsError(f"{place} appeared while sorting")
    if not copy:
        try:
            os.rename(path, place)
            return
        except OSError:
            if disk(path) == disk(place.parent):
                raise
            # Otherwise it is another disk, where a file has to be copied and then deleted.
    partial = place.with_name(f".partial-{os.getpid()}{place.suffix}")
    try:
        shutil.copy2(str(path), str(partial))
        if not same_contents(path, partial):
            raise OSError(f"the copy of {path} doesn't match")
        os.rename(partial, place)
    finally:
        if partial.exists():
            partial.unlink()
    if not copy:
        path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="folder with photos; subfolders are included")
    parser.add_argument("destination", type=Path, help="folder to sort them into; can be the same one")
    parser.add_argument("--by", choices=list(LAYOUTS), default="month",
                        help="year: 2021, month: 2021/2021-03, day: 2021/2021-03-04 (default: month)")
    parser.add_argument("--copy", action="store_true", help="copy instead of move, such as from a camera card")
    parser.add_argument("--apply", action="store_true", help="do it")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")  # don't crash on unusual file names
    if not args.source.is_dir():
        parser.error(f"not a folder: {args.source}")
    source, destination = args.source.resolve(), args.destination.resolve()
    if os.path.lexists(destination) and not destination.is_dir():
        parser.error(f"not a folder: {args.destination}")
    try:
        moves, duplicates, undated = plan_sort(source, destination, args.by)
    except OSError as error:
        sys.exit(f"Nothing sorted: {error}")
    done = "copied" if args.copy else "moved"
    for count, (path, place) in enumerate(moves):
        if args.apply:
            try:
                put(path, place, args.copy)
            except OSError as error:
                sys.exit(f"Stopped after {count} of {len(moves)} file(s) were {done}: {error}")
            except KeyboardInterrupt:
                sys.exit(f"Stopped after {count} of {len(moves)} file(s) were {done}.")
        print(f"{path.relative_to(source)} -> {place.relative_to(destination)}")
    for path, place in duplicates:
        print(f"left alone, {place.relative_to(destination)} is the same: {path.relative_to(source)}")
    for path in undated:
        print(f"left alone, no date found: {path.relative_to(source)}")
    print(f"{len(moves)} file(s) {done}." if args.apply
          else f"Preview only: {len(moves)} file(s) would be {done}. Add --apply to do it.")


if __name__ == "__main__":
    main()
