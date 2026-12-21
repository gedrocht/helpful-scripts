#!/usr/bin/env python3
"""Check a Linux server for common problems: full disks, low memory, high load, failed services, needed restarts."""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Not real disks, or full by design, such as the read-only snaps on Ubuntu.
IGNORED_TYPES = {"squashfs", "overlay", "tmpfs", "devtmpfs", "ramfs", "iso9660", "udf", "autofs", "nsfs", "efivarfs"}
REBOOT = Path("/var/run/reboot-required")


def percent(text):
    """Parse a percentage from 1 to 100, for argparse."""
    value = float(text)
    if not 1 <= value <= 100:
        raise ValueError
    return value


def load_limit(text):
    """Parse a load from 0, for argparse. Refuses nan, which no load would ever reach."""
    value = float(text)
    if not 0 <= value < float("inf"):
        raise ValueError
    return value


def find_mounts(text):
    """Return the folders where real disks are mounted, one per disk, from the text of /proc/mounts."""
    mounts = {}
    for line in filter(None, text.split("\n")):
        device, folder, kind = line.split(" ")[:3]
        # Network disks can hang when their server is down. Their names are like nas:/share or //nas/share.
        if kind in IGNORED_TYPES or device.startswith("//") or not device.startswith("/") and kind != "zfs":
            continue
        # Spaces and such are written as octal codes, for example \040.
        folder = re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), folder)
        mounts.setdefault(device, folder)
    return list(mounts.values())


def check_disks(folders, limit):
    """Yield (is a problem, message) for the space and the number of files on each disk."""
    for folder in folders:
        try:
            usage = shutil.disk_usage(folder)
            files = os.statvfs(folder)
        except OSError as error:
            yield True, f"Disk {folder}: can't be checked ({error.strerror})"
            continue
        if not usage.total:
            continue
        # Like df, leave out the space that is reserved for root.
        full = 100 * usage.used / max(1, usage.used + usage.free)
        yield full >= limit, f"Disk {folder}: {full:.0f}% full, {usage.free / 1e9:.1f} GB free"
        if files.f_files:
            used = 100 * (files.f_files - files.f_favail) / files.f_files
            if used >= limit:
                yield True, f"Disk {folder}: {used:.0f}% of its file slots (inodes) are used"


def check_memory(text, limit):
    """Yield (is a problem, message) for memory and swap, from the text of /proc/meminfo."""
    values = {key: int(value) for key, value in re.findall(r"^(\w+):\s+(\d+)", text, re.M)}
    used = 100 * (1 - values["MemAvailable"] / values["MemTotal"])
    yield used >= limit, f"Memory: {used:.0f}% used, {values['MemAvailable'] / 1e6:.1f} GB available"
    if values.get("SwapTotal"):
        used = 100 * (1 - values["SwapFree"] / values["SwapTotal"])
        yield used >= limit, f"Swap: {used:.0f}% used"


def check_load(loads, cores, limit):
    """Yield (is a problem, message) for the load. The 15 minute figure decides, so short peaks don't count."""
    yield loads[2] >= limit * cores, (f"Load: {loads[0]:.1f}, {loads[1]:.1f} and {loads[2]:.1f} over 1, 5 and 15 "
                                      f"minutes, with {cores} processor core(s)")


def systemctl(*words):
    """Run systemctl and return its output, or None if this computer doesn't use systemd."""
    if not shutil.which("systemctl") or not Path("/run/systemd/system").is_dir():
        return None
    try:
        result = subprocess.run(["systemctl", *words], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=30)
    except subprocess.TimeoutExpired:
        return None
    return result.stdout.decode("utf-8", "replace")


def check_services(wanted):
    """Yield (is a problem, message) for services that failed, and for those that should be running."""
    failed = systemctl("list-units", "--state=failed", "--no-legend", "--plain", "--no-pager")
    if failed is None:
        yield bool(wanted), "Services: can't be checked, because systemd isn't answering"
        return
    names = [line.split()[0] for line in failed.splitlines() if line.strip()]
    yield bool(names), f"Services: {'failed: ' + ', '.join(names) if names else 'none have failed'}"
    for name in wanted:
        state = (systemctl("is-active", "--", name) or "unknown").strip()
        yield state != "active", f"Service {name}: {state}"


def check_reboot(marker=REBOOT):
    """Yield (is a problem, message) if updates are waiting for a restart. Ubuntu leaves a file to say so."""
    if marker.exists():
        try:
            packages = sorted(set(Path(f"{marker}.pkgs").read_text().split()))
        except OSError:
            packages = []
        yield True, "Restart needed to finish updates" + (f": {', '.join(packages)}" if packages else "")
    else:
        yield False, "Restart: not needed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disk", type=percent, default=85, metavar="PERCENT",
                        help="a disk this full is a problem (default: 85)")
    parser.add_argument("--memory", type=percent, default=90, metavar="PERCENT",
                        help="this much memory or swap in use is a problem (default: 90)")
    parser.add_argument("--load", type=load_limit, default=1.5, metavar="NUMBER",
                        help="this much load per processor core for 15 minutes is a problem (default: 1.5)")
    parser.add_argument("--service", action="append", default=[], metavar="NAME",
                        help="a service that must be running, such as nginx; can be repeated")
    parser.add_argument("--ignore-restart", action="store_true", help="don't count a needed restart as a problem")
    parser.add_argument("--quiet", action="store_true", help="print only problems, so cron sends mail only then")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")  # don't crash on unusual folder names
    if not sys.platform.startswith("linux"):
        parser.exit(1, "This script only works on Linux.\n")

    results = [*check_disks(find_mounts(Path("/proc/mounts").read_text(errors="surrogateescape")), args.disk),
               *check_memory(Path("/proc/meminfo").read_text(), args.memory),
               *check_load(os.getloadavg(), os.cpu_count() or 1, args.load), *check_services(args.service)]
    results += [(problem and not args.ignore_restart, message) for problem, message in check_reboot()]
    problems = sum(problem for problem, _ in results)
    if args.quiet and not problems:
        return
    if args.quiet:
        print(f"{os.uname().nodename}: {problems} problem(s)")
    for problem, message in results:
        if problem or not args.quiet:
            print(f"{'PROBLEM' if problem else 'ok':<8}{message}")
    if not args.quiet:
        print(f"{problems} problem(s) found.")
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
