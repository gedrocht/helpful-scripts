"""A job is a text file with one script on each line. The scripts run in order, until one fails."""
import argparse
import contextlib
import glob
import io
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

from files_common import mute, say

from toolkit import catalog

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

FOLDER = Path.home() / ".config" / "helpful-scripts"  # the web app keeps its password here too
JOBS, LOGS = FOLDER / "jobs", FOLDER / "logs"
LONGEST_LOG = 5_000_000  # bytes. After that, a new log is started and only the last one is kept.
WAIT_SECONDS = 30  # how long a script may take to clean up when the job is stopped

TEMPLATE = """# What the job "{name}" does, one script on each line. They run in order.
#
# Write each line as you would after "helpful". For example, without the # in front:
#
#   backup_folder ~/Documents /mnt/backups
#   prune_backups /mnt/backups --apply
#   try check_server
#
# If a script fails, the rest is skipped. With "try" in front, the job carries on.
# Put quotes around names with spaces: "~/My videos" doesn't work, but ~/"My videos" does.
# Paths that don't start with / or ~ start from your home folder.

"""

QUOTED = r"""'[^']*'|"[^"]*\""""
WORD = re.compile(rf"""(?:{QUOTED}|[^\s'"])+""")
PIECE = re.compile(rf"""{QUOTED}|[^'"]+""")


class Step:
    """One line of a job."""

    def __init__(self, number, line):
        """Split the line. Raise Problem if a quote isn't closed or the script doesn't exist."""
        self.number, self.line = number, line
        words = WORD.findall(line)
        if WORD.sub("", line).strip():
            raise catalog.Problem(f"line {number}: a quote isn't closed. Put double quotes around a ' in a name")
        self.may_fail = words[0] == "try"
        if self.may_fail:
            del words[0]
        if words and words[0] == "helpful":
            del words[0]  # copied from a terminal
        if not words:
            raise catalog.Problem(f"line {number}: write the name of a script here")
        try:
            self.script = catalog.find(words[0])
        except catalog.Problem as problem:
            raise catalog.Problem(f"line {number}: {problem}") from None
        self.words = words[1:]

    def arguments(self):
        """Return the words as the script gets them. Raise Problem if a * or ? matches no file."""
        return [argument for word in self.words for argument in expand(word)]


def expand(word):
    """Turn one word into arguments, the way a shell does: without quotes, and with ~ and file names filled in.

    There is no other special character. A backslash is just a backslash, because Windows paths have them.
    """
    plain = pattern = ""
    wild = False
    for piece in PIECE.findall(word):
        if piece[0] in "'\"":
            plain += piece[1:-1]
            pattern += glob.escape(piece[1:-1])
        else:
            plain += piece
            pattern += piece.replace("[", "[[]")  # only * and ? are special
            wild = wild or "*" in piece or "?" in piece
    if re.match(r"~(?:[/\\]|$)", word):
        home = str(Path.home())
        plain, pattern = home + plain[1:], glob.escape(home) + pattern[1:]
    if not wild:
        return [plain]
    found = sorted(glob.glob(pattern))
    if not found:
        raise catalog.Problem(f"no file matches {plain}. If it isn't a file name, put it in quotes")
    # A file name that starts with a dash would be taken for an option.
    return [os.path.join(".", name) if name.startswith("-") else name for name in found]


def job_name(text):
    """Argparse type for the name of a job, which is also a file name."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", text):
        raise argparse.ArgumentTypeError(f"use only letters, digits, - and _ in the name of a job: {text}")
    return text


def time_of_day(text):
    """Argparse type for a time such as 2:30. Returns (hour, minute)."""
    match = re.fullmatch(r"([01]?[0-9]|2[0-3]):([0-5][0-9])", text)
    if not match:
        raise argparse.ArgumentTypeError(f"not a time of day: {text} (use 2:30 or 14:00)")
    return int(match[1]), int(match[2])


def job_file(name):
    """Return the path of a job. Raise Problem if it doesn't exist."""
    path = JOBS / f"{name}.txt"
    if not path.is_file():
        raise catalog.Problem(f'there is no job called {name}. Make it with "helpful job new {name}"')
    return path


def read(name):
    """Return the steps of a job. Raise Problem if a line is wrong or there are none."""
    path = job_file(name)
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()  # Notepad can add a mark at the start
    except UnicodeDecodeError:
        raise catalog.Problem(f"{path} isn't saved as UTF-8 text") from None
    steps = [Step(number, line.strip()) for number, line in enumerate(lines, 1)
             if line.strip() and not line.strip().startswith("#")]
    if not steps:
        raise catalog.Problem(f"the job {name} is empty. Add a script on a line of its own to {path}")
    return steps


def private_folder(path):
    """Make a folder that only this user can open, because names of files can be private."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)


def show_all(_args):
    """Print the saved jobs, with their steps."""
    paths = sorted(JOBS.glob("*.txt"))
    if not paths:
        say('There are no jobs yet. Make one with "helpful job new NAME".')
    for path in paths:
        say(f"{path.stem}  ({path})")
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as error:
            say(f"  can't be read: {error.strerror}")
            continue
        for line in text.splitlines():
            if line.strip() and not line.strip().startswith("#"):
                say(f"  {line.strip()}")


def create(args):
    """Write a job with only an explanation in it. Raise Problem if there is one with this name."""
    private_folder(JOBS)
    path = JOBS / f"{args.name}.txt"
    try:
        with open(path, "x", encoding="utf-8") as file:
            file.write(TEMPLATE.format(name=args.name))
    except FileExistsError:
        raise catalog.Problem(f"the job {args.name} exists already. Change it in {path}") from None
    say(f"Made {path}\nAdd your scripts to it with a text editor. Then look for mistakes: helpful job check {args.name}")


def understand(step, arguments):
    """Return (parser, values) as the script itself would read its arguments. It doesn't run.

    Raise Problem if they are wrong. values is None if the script would only show its help.
    """
    if str(catalog.ROOT / "webapp") not in sys.path:
        sys.path.insert(0, str(catalog.ROOT / "webapp"))
    from describe import find_parser

    messages = io.StringIO()
    try:
        with contextlib.redirect_stderr(messages), contextlib.redirect_stdout(io.StringIO()):
            parser = find_parser(step.script.path)
            return parser, parser.parse_args(arguments)
    except SystemExit as end:
        if end.code:
            raise catalog.Problem(messages.getvalue().strip().rpartition("error: ")[2] or end.code) from None
        return None, None


def only_previews(step, values):
    """Tell whether a step changes nothing because --apply is missing."""
    # Not by looking for the text "--apply", because "--app" and one in quotes work too.
    return step.script.previews and values is not None and not values.apply


def missing(parser, values):
    """Return which file or folder that a script reads isn't there, or None."""
    from describe import kind_of

    for action in parser._actions if values else ():
        kind, given = kind_of(action), getattr(values, action.dest, None)
        for path in given if isinstance(given, list) else [given]:
            if path is None:
                continue
            # Not path.exists(), which raises an error for some files in locked folders.
            if kind in ("file", "any") and not os.path.exists(path):
                return f"file not found: {path}"
            if kind == "new_folder" and action.nargs == "?" and not os.path.isdir(path):
                return f"not a folder: {path}"
    return None


def mistake(step):
    """Return (what is wrong with a step or None, whether it only shows a preview). The script doesn't run."""
    try:
        parser, values = understand(step, step.arguments())
        return missing(parser, values), only_previews(step, values)
    except catalog.Problem as problem:
        return str(problem), False


def check(args):
    """Print what is wrong with each step of a job. Exit with 1 if something is."""
    steps = read(args.name)
    os.chdir(str(Path.home()))
    wrong = 0
    for step in steps:
        problem, preview = mistake(step)
        if problem:
            wrong += 1
            say(f"line {step.number}: {step.line}\n  WRONG: {problem}")
        elif preview:
            say(f"line {step.number}: {step.line}\n  Note: this only shows a preview. Add --apply to make the changes.")
        else:
            say(f"line {step.number}: {step.line}\n  OK")
    if wrong:
        sys.exit(f"{wrong} of {len(steps)} step(s) can't run.")
    say(f"All {len(steps)} step(s) can run.")


@contextlib.contextmanager
def only_one(name):
    """Refuse to run a job that is still running. Yields the lock, which the system frees once nobody holds it."""
    with open(LOGS / f"{name}.lock", "a") as file:
        try:
            if fcntl:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except (BlockingIOError, PermissionError):
            raise catalog.Problem(f"the job {name} is still running") from None
        yield file


class Log:
    """Writes the output of a job to its log, and to the terminal unless it is quiet."""

    def __init__(self, path, quiet):
        """Open the log after what is in it already."""
        self.path, self.quiet = path, quiet
        if path.exists() and path.stat().st_size > LONGEST_LOG:
            os.replace(path, path.with_suffix(".old.log"))
        self.file = open(path, "ab", opener=lambda name, flags: os.open(name, flags, 0o600))
        self.start = self.file.seek(0, os.SEEK_END)

    def write(self, data):
        """Add bytes to the log right away, so that it can be read while the job runs."""
        self.file.write(data)
        self.file.flush()
        if not self.quiet:
            self.print(data)

    def line(self, text):
        """Add one line of text."""
        self.write(text.encode("utf-8", "backslashreplace") + b"\n")

    def print(self, data):
        """Copy bytes to the terminal. If nobody reads the output any more, carry on without it."""
        try:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        except OSError:
            mute()

    def close(self, failed):
        """Close the log. A quiet job that failed prints all of this run now, so that cron can mail it."""
        self.file.close()
        if self.quiet and failed:
            with open(self.path, "rb") as file:
                file.seek(self.start)
                self.print(file.read())


def stop(process, log):
    """End a script, and give it time to remove its unfinished files."""
    # After Ctrl+C, the script got that too and is cleaning up already. After a kill, only this program knows.
    for seconds, action in ((2, process.terminate), (WAIT_SECONDS, process.kill), (None, process.kill)):
        try:
            log.write(process.communicate(timeout=seconds)[0])
            return
        except (subprocess.TimeoutExpired, KeyboardInterrupt):  # being told twice means hurry, not leave it running
            action()


def run_step(step, log, lock):
    """Run one step, and return its exit code."""
    try:
        arguments = step.arguments()
    except catalog.Problem as problem:
        log.line(f"Error: {problem}")
        return 1
    try:
        preview = step.script.previews and only_previews(step, understand(step, arguments)[1])
    except catalog.Problem:
        preview = False  # the script explains by itself what is wrong
    # Text arrives as soon as it is printed, and as UTF-8 also on Windows.
    environment = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    # The script holds the lock too. If the job is killed, it can't start again beside a script that is still running.
    shared = {} if os.name == "nt" else {"pass_fds": (lock.fileno(),)}
    process = subprocess.Popen([sys.executable, str(step.script.path), *arguments], env=environment,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **shared)
    try:
        while True:
            data = process.stdout.read1(65536)
            if not data:
                break
            log.write(data)
        code = process.wait()
    except BaseException:
        stop(process, log)
        raise
    process.stdout.close()
    if preview and code == 0:
        log.line("Note: this step only showed a preview. Add --apply to its line to make the changes.")
    return code


def run_job(args):
    """Run every step of a job in order. Exit with 1 if one failed, also if it had "try" in front."""
    steps = read(args.name)  # all of it first, so that a typing mistake can't stop the job halfway
    private_folder(LOGS)
    os.chdir(str(Path.home()))  # cron starts there as well, so a job always means the same files
    with only_one(args.name) as lock:
        log = Log(LOGS / f"{args.name}.log", args.quiet)
        failed, ended = [], False
        try:
            log.line(f"=== {args.name}, {time.strftime('%Y-%m-%d %H:%M:%S')}")
            for index, step in enumerate(steps, 1):
                log.line(f"--- {index} of {len(steps)}: {step.line}")
                began = time.monotonic()
                code = run_step(step, log, lock)
                log.line(f"--- {'done' if code == 0 else f'FAILED with code {code}'}, "
                         f"{time.monotonic() - began:.0f} s")
                if code:
                    failed.append(step.script.name)
                    if not step.may_fail:
                        if index < len(steps):
                            log.line(f"The other {len(steps) - index} step(s) were skipped.")
                        break
            log.line(f"=== {args.name}: {'FAILED: ' + ', '.join(failed) if failed else 'everything worked'}")
            ended = True
        except KeyboardInterrupt:
            log.line(f"=== {args.name}: stopped")
            raise
        finally:
            log.close(failed or not ended)
    if failed:
        sys.exit(1)


def show_log(args):
    """Print the part of the log that belongs to the last run."""
    job_file(args.name)
    try:
        text = (LOGS / f"{args.name}.log").read_bytes().decode("utf-8", "replace")
    except FileNotFoundError:
        raise catalog.Problem(f"the job {args.name} hasn't run yet") from None
    start = text.rfind(f"\n=== {args.name}, ") + 1
    say(text[start:].replace("\r\n", "\n").rstrip())


def for_cmd(command):
    """Return a list of words as one line that can be pasted into cmd, the Windows command prompt."""
    result, quoted = "", False
    for char in subprocess.list2cmdline(command):
        # cmd doesn't know \" for a quote inside quotes. It ends the quotes there, and then & would end the command.
        if char == '"':
            quoted = not quoted
        elif not quoted and char in "&|<>^":
            result += "^"
        result += char
    return result


def schedule(args):
    """Print how to run a job every day. Changes nothing, because the schedule is the system's."""
    read(args.name)
    hour, minute = args.time
    command = [sys.executable, str(catalog.ROOT / "helpful.py"), "job", "run", args.name, "--quiet"]
    if os.name == "nt":
        inner = subprocess.list2cmdline(command)
        say("Paste this into a command prompt (cmd, not PowerShell). The job then runs every day while you are signed in:\n")
        say("  " + for_cmd(["schtasks", "/Create", "/TN", f"helpful {args.name}", "/SC", "DAILY",
                            "/ST", f"{hour:02}:{minute:02}", "/TR", inner]))
        return
    line = " ".join(map(shlex.quote, command)).replace("%", r"\%")  # cron takes a % for a new line
    say('Open your schedule with "crontab -e" and add this line. The job then runs every day:\n')
    say(f"  {minute} {hour} * * * {line}")
    say("\nIt prints only if something fails, and cron mails you that if the computer can send mail."
        f'\n"helpful job log {args.name}" always shows the last run.')
