"""Runs a script so that the web app can stop it cleanly on Windows.

Windows has no SIGTERM, and simply ending a script would leave its unfinished files behind. It can send Ctrl+Break,
which this turns into the Ctrl+C that every script handles.
"""
import runpy
import signal
import sys
from pathlib import Path


def main():
    signal.signal(signal.SIGBREAK, signal.default_int_handler)
    del sys.argv[0]
    sys.path[0] = str(Path(sys.argv[0]).parent)
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
