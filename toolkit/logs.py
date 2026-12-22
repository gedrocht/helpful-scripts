"""Writes what happens as log lines: in color for people, and as JSON for programs that collect logs."""
import json
import logging
import logging.handlers
import os
import sys
from datetime import datetime, timezone

FORMATS = ("auto", "pretty", "plain", "json")
LEVELS = ("debug", "info", "warning", "error")
COLORS = {"DEBUG": "90", "INFO": "36", "WARNING": "33", "ERROR": "31", "CRITICAL": "31"}
LARGEST_FILE = 5_000_000  # bytes
OLD_FILES = 5


def readable(value):
    """Return a value as text on one line, with everything that could change the terminal spelled out."""
    # A line break in a name could pass for another line of the log.
    return "".join(char if char.isprintable() else repr(char)[1:-1] for char in str(value))


def quoted(value):
    """Return a value as it stands after a =, in quotes if it would be unclear where it ends."""
    text = readable(value)
    return f'"{text}"' if not text or any(char in text for char in ' "=') else text


class TextFormatter(logging.Formatter):
    """One line for people: the time, the level, the message, and then name=value for each detail."""

    def __init__(self, color=False):
        """With color, the output is for a terminal."""
        super().__init__()
        self.color = color

    def paint(self, code, text):
        """Return text in a color, or as it is."""
        return f"\x1b[{code}m{text}\x1b[0m" if self.color else text

    def format(self, record):
        """Return the line for a record."""
        moment = datetime.fromtimestamp(record.created)
        details = " ".join(self.paint("90", f"{name}=") + quoted(value) for name, value in fields_of(record).items())
        line = (f"{self.paint('90', moment.strftime('%Y-%m-%d %H:%M:%S'))} "
                f"{self.paint(COLORS[record.levelname], f'{record.levelname:7}')} {readable(record.getMessage())}")
        if details:
            line += f"  {details}"
        return line + (f"\n{self.formatException(record.exc_info)}" if record.exc_info else "")


class JsonFormatter(logging.Formatter):
    """One JSON object on each line, with the time in UTC."""

    def format(self, record):
        """Return the line for a record."""
        moment = datetime.fromtimestamp(record.created, timezone.utc)
        entry = {"time": moment.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                 "level": record.levelname.lower(), "message": record.getMessage(), **fields_of(record)}
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)  # escapes everything that isn't ASCII, so any program can read it


def fields_of(record):
    """Return the details that were given to event."""
    return getattr(record, "fields", {})


class Quiet:
    """Leaves out log lines that can't be written, instead of failing."""

    def handleError(self, _record):  # noqa: N802  (the name is logging's)
        """Do nothing: the terminal was closed or the disk is full, and whatever was logged did happen."""


class Terminal(Quiet, logging.StreamHandler):
    """Writes to the terminal."""


class LogFile(Quiet, logging.handlers.RotatingFileHandler):
    """Writes to a file that only this user can read. When it is full, it is renamed and a new one is started."""

    def _open(self):
        """Open the file, which is private because names of files can be."""
        return open(self.baseFilename, self.mode, encoding="utf-8",
                    opener=lambda name, flags: os.open(name, flags, 0o600))


def names(file):
    """Return the paths of a log file and of its older parts. None has none."""
    return [file, *(file.with_name(f"{file.name}.{number}") for number in range(1, OLD_FILES + 1))] if file else []


def understands_colors(stream):
    """Tell whether colors work on a terminal. The older console of Windows shows them as text until it is told to."""
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt
    console = ctypes.WinDLL("kernel32")
    handle, mode = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno())), ctypes.c_ulong()
    # The 4 is ENABLE_VIRTUAL_TERMINAL_PROCESSING. Setting it fails where it isn't known.
    return bool(console.GetConsoleMode(handle, ctypes.byref(mode)) and console.SetConsoleMode(handle, mode.value | 4))


def set_up(name, style="auto", level="info", file=None, stream=None):
    """Return a logger that writes to stream (stdout by default), and as JSON to file if one is given.

    style is one of FORMATS. auto means pretty on a terminal and plain elsewhere. Raise OSError if file can't be used.
    """
    stream = stream or sys.stdout
    if style == "auto":
        colorful = stream.isatty() and "NO_COLOR" not in os.environ and understands_colors(stream)
        style = "pretty" if colorful else "plain"
    logger = logging.getLogger(name)
    logger.setLevel(level.upper())
    logger.propagate = False
    for old in list(logger.handlers):
        logger.removeHandler(old)
        old.close()
    terminal = Terminal(stream)
    terminal.setFormatter(JsonFormatter() if style == "json" else TextFormatter(color=style == "pretty"))
    logger.addHandler(terminal)
    if file:
        rotating = LogFile(str(file), maxBytes=LARGEST_FILE, backupCount=OLD_FILES, encoding="utf-8")
        rotating.setFormatter(JsonFormatter())
        logger.addHandler(rotating)
    return logger


def event(logger, level, message, **fields):
    """Log a message with details, such as event(log, logging.INFO, "signed in", address="192.0.2.1").

    Details that are None are left out.
    """
    logger.log(level, "%s", message, extra={"fields": {name: value for name, value in fields.items()
                                                       if value is not None}})
