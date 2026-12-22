"""Checks what this computer has, and puts the helpful command where every folder can use it."""
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from files_common import say

from toolkit import catalog

LINK = Path.home() / ".local" / "bin" / "helpful"
COMMAND = catalog.ROOT / "helpful.py"


def ffmpeg_version():
    """Return the version of ffmpeg as text, or None if it or ffprobe is missing or doesn't start."""
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        return None
    try:
        result = subprocess.run(["ffmpeg", "-version"], stdin=subprocess.DEVNULL, capture_output=True)
    except OSError:
        return None
    words = result.stdout.decode("utf-8", "replace").split()
    return words[2] if result.returncode == 0 and len(words) > 2 else None


def how_to_get(package):
    """Return how to install an Ubuntu package, or what to look for on other systems."""
    return f"sudo apt install {package}" if shutil.which("apt") else f"install {package.replace('python3-pil', 'Pillow').replace('python3-numpy', 'NumPy')}"


def doctor(_args):
    """Print what is there and what is missing. Exit with 1 if some scripts can't work."""
    missing = 0
    say(f"OK       Python {platform.python_version()}")
    version = ffmpeg_version()
    if version:
        say(f"OK       ffmpeg {version}")
    else:
        missing += 1
        say(f"MISSING  ffmpeg, for the video and audio scripts: {how_to_get('ffmpeg')}")
    if importlib.util.find_spec("PIL"):
        say("OK       Pillow")
    else:
        missing += 1
        say(f"MISSING  Pillow, for most image scripts: {how_to_get('python3-pil')}")
    if importlib.util.find_spec("numpy"):
        say("OK       NumPy")
    else:
        say(f"optional NumPy, only for carve_images: {how_to_get('python3-numpy')}")
    if shutil.which("gifsicle"):
        say("OK       gifsicle")
    else:
        say(f"optional gifsicle, only for video_to_gif --lossy: {how_to_get('gifsicle')}")
    if not sys.platform.startswith("linux"):
        say("note     check_server works only on Linux")
    if shutil.which("helpful"):
        say("OK       helpful works from any folder")
    else:
        say(f"optional helpful works only from its own folder. To change that: {typed()} install")
    if missing:
        sys.exit(f"{missing} thing(s) missing. All other scripts work without them.")
    say("Every script has what it needs.")


def typed():
    """Return how to start this command while it isn't installed."""
    return f'python "{COMMAND}"' if os.name == "nt" else f"python3 {COMMAND}"


def is_ours():
    """Tell whether the link in the user's folder for commands leads to a copy of this command."""
    # Another copy counts too, so that a link still can be replaced after the scripts were moved.
    return LINK.is_symlink() and Path(os.readlink(LINK)).name == COMMAND.name


def install(args):
    """Link the command into the user's own folder for commands, or remove that link. Raise Problem if it isn't ours."""
    if os.name == "nt":
        say(f'Windows finds "helpful" once its folder is in your Path. {"Remove" if args.remove else "Add"} this one:')
        say(f"  {catalog.ROOT}")
        say('Search the Start menu for "environment variables", choose Path under your account and press Edit.')
        say("Then open a new terminal, because those that are open keep the old Path.")
        return
    if os.path.lexists(LINK) and not is_ours():
        raise catalog.Problem(f"{LINK} is something else, so it was left alone")
    if args.remove:
        if is_ours():
            LINK.unlink()
            say(f"Removed {LINK}")
        else:
            say("It isn't installed.")
        return
    LINK.parent.mkdir(parents=True, exist_ok=True)
    if is_ours():
        LINK.unlink()
    LINK.symlink_to(COMMAND)
    say(f"Installed {LINK}")
    if str(LINK.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        say("Sign out and in again, so that your terminal finds it. If it still doesn't, add this line to ~/.profile:")
        say('  PATH="$HOME/.local/bin:$PATH"')
