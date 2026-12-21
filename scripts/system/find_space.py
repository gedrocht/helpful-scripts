#!/usr/bin/env python3
"""Show what fills a disk: the biggest folders and files, and deleted files that still take up space."""
import argparse
import heapq
import os
import re
import signal
import stat
import sys
from pathlib import Path

MOSTLY = 0.9  # a folder with this share of its size in one subfolder is left out, as the subfolder says more


def path_argument(text):
    """Argparse type for a path. Refuses an empty one, which Path takes for the current folder."""
    if not text:
        raise argparse.ArgumentTypeError("the folder name is empty (use . for the current folder)")
    return Path(text)


def human(size):
    """Turn bytes into text such as 1.5 GB, where 1 GB is 1,000,000,000 bytes."""
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1000:
            return f"{size:.0f} bytes" if unit == "bytes" else f"{size:.1f} {unit}"
        size /= 1000
    return f"{size:.1f} TB"


def on_disk(info):
    """The space a file really takes up. That is less than its length for files with holes in them."""
    # Windows doesn't say how many blocks a file has.
    return info.st_blocks * 512 if hasattr(info, "st_blocks") else info.st_size


def scan(top, amount):
    """Measure everything under top, without leaving its disk.

    Return ({folder: size with subfolders}, [(size, file), ...] with the biggest first, unreadable folders).
    """
    device = os.lstat(top).st_dev
    sizes, files, unreadable, seen = {}, [], [], set()
    # Folders are visited from the top down, so in the reverse order every subfolder comes before its parent.
    order, waiting = [], [str(top)]
    while waiting:
        folder = waiting.pop()
        order.append(folder)
        sizes[folder] = 0
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    try:
                        info = os.lstat(entry.path)
                    except OSError:
                        continue  # deleted in the meantime
                    if stat.S_ISDIR(info.st_mode):
                        if info.st_dev == device:
                            sizes[folder] += on_disk(info)
                            waiting.append(entry.path)
                        continue
                    if info.st_nlink > 1:
                        # A file with several names takes up space once.
                        if (info.st_dev, info.st_ino) in seen:
                            continue
                        seen.add((info.st_dev, info.st_ino))
                    size = on_disk(info)
                    sizes[folder] += size
                    if stat.S_ISREG(info.st_mode):
                        heapq.heappush(files, (size, entry.path))
                        if len(files) > amount:
                            heapq.heappop(files)
        except OSError:
            unreadable.append(folder)
    for folder in reversed(order[1:]):
        sizes[os.path.dirname(folder)] += sizes[folder]
    return sizes, sorted(files, reverse=True), unreadable


def biggest_folders(sizes, amount):
    """Return (size, folder) for the biggest folders, without those that are big because of one subfolder."""
    largest_child = {}
    for folder, size in sizes.items():
        parent = os.path.dirname(folder)
        if parent != folder and parent in sizes:
            largest_child[parent] = max(size, largest_child.get(parent, 0))
    telling = [(size, folder) for folder, size in sizes.items()
               if size and largest_child.get(folder, 0) < size * MOSTLY]
    return heapq.nlargest(amount, telling)


def deleted_but_open(device, processes=Path("/proc")):
    """Return (size, process, name) for deleted files on this disk that a program still has open, biggest first.

    Their space comes back only when the program closes them. Without root, only your own programs can be seen.
    """
    found = {}
    for link in processes.glob("[0-9]*/fd/*"):
        try:
            name = os.readlink(link)
            info = os.stat(link)
            if not name.endswith(" (deleted)") or info.st_dev != device or not stat.S_ISREG(info.st_mode):
                continue
            process = link.parents[1]
            title = (process / "comm").read_text(errors="replace").strip()
        except OSError:
            continue  # the program ended, or belongs to someone else
        found[info.st_ino] = (on_disk(info), f"{title} (process {process.name})", re.sub(r" \(deleted\)$", "", name))
    return sorted((item for item in found.values() if item[0]), reverse=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use sudo to include what other users have.")
    parser.add_argument("folder", type=path_argument, nargs="?", default=Path("/"),
                        help="where to look; other disks mounted inside it are left out (default: /)")
    parser.add_argument("--top", type=int, default=15, metavar="N", help="how many of each to show (default: 15)")
    args = parser.parse_args()
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # end quietly when the output goes to a program such as head
    sys.stdout.reconfigure(errors="backslashreplace")  # don't crash on unusual file names
    if not args.folder.is_dir():
        parser.error(f"not a folder: {args.folder}")
    if args.top < 1:
        parser.error("--top must be at least 1")
    top = args.folder.resolve()
    try:
        sizes, files, unreadable = scan(top, args.top)
    except KeyboardInterrupt:
        sys.exit("Stopped.")
    print(f"{human(sizes[str(top)])} in {top}\n\nBiggest folders, with everything in them:")
    for size, folder in biggest_folders(sizes, args.top):
        print(f"{human(size):>12}  {folder}")
    print("\nBiggest files:")
    for size, path in files:
        print(f"{human(size):>12}  {path}")
    ghosts = deleted_but_open(os.stat(top).st_dev)[:args.top]
    if ghosts:
        print("\nDeleted, but still taking up space until the program is restarted:")
        for size, process, name in ghosts:
            print(f"{human(size):>12}  {name}, held by {process}")
    if unreadable:
        print(f"\nNote: {len(unreadable)} folder(s) can't be read and are not counted, such as {unreadable[0]}. "
              "Try sudo.", file=sys.stderr)


if __name__ == "__main__":
    main()
