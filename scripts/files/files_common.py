"""Shared helpers for the file scripts. Not meant to be run by itself."""
import argparse
import os
import signal
import sys
from pathlib import Path


def path_argument(text):
    """Argparse type for a path that may not exist yet. Refuses an empty one, which Path takes for the current folder.

    An empty path is usually a shell variable that isn't set.
    """
    if not text:
        raise argparse.ArgumentTypeError("the folder name is empty (use . for the current folder)")
    return Path(text)


def folder_argument(text):
    """Argparse type for an existing folder."""
    path = path_argument(text)
    try:
        # Path.is_dir raises an error for some paths, such as a folder inside a locked one, and only in some versions.
        path.stat()
    except (FileNotFoundError, NotADirectoryError):
        pass
    except OSError as err:
        raise argparse.ArgumentTypeError(f"can't open {path}: {err.strerror}") from None
    if not os.path.isdir(path):
        raise argparse.ArgumentTypeError(f"not a folder: {path}")
    return path


def size_argument(text):
    """Argparse type for a whole number of bytes from 0."""
    try:
        value = int(text)
    except ValueError:
        value = -1
    if value < 0:
        raise argparse.ArgumentTypeError(f"not a whole number from 0: {text}")
    return value


def name_limit(folder):
    """The most bytes that a file name in this folder can have."""
    try:
        return os.pathconf(folder, "PC_NAME_MAX")
    except (AttributeError, OSError, ValueError):
        return 255  # Windows doesn't say


def name_length(name):
    """The length of a file name as the system counts it: in bytes on Linux, and in UTF-16 units elsewhere."""
    if sys.platform in ("win32", "darwin"):
        return len(name.encode("utf-16-le", "surrogatepass")) // 2
    return len(os.fsencode(name))


def mute():
    """Send the rest of the output nowhere, once nobody reads it any more."""
    # Python tries to write what is left when it exits, so that has to go somewhere too.
    nowhere = os.open(os.devnull, os.O_WRONLY)
    os.dup2(nowhere, sys.stdout.fileno())
    os.close(nowhere)


def say(text):
    """Print a line. If nobody reads the output any more, as after "| head", carry on without it."""
    try:
        print(text, flush=True)
    except OSError:
        mute()


def carry_out(plan, action, doing):
    """Call action(old, new) for every pair in plan. If it is cut short, exit and say how many are done.

    doing is the word for the message, such as "renaming".
    """
    done = 0
    try:
        for old, new in plan:
            say(f"{old.name} -> {new.relative_to(old.parent)}")
            action(old, new)
            done += 1
    except (OSError, KeyboardInterrupt) as err:
        # The signal can arrive just after a file was moved but before it was counted.
        if isinstance(err, KeyboardInterrupt) and done < len(plan) and not os.path.lexists(plan[done][0]):
            done += 1
        reason = f": {err}" if isinstance(err, OSError) else ""
        sys.exit(f"Stopped after {doing} {done} of {len(plan)} file(s){reason}")


def interrupt(_signal, _frame):
    """Treat being killed like Ctrl+C, so that every script has one way to stop."""
    raise KeyboardInterrupt


def run(action, stopped="Stopped."):
    """Call a script's main work. Print any file name without crashing, and explain problems in one line.

    stopped is the message for Ctrl+C, kill and a dropped SSH session.
    """
    sys.stdout.reconfigure(errors="backslashreplace")  # stderr does this by itself
    for name in ("SIGTERM", "SIGHUP"):
        # nohup ignores SIGHUP on purpose, so leave that alone.
        if hasattr(signal, name) and signal.getsignal(getattr(signal, name)) != signal.SIG_IGN:
            signal.signal(getattr(signal, name), interrupt)
    try:
        action()
    except OSError as err:
        sys.exit(f"Error: {err}")
    except KeyboardInterrupt:
        sys.exit(stopped)
