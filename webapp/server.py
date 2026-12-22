#!/usr/bin/env python3
"""Run the scripts from a web browser, on this computer or from others on the same network."""
import argparse
import errno
import getpass
import hashlib
import hmac
import json
import logging
import math
import os
import re
import secrets
import shlex
import signal
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from codecs import getincrementaldecoder
from datetime import datetime, timezone
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import openapi
from metrics import Metrics
from tokens import DamagedTokens, Tokens, write_private

from toolkit import VERSION, logs

WINDOWS = os.name == "nt"
PASSWORD_FILE = Path.home() / ".config" / "helpful-scripts" / "web-password.json"
TOKENS_FILE = "web-tokens.json"  # in the same folder as the password
PATH_KINDS = {"file", "folder", "new_folder", "any", "save"}
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/api/docs": ("api.html", "text/html; charset=utf-8"),
    "/api/docs.js": ("api.js", "text/javascript; charset=utf-8"),
    "/api/docs.css": ("api.css", "text/css; charset=utf-8"),
    "/api/swagger-ui-bundle.js": ("swagger/swagger-ui-bundle.js", "text/javascript; charset=utf-8"),
    "/api/swagger-ui.css": ("swagger/swagger-ui.css", "text/css; charset=utf-8"),
}
# What the API can do. openapi.py describes each of these, and a test compares the two.
API = openapi.BASE
ROUTES = [(method, re.compile(API + re.sub(r"{(\w+)}", r"(?P<\1>\\w+)", path)), name) for method, path, name in (
    ("GET", "/health", "health"),
    ("POST", "/session", "sign_in"),
    ("DELETE", "/session", "sign_out"),
    ("GET", "/info", "info"),
    ("GET", r"/openapi\.json", "description"),
    ("GET", "/metrics", "metrics"),
    ("GET", "/scripts", "list_scripts"),
    ("GET", "/scripts/{script}", "show_script"),
    ("POST", "/scripts/{script}/runs", "start_run"),
    ("GET", "/runs", "list_runs"),
    ("GET", "/runs/{run}", "show_run"),
    ("DELETE", "/runs/{run}", "forget_run"),
    ("GET", "/runs/{run}/events", "follow_run"),
    ("GET", "/runs/{run}/results/{number}", "show_result"),
    ("POST", "/runs/{run}/apply", "apply_run"),
    ("POST", "/runs/{run}/stop", "stop_run"),
    ("POST", "/files", "list_files"),
)]
WITHOUT_SIGNING_IN = {"health", "sign_in"}
WITHOUT_BODY = {"apply_run", "stop_run"}  # these need no JSON
# The page may load only its own files, and no other site may show it in a frame.
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "img-src 'self' data:; media-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
# Swagger UI sets styles from its code, and has pictures in its style sheet.
DOCS_HEADERS = {**HEADERS, "Content-Security-Policy": HEADERS["Content-Security-Policy"].replace(
    "style-src 'self'", "style-src 'self' 'unsafe-inline'")}
# What browsers can show without running anything in it. Everything else is only offered as a download.
SHOWN = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp",
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4", ".opus": "audio/ogg", ".ogg": "audio/ogg", ".flac": "audio/flac", ".wav": "audio/wav",
}
# A result comes from a file that anyone could have made, so a browser must never treat it as a page.
RESULT_HEADERS = {**HEADERS, "Content-Security-Policy": "default-src 'none'; sandbox; frame-ancestors 'none'",
                  "Cross-Origin-Resource-Policy": "same-origin"}
MOST_RESULTS = 1000  # files listed for a run
LONGEST_REQUEST = 1_000_000  # bytes
LONGEST_OUTPUT = 400_000  # characters of a script's output to keep
MOST_RUNNING = 4  # scripts at the same time
MOST_REMEMBERED = 50  # finished runs
MOST_LISTED = 5000  # files shown for a folder
SESSION_HOURS = 12
SHORTEST_PASSWORD = 10
GUESSES = 5  # wrong passwords from one address per minute
STOP_SECONDS = 10  # how long a script may take to clean up when it is stopped
MOST_FOLLOWERS = 32  # requests at the same time for live output, because each one keeps a thread
FOLLOW_SECONDS = 0.2  # how often live output is sent
log = logging.getLogger("helpful.web")


class Refused(Exception):
    """A request that can't be carried out. Holds a message for the user and an HTTP status."""

    def __init__(self, message, status=400):
        """Keep the status next to the message."""
        super().__init__(message)
        self.status = status


# --- Passwords ---

def scramble(password, salt):
    """Return the scrypt hash of a password, which is slow on purpose so that guessing takes long."""
    return hashlib.scrypt(password.encode("utf-8", "surrogatepass"), salt=salt, n=2 ** 14, r=8, p=1)


def new_password():
    """Return a random password that is easy to type. It leaves out characters that look alike."""
    letters = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(letters) for _ in range(4)) for _ in range(4))


def save_password(path, password):
    """Store the hash of a password in a file that only this user can read."""
    salt = secrets.token_bytes(16)
    write_private(path, {"salt": salt.hex(), "hash": scramble(password, salt).hex()})


def load_password(path):
    """Return (salt, hash) from the password file. Exit with a message if it is damaged."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return bytes.fromhex(data["salt"]), bytes.fromhex(data["hash"])
    except (ValueError, KeyError, TypeError):
        sys.exit(f"Error: {path} is damaged. Run this again with --set-password")


def ask_password():
    """Ask for a new password on the terminal, twice. An empty one means a random one, which is printed."""
    first = getpass.getpass(f"New password, at least {SHORTEST_PASSWORD} characters (empty for a random one): ")
    if not first:
        password = new_password()
        print(f"Password: {password}")
        return password
    if len(first) < SHORTEST_PASSWORD:
        sys.exit(f"Error: the password needs at least {SHORTEST_PASSWORD} characters")
    if getpass.getpass("The same password again: ") != first:
        sys.exit("Error: the passwords are different")
    return first


class Doorkeeper:
    """Checks passwords and remembers who is signed in. Restarting the server signs everybody out."""

    def __init__(self, salt, expected):
        """Take what load_password returns."""
        self.salt, self.expected = salt, expected
        self.sessions = {}  # hash of the token: when it ends
        self.wrong = {}  # address: times of wrong passwords
        self.lock = threading.Lock()

    def sign_in(self, password, address):
        """Return a new session token. Raise Refused for a wrong password, or after too many of them."""
        # One at a time, because each check takes 16 MB of memory.
        with self.lock:
            now = time.monotonic()
            self.wrong = {who: recent for who, times in self.wrong.items()
                          if (recent := [when for when in times if now - when < 60])}
            if len(self.wrong.get(address, ())) >= GUESSES:
                raise Refused("Too many wrong passwords. Wait a minute and try again.", 429)
            if not hmac.compare_digest(scramble(password, self.salt), self.expected):
                self.wrong.setdefault(address, []).append(now)
                raise Refused("That password isn't right.", 403)
            token = secrets.token_urlsafe(32)
            self.sessions = {key: end for key, end in self.sessions.items() if end > now}
            self.sessions[self.key(token)] = now + SESSION_HOURS * 3600
            return token

    @staticmethod
    def key(token):
        """Sessions are stored by hash, so that looking one up doesn't give away how much of a guess is right."""
        return hashlib.sha256(token.encode("utf-8", "replace")).digest()

    def knows(self, token):
        """Tell whether this token belongs to someone who is signed in."""
        return self.sessions.get(self.key(token), 0) > time.monotonic()

    def sign_out(self, token):
        """Forget a session."""
        self.sessions.pop(self.key(token), None)


# --- Folders ---

def inside(path, folder):
    """Tell whether path is folder or something in it."""
    return path == folder or folder in path.parents


class Folders:
    """The folders that the web app may use. Everything else is refused."""

    def __init__(self, allowed, private=()):
        """allowed and private are lists of paths. Nothing in private may be used, even inside an allowed folder."""
        self.allowed = [Path(folder).resolve() for folder in allowed]
        self.private = [Path(folder).resolve() for folder in private]

    def check(self, text):
        """Return the real path for text from a browser. Raise Refused if it is outside the allowed folders.

        Hidden files and folders are refused too, because those hold settings and keys such as .ssh.
        """
        refused = Refused(f"This is outside the folders that the web app may use: {text}", 403)
        if not isinstance(text, str) or not text or "\0" in text:
            raise Refused("Choose a file or folder.")
        # Look at the text first. On Windows, only asking about a path such as \\server\share contacts that server.
        plain = Path(os.path.normpath(text))
        if not any(inside(plain, folder) for folder in self.allowed):
            # "Copy as path" on Windows adds quotes, and copied text often begins with a space.
            plain = Path(os.path.normpath(text.strip().strip('"')))
        if not any(inside(plain, folder) for folder in self.allowed):
            raise refused
        try:
            path = plain.resolve()  # follows links, which could lead anywhere
        except (OSError, RuntimeError, ValueError):
            raise refused from None
        homes = [folder for folder in self.allowed if inside(path, folder)]
        if not homes or any(inside(path, folder) for folder in self.private):
            raise refused
        if all(any(part.startswith(".") for part in path.relative_to(folder).parts) for folder in homes):
            raise Refused(f"Hidden files and folders can't be used here: {text}", 403)
        return path

    def list(self, text, words=""):
        """Return what is in a folder, for the file chooser. Leaves out whatever check would refuse.

        Only names that contain words are listed, so that every file can be found in a folder with too many to show.
        """
        if not text:
            return {"path": "", "parent": None, "cut": False, "entries": [
                {"name": str(folder), "path": str(folder), "folder": True} for folder in self.allowed]}
        folder = self.check(text)
        words = words.strip().lower() if isinstance(words, str) else ""
        entries = []
        try:
            with os.scandir(folder) as found:
                for entry in found:
                    if words not in entry.name.lower():
                        continue
                    try:
                        info = entry.stat()
                        if entry.is_symlink():
                            self.check(entry.path)
                        # Windows marks hidden files with a 2 instead of a dot.
                        if (entry.name.startswith(".") or getattr(info, "st_file_attributes", 0) & 2
                                or Path(entry.path) in self.private):
                            continue
                        is_folder = entry.is_dir()
                    except (OSError, Refused):
                        continue
                    entries.append({"name": entry.name, "path": entry.path, "folder": is_folder,
                                    "size": info.st_size, "changed": info.st_mtime})
        except OSError as error:
            raise Refused(f"Can't open {folder}: {error.strerror}") from None
        entries.sort(key=lambda item: (not item["folder"], item["name"].casefold()))
        top = folder in self.allowed
        return {"path": str(folder), "parent": "" if top else str(folder.parent),
                "cut": len(entries) > MOST_LISTED, "entries": entries[:MOST_LISTED]}


# --- Running scripts ---

def number_text(value):
    """Return a number from JSON as it is typed on the command line, so 720.0 becomes 720. Leave the rest alone."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return value
    return str(int(value)) if value == int(value) else repr(value)


def build_arguments(script, values, folders):
    """Turn the options of a request into command-line arguments. Raise Refused for anything that isn't allowed.

    The script itself still checks things such as numbers, so its own messages explain those.
    """
    if not isinstance(values, dict):
        raise Refused("The options have to be a JSON object.")
    options = {option["name"]: option for option in script["options"]}
    if set(values) - set(options):
        raise Refused(f"{script['id']} has no option {sorted(set(values) - set(options))[0]!r}")
    if values.get("apply"):
        raise Refused("Look at the preview first, and then apply that.")
    flags, positional = [], []
    for name, option in options.items():
        given = values.get(name)
        if option["kind"] == "flag":
            if given not in (None, True, False):
                raise Refused(f"{name} must be on or off")
            if given:
                flags.append(option["flag"])
            continue
        several = option["many"] or option["repeat"]
        given = [] if given is None else given if several else [given]
        if option["kind"] in ("number", "time", "choice") and isinstance(given, list):
            given = [number_text(item) for item in given]
        if not isinstance(given, list) or not all(isinstance(item, str) and "\0" not in item for item in given):
            raise Refused(f"{name} isn't valid")
        # An empty text can be on purpose, such as to remove part of every name.
        if option["flag"] or option["kind"] != "text":
            given = [item for item in given if item]
        if option["required"] and not given:
            missing = {"file": "Choose a file first.", "any": "Choose a file or folder first.",
                       "folder": "Choose a folder first.", "new_folder": "Choose a folder first."}
            raise Refused(missing.get(option["kind"], f"Fill in {option['name'].replace('_', ' ')}."))
        if option["kind"] in PATH_KINDS:
            given = [str(folders.check(item)) for item in given]
        if option["flag"]:
            # In one piece, so that a value can't be taken for another option.
            flags += [f"{option['flag']}={item}" for item in given]
        else:
            positional += given
    if "--" in positional and sys.version_info < (3, 13):
        raise Refused("Two dashes can't be used by themselves here. Turn on regex and use -{2} instead.")
    return [*flags, "--", *positional] if positional else flags


class Results:
    """The files that one run has made. The script writes their names into a list, which only it and this know of."""

    def __init__(self, folders):
        """folders checks every name, because a script can also write where the web app may not read."""
        self.folders, self.found = folders, []
        place, self.list = tempfile.mkstemp(prefix="helpful-results-")
        os.close(place)

    def collect(self):
        """Read the list once the script is over, and remove it."""
        try:
            lines = Path(self.list).read_text(encoding="ascii", errors="replace").splitlines()
        except OSError:
            lines = []
        self.forget_list()
        for line in dict.fromkeys(lines):
            try:
                path = self.folders.check(json.loads(line))
                if path.is_file() and len(self.found) < MOST_RESULTS:
                    self.found.append((path, path.stat().st_size))
            except (ValueError, OSError, Refused):
                pass  # half a line from a script that was ended, or a file that nobody may see

    def forget_list(self):
        """Remove the list."""
        try:
            os.unlink(self.list)
        except OSError:
            pass

    def describe(self):
        """Return what the API says about each file."""
        return [{"number": number, "name": path.name, "path": str(path), "size": size,
                 "type": SHOWN.get(path.suffix.lower())} for number, (path, size) in enumerate(self.found)]

    def open(self, number):
        """Return (path, open file). Raise Refused if it is gone, or no longer in a folder that may be used."""
        if not number.isdecimal() or len(number) > 6 or int(number) >= len(self.found):
            raise Refused("This run has no such result.", 404)
        path = self.found[int(number)][0]
        # Checked again, because something else can be in its place by now, such as a link.
        if self.folders.check(str(path)) != path or not path.is_file():
            raise Refused(f"{path.name} is no longer there.", 404)
        return path, path.open("rb")


class Job:
    """One run of a script."""

    def __init__(self, script, values, arguments, folders, applies=False, ended=lambda job: None):
        """Start the script. Raise Refused if that fails. ended is called with this run when it is over."""
        self.id = secrets.token_hex(8)
        self.script, self.values, self.arguments, self.applies = script, values, arguments, applies
        self.started, self.ended = time.time(), None
        self.code, self.stopped, self.applied, self.when_ended = None, False, None, ended
        self.text, self.left_out, self.tail = "", 0, ""
        path = ROOT / "scripts" / script["category"] / f"{script['id']}.py"
        shown = ["python" if WINDOWS else "python3", str(path.relative_to(ROOT)), *arguments]
        self.command = subprocess.list2cmdline(shown) if WINDOWS else " ".join(map(shlex.quote, shown))
        # Text arrives as soon as it is printed, and as UTF-8 also on Windows.
        self.results = Results(folders)
        environment = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
                       "HELPFUL_RESULTS": self.results.list}
        wrapper = [str(HERE / "run_on_windows.py")] if WINDOWS else []
        # A group of its own, so that stopping it also reaches ffmpeg, and not this server.
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
        try:
            self.process = subprocess.Popen([sys.executable, *wrapper, str(path), *arguments], cwd=str(ROOT),
                                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, env=environment, **group)
        except (OSError, ValueError) as error:
            self.results.forget_list()
            # Windows allows about 32,000 characters in a command, and calls this error 206.
            if getattr(error, "winerror", None) == 206 or getattr(error, "errno", None) == errno.E2BIG:
                raise Refused("These are too many files for one run. Choose fewer, and run it again for the rest.") \
                    from None
            raise Refused(f"The script couldn't be started: {error}") from None
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        """Collect the output until the script ends. Of very long output, only the start and the end are kept."""
        decoder = getincrementaldecoder("utf-8")("replace")
        while True:
            data = self.process.stdout.read1(65536)
            new = decoder.decode(data, final=not data).replace("\r", "")
            room = LONGEST_OUTPUT - len(self.text)
            self.text += new[:room]
            if new[room:]:
                self.left_out += len(new) - room
                self.tail = (self.tail + new[room:])[-2000:]
            if not data:
                break
        self.process.stdout.close()
        code = self.process.wait()
        if self.tail:
            skipped = self.left_out - len(self.tail)
            self.text += (f"\n\n[{skipped:,} characters left out]\n\n" if skipped else "") + self.tail
        self.results.collect()
        self.code, self.ended = code, time.time()
        self.when_ended(self)

    @property
    def status(self):
        """One of running, stopped, done and failed."""
        if self.ended is None:
            return "running"
        return "stopped" if self.stopped else "failed" if self.code else "done"

    @property
    def can_apply(self):
        """Tell whether this was a preview whose changes can now be made."""
        # Exit code 1 doesn't rule it out, because prune_backups also uses that for a backup that it can't open.
        return (not self.applies and not self.applied and self.status in ("done", "failed")
                and any(option["name"] == "apply" for option in self.script["options"])
                and re.search("^Preview only: (?!0 )", self.text, re.M) is not None)

    def stop(self):
        """Ask the script to stop and clean up. End it by force if it doesn't."""
        if self.ended is not None:
            return
        self.stopped = True
        try:
            if WINDOWS:
                self.process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(self.process.pid, signal.SIGTERM)
        except OSError:
            pass  # it just ended, or there is no console to send Ctrl+Break through
        threading.Thread(target=self.force, daemon=True).start()

    def force(self):
        """End the script and its ffmpeg if they are still there after a while."""
        self.reader.join(STOP_SECONDS)
        if self.ended is not None:
            return
        if WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.process.pid)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except OSError:
                pass

    @property
    def seconds(self):
        """How long it has been running, or how long it took."""
        return (self.ended or time.time()) - self.started

    def summary(self):
        """Return what the list of runs shows."""
        return {"id": self.id, "script": self.script["id"], "status": self.status, "started": moment(self.started),
                "seconds": round(self.seconds, 3), "applies": self.applies}

    def details(self, start=0):
        """Return everything about the run, with the output from character start."""
        # The status is read first. If the script ends in between, the page asks once more.
        summary, applies, text = self.summary(), self.can_apply, self.text
        return {**summary, "exit_code": self.code, "options": self.values, "command": self.command,
                "applied_by": self.applied, "can_apply": applies, "results": self.results.describe() if summary["status"] != "running" else [],
                "output": text[start:], "length": len(text)}


def moment(seconds):
    """Return a time in the form that JSON usually has, such as 2026-01-31T12:00:00Z."""
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Runner:
    """Starts scripts and remembers the last ones."""

    def __init__(self, scripts, folders):
        """scripts is the list from describe.py."""
        self.scripts = {script["id"]: script for script in scripts}
        self.folders = folders
        self.metrics = Metrics()
        self.jobs = {}
        self.lock = threading.RLock()  # apply holds it while it calls add

    def add(self, *job, **options):
        """Start a Job and remember it. Raise Refused if too many are running."""
        with self.lock:
            if sum(job.ended is None for job in self.jobs.values()) >= MOST_RUNNING:
                raise Refused(f"{MOST_RUNNING} scripts are running already. Wait for one to finish, or stop one.", 429)
            started = Job(*job, self.folders, **options, ended=self.ended)
            self.jobs[started.id] = started
            finished = [job.id for job in self.jobs.values() if job.ended is not None]
            for old in finished[:max(0, len(finished) - MOST_REMEMBERED)]:
                del self.jobs[old]
            return started

    def ended(self, job):
        """Count a run that is over, and log it."""
        name = job.script["id"]
        self.metrics.add("helpful_runs_total", script=name, result=job.status)
        self.metrics.add("helpful_run_seconds_total", job.seconds, script=name)
        logs.event(log, logging.INFO if job.status in ("done", "stopped") else logging.WARNING, f"run {job.status}",
                   run=job.id, script=name, exit_code=job.code, seconds=round(job.seconds, 2))

    def script(self, name):
        """Return the description of a script. Raise Refused if there is none with this name."""
        try:
            return self.scripts[name]
        except KeyError:
            raise Refused("There is no such script.", 404) from None

    def start(self, name, values):
        """Run a script with the given options. One that can change files only shows a preview."""
        script = self.script(name)
        return self.add(script, values, build_arguments(script, values, self.folders))

    def apply(self, preview):
        """Make the changes that a preview showed, with exactly the same options."""
        with self.lock:  # or two requests at the same moment would both apply it
            if not preview.can_apply:
                raise Refused("There is no preview to apply. Run the preview again.", 409)
            arguments = build_arguments(preview.script, preview.values, self.folders)
            job = self.add(preview.script, preview.values, ["--apply", *arguments], applies=True)
            preview.applied = job.id
            return job

    def find(self, name):
        """Return the Job with this id. Raise Refused if it is gone."""
        try:
            return self.jobs[name]
        except KeyError:
            raise Refused("This run is no longer remembered.", 404) from None

    def forget(self, name):
        """Remove a run that is over from the list. Raise Refused if it is still running."""
        with self.lock:
            if self.find(name).ended is None:
                raise Refused("This run isn't over yet. Stop it first.", 409)
            del self.jobs[name]

    def running(self):
        """Return how many scripts are running."""
        return sum(job.ended is None for job in list(self.jobs.values()))

    def recent(self):
        """Return a summary of every run, the newest first."""
        return [job.summary() for job in reversed(list(self.jobs.values()))]

    def stop_all(self):
        """Stop everything, and wait until the scripts have cleaned up."""
        running = [job for job in list(self.jobs.values()) if job.ended is None]
        for job in running:
            job.stop()
        for job in running:
            job.reader.join(STOP_SECONDS + 5)


# --- Web server ---

class Server(ThreadingHTTPServer):
    """The web server, with everything that its requests need."""

    daemon_threads = True
    # On Windows, this setting would let two servers use the same port at once.
    allow_reuse_address = not WINDOWS

    def __init__(self, address, runner, doorkeeper, tokens):
        """Start listening on address, a pair of an IP address and a port."""
        self.runner, self.doorkeeper, self.tokens = runner, doorkeeper, tokens
        self.followers = threading.BoundedSemaphore(MOST_FOLLOWERS)
        self.description = json.dumps(openapi.describe_api(list(runner.scripts.values()))).encode()
        super().__init__(address, Handler)

    def server_bind(self):
        """Do the same as HTTPServer, but without looking up this computer's name, which can take long."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        """Ignore browsers that leave before they have the whole answer. Report anything else."""
        if not isinstance(sys.exc_info()[1], (ConnectionError, socket.timeout)):
            super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    """Answers one request."""

    server_version, sys_version = "helpful-scripts", ""
    timeout = 30  # seconds for a silent connection
    query = ""
    status = 0  # of the answer
    who = None  # "password", or the name of a token
    read_only = False

    def log_message(self, *_args):
        """Leave out what http.server would print. log says what matters."""

    def log(self, message, level=logging.INFO, **details):
        """Log what someone did, with their address and the number that the answer has too."""
        logs.event(log, level, message, address=self.client_address[0], token=self.who if self.who != "password" else None,
                   request=self.request_id, **details)

    def send_response(self, code, message=None):
        """Start an answer, and remember its status for the log."""
        self.status = code
        super().send_response(code, message)

    def start_answer(self, status, kind, headers=(), usual=None):
        """Send everything that comes before the content. usual replaces the headers that every answer has."""
        self.send_response(status)
        usual = usual or (DOCS_HEADERS if self.path.partition("?")[0] == "/api/docs" else HEADERS)
        for name, value in [*usual.items(), *headers]:
            self.send_header(name, value)
        self.send_header("X-Request-ID", self.request_id)
        if kind:
            self.send_header("Content-Type", kind)

    def send(self, status, body, kind="application/json", headers=()):
        """Send a whole answer."""
        self.start_answer(status, kind, headers)
        if status != 204:  # which means that there is no content
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def respond(self):
        """Answer any request. Afterwards, count it and log it."""
        self.request_id = secrets.token_hex(6)
        began = time.monotonic()
        path, _, self.query = self.path.partition("?")
        try:
            if self.command == "GET" and path in PAGES:
                name, kind = PAGES[path]
                self.send(200, (HERE / "static" / name).read_bytes(), kind)
            else:
                self.answer(path)
        finally:
            seconds = time.monotonic() - began
            metrics = self.server.runner.metrics
            metrics.add("helpful_http_requests_total", method=self.command, status=self.status)
            if not path.endswith("/events"):
                metrics.add("helpful_http_request_seconds_total", seconds, method=self.command)
            self.log("request", logging.DEBUG, method=self.command, path=path, status=self.status,
                     milliseconds=round(seconds * 1000, 1))

    do_GET = do_POST = do_DELETE = do_PUT = do_PATCH = respond

    def answer(self, path):
        """Carry out a request to the API, or explain why it is refused."""
        self.extra = []  # headers
        try:
            name, parts, allowed = self.find_route(path)
            data = self.read_request(not name or name in WITHOUT_BODY) if self.command != "GET" else {}
            if name not in WITHOUT_SIGNING_IN:
                self.need_access(name)
            if allowed and not name:
                self.extra.append(("Allow", ", ".join(allowed)))
                raise Refused(f"This address doesn't know {self.command}, only {' and '.join(allowed)}.", 405)
            if not name:
                raise Refused("There is nothing here.", 404)
            result = getattr(self, name)(data, **parts)
        except Refused as error:
            self.explain(error.status, str(error))
        except DamagedTokens as error:
            self.explain(500, str(error))
        except OSError as error:
            if isinstance(error, (ConnectionError, socket.timeout)):
                raise  # nobody is listening any more
            self.explain(500, f"That didn't work: {error}")
        else:
            if result is not None:
                status, content = result
                self.send(status, b"" if content is None else json.dumps(content).encode(), headers=self.extra)

    def explain(self, status, detail):
        """Send an error in the form of RFC 9457, which many programs understand."""
        problem = {"type": "about:blank", "title": self.responses[status][0], "status": status, "detail": detail,
                   "request_id": self.request_id}
        if status >= 500:
            self.log(detail, logging.ERROR)
        self.send(status, json.dumps(problem).encode(), "application/problem+json", self.extra)

    def find_route(self, path):
        """Return (name, values from the path, methods that the path knows). The name is None if nothing fits."""
        allowed = []
        for method, pattern, name in ROUTES:
            match = pattern.fullmatch(path)
            if match and method == self.command:
                return name, match.groupdict(), []
            if match:
                allowed.append(method)
        return None, {}, allowed

    # Who is asking

    @property
    def cookie(self):
        """The name of the session cookie. Browsers share cookies between ports, so the port is part of it."""
        return f"helpful_scripts_{self.server.server_port}"

    def session(self):
        """Return the session that the browser sent, or an empty text."""
        try:
            return SimpleCookie(self.headers.get("Cookie", ""))[self.cookie].value
        except (KeyError, CookieError):
            return ""

    def need_access(self, name=""):
        """Raise Refused unless this browser is signed in, or the program has a token that allows this."""
        kind, _, token = self.headers.get("Authorization", "").partition(" ")
        if kind.lower() == "bearer":
            found = self.server.tokens.find(token.strip())
            if not found:
                self.extra.append(("WWW-Authenticate", 'Bearer error="invalid_token"'))
                raise Refused("This access token isn't valid.", 401)
            self.who, self.read_only = found
        elif self.server.doorkeeper.knows(self.session()):
            self.who = "password"
        else:
            self.extra.append(("WWW-Authenticate", "Bearer"))
            raise Refused("Sign in first.", 401)
        # Listing a folder only looks at it. It isn't a GET, because addresses end up in logs and histories.
        if self.read_only and self.command != "GET" and self.path.partition("?")[0] != f"{API}/files":
            raise Refused("This access token can only read.", 403)
        # Such a token is for watching the web app, and that needs nobody's pictures.
        if self.read_only and name == "show_result":
            raise Refused("This access token can't open results.", 403)

    def set_cookie(self, value, seconds):
        """Add a header with the session cookie. Scripts on a page can't read it, and other sites can't use it."""
        self.extra.append(("Set-Cookie",
                           f"{self.cookie}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={seconds}"))

    def read_request(self, may_be_empty=False):
        """Return the JSON object that came with the request. Raise Refused if another site sent it."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 <= length <= LONGEST_REQUEST or self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            raise Refused("The request is too long, or doesn't say how long it is.", 413)
        body = self.rfile.read(length)
        # Another site can make a browser send a form here, but not JSON, and the browser says where it comes from.
        origin = self.headers.get("Origin")
        if origin is not None and origin.partition("://")[2] != self.headers.get("Host"):
            raise Refused("This request came from another site.", 403)
        if not body and (self.command == "DELETE" or may_be_empty and "Content-Type" not in self.headers):
            return {}
        if self.headers.get_content_type() != "application/json":
            raise Refused("Send JSON, with the header Content-Type: application/json.", 415)
        if not body and may_be_empty:  # many programs name the type even if they send nothing
            return {}
        try:
            data = json.loads(body, parse_int=whole_number)
        except (ValueError, RecursionError):
            data = None
        if not isinstance(data, dict):
            raise Refused("The request has to be a JSON object.")
        return data

    def start_from(self):
        """Return the character from which the caller wants the output. A browser that lost the connection says it too."""
        text = self.headers.get("Last-Event-ID") or parse_qs(self.query).get("from", [""])[0]
        return int(text) if re.fullmatch(r"[0-9]{1,9}", text) else 0

    # What the API can do. Each returns (status, content), or None if it has sent the answer itself.

    def health(self, _data):
        """Say that the web app works. For programs that watch it, so it needs no password and gives nothing away."""
        return 200, {"status": "ok"}

    def sign_in(self, data):
        """Start a session for a browser."""
        try:
            token = self.server.doorkeeper.sign_in(str(data.get("password", "")), self.client_address[0])
        except Refused as error:
            self.server.runner.metrics.add("helpful_wrong_passwords_total")
            self.log("sign-in refused", logging.WARNING, reason=str(error))
            raise
        self.log("signed in")
        self.set_cookie(token, SESSION_HOURS * 3600)
        return 200, {"hours": SESSION_HOURS}

    def sign_out(self, _data):
        """End the session."""
        self.server.doorkeeper.sign_out(self.session())
        self.set_cookie("", 0)
        return 204, None

    def info(self, _data):
        """Say which computer this is, and what the web app allows."""
        return 200, {"version": VERSION, "computer": socket.gethostname(), "most_running": MOST_RUNNING,
                     "folders": [str(folder) for folder in self.server.runner.folders.allowed],
                     "read_only": self.read_only}

    def description(self, _data):
        """Send the OpenAPI description of all this."""
        self.send(200, self.server.description)

    def metrics(self, _data):
        """Send the counters for Prometheus."""
        runner = self.server.runner
        self.send(200, runner.metrics.text(runner.running()).encode(), "text/plain; version=0.0.4; charset=utf-8")

    def list_scripts(self, _data):
        """List every script with its options."""
        return 200, {"scripts": list(self.server.runner.scripts.values())}

    def show_script(self, _data, script):
        """Describe one script."""
        return 200, self.server.runner.script(script)

    def list_files(self, data):
        """List a folder."""
        return 200, self.server.runner.folders.list(data.get("path"), data.get("filter"))

    def started(self, job):
        """Log a new run, and return the answer about it."""
        self.log("run started", run=job.id, script=job.script["id"], command=job.command)
        self.extra.append(("Location", f"{API}/runs/{job.id}"))
        return 201, job.details()

    def start_run(self, data, script):
        """Start a script."""
        return self.started(self.server.runner.start(script, data))

    def list_runs(self, _data):
        """List the runs that are remembered."""
        return 200, {"runs": self.server.runner.recent()}

    def show_run(self, _data, run):
        """Describe one run, with its output."""
        return 200, self.server.runner.find(run).details(self.start_from())

    def apply_run(self, _data, run):
        """Make the changes that a preview showed."""
        runner = self.server.runner
        return self.started(runner.apply(runner.find(run)))

    def stop_run(self, _data, run):
        """Stop a script."""
        job = self.server.runner.find(run)
        job.stop()
        self.log("run stopping", run=job.id, script=job.script["id"])
        return 202, job.details(self.start_from())

    def forget_run(self, _data, run):
        """Remove a run from the list."""
        self.server.runner.forget(run)
        return 204, None

    def show_result(self, _data, run, number):
        """Send a file that a run made, or the part of it that was asked for, which players need to jump around."""
        path, file = self.server.runner.find(run).results.open(number)
        with file:
            state = os.fstat(file.fileno())
            size, version = state.st_size, f'"{state.st_mtime_ns:x}-{state.st_size:x}"'
            # Someone who goes on with an old download gets the whole file if it has changed, and not two mixed halves.
            same = self.headers.get("If-Range", version) == version
            part = part_of(self.headers.get("Range", ""), size) if same else None
            first, last = part or (0, size - 1)
            kind = SHOWN.get(path.suffix.lower())
            way = "inline" if kind and parse_qs(self.query).get("download") != ["1"] else "attachment"
            headers = [("Accept-Ranges", "bytes"), ("ETag", version), ("Content-Length", str(last - first + 1)),
                       ("Content-Disposition", f"{way}; filename*=UTF-8''{quote(path.name, safe='', errors='replace')}")]
            if part and first > last:
                self.extra.append(("Content-Range", f"bytes */{size}"))
                raise Refused("The file isn't that long.", 416)
            if part:  # also if it is all of the file, because Safari expects this answer to every range
                headers.append(("Content-Range", f"bytes {first}-{last}/{size}"))
            self.start_answer(206 if part else 200, kind or "application/octet-stream", headers, RESULT_HEADERS)
            self.end_headers()
            file.seek(first)
            left = last - first + 1
            while left > 0:
                try:
                    data = file.read(min(left, 262_144))
                except OSError as error:  # an explanation can't be sent any more, because it would end up in the file
                    self.log(f"Can't read {path}: {error}", logging.ERROR)
                    break
                if not data:
                    break  # it became shorter in the meantime
                self.wfile.write(data)
                left -= len(data)

    def follow_run(self, _data, run):
        """Send the output of a run while it is printed, as server-sent events."""
        job, place = self.server.runner.find(run), self.start_from()
        if not self.server.followers.acquire(blocking=False):
            raise Refused("Too many programs are following runs already. Ask for the run itself instead.", 429)
        try:
            self.start_answer(200, "text/event-stream; charset=utf-8")
            self.end_headers()
            told = 0
            while True:
                # Read before the output, because all of it is there once the run is over.
                over = job.ended is not None
                details = job.details(place)
                output, place = details.pop("output"), details["length"]
                if output:
                    self.send_event("output", {"output": output, "length": place}, place)
                if over:
                    self.send_event("end", details)
                    return
                if time.monotonic() - told >= 1:  # this also notices when nobody is listening any more
                    self.need_access()
                    # Without what stays the same. With thousands of files, that would be a lot to send every second.
                    self.send_event("status", {name: value for name, value in details.items()
                                               if name not in ("options", "command")})
                    told = time.monotonic()
                time.sleep(FOLLOW_SECONDS)
        except (Refused, DamagedTokens):
            pass  # the session ended. The browser asks again, and then gets a proper answer.
        finally:
            self.server.followers.release()

    def send_event(self, kind, data, place=None):
        """Send one server-sent event. A browser that loses the connection repeats the last place that it got."""
        number = f"id: {place}\n" if place is not None else ""
        self.wfile.write(f"event: {kind}\n{number}data: {json.dumps(data)}\n\n".encode())


def part_of(header, size):
    """Return the first and the last byte that a Range header asks for, or None without a usable one.

    The first is after the last if the file isn't that long.
    """
    match = re.fullmatch(r"bytes=([0-9]{0,18})-([0-9]{0,18})", header.strip())
    if not match or not any(match.groups()) or not size:
        return None
    start, end = match.groups()
    if not start:  # the last so many bytes
        return (max(0, size - int(end)), size - 1) if int(end) else (size, size - 1)
    if end and int(end) < int(start):
        return None
    if int(start) >= size:
        return size, size - 1
    return int(start), min(int(end), size - 1) if end else size - 1


def whole_number(text):
    """Read a whole number from JSON. A very long one becomes a float.

    Python 3.8 needs many seconds for one with a million digits, and no other request is answered meanwhile. Anyone
    could send one without signing in. Reading it as a float takes no time.
    """
    return int(text) if len(text) < 20 else float(text)


# --- Starting ---

def folder_argument(text):
    """Argparse type for a folder that the web app may use."""
    path = Path(text)
    if not text or not path.is_dir():
        raise argparse.ArgumentTypeError(f"not a folder: {text}")
    path = path.resolve()
    if path == Path(path.anchor) and (not WINDOWS or path.drive.upper() == os.environ.get("SystemDrive", "C:").upper()):
        raise argparse.ArgumentTypeError("the whole system disk is too much. Choose folders on it")
    if inside(path, ROOT):
        raise argparse.ArgumentTypeError("the folder of the scripts themselves can't be used")
    return path


def port_argument(text):
    """Argparse type for a port. 0 picks a free one."""
    if not text.isdecimal() or int(text) > 65535:
        raise argparse.ArgumentTypeError(f"not a port: {text}")
    return int(text)


def read_scripts():
    """Return the list that describe.py makes. It runs by itself, because it loads every script."""
    result = subprocess.run([sys.executable, str(HERE / "describe.py")], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout.decode())


def change_tokens(args, tokens):
    """Make, list or remove an access token, and say what happened."""
    try:
        if args.new_token is not None:
            token = tokens.add(args.new_token, args.read_only)
            print(f"Token: {token}\nIt is shown only this once. Send it as the header: Authorization: Bearer {token}")
        elif args.remove_token is not None:
            tokens.remove(args.remove_token)
            print(f"Removed {args.remove_token}. It no longer works.")
        else:
            for name, token in tokens.read().items():
                print(f"{name}  {'read only' if token['read_only'] else 'full access'}, "
                      f"made {time.strftime('%Y-%m-%d', time.localtime(token.get('created', 0)))}")
    except ValueError as error:
        sys.exit(f"Error: {error}")


def network_address():
    """Return this computer's address on the local network, or None if it has none."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # an address for examples. UDP sends nothing when it connects.
            return probe.getsockname()[0]
        except OSError:
            return None


def in_wsl():
    """Tell whether this is Linux inside Windows, which other computers can't reach by default."""
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def interrupt(_signal, _frame):
    """Treat being ended by systemd or kill like Ctrl+C."""
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Ctrl+C stops the web app and the scripts it runs.")
    parser.add_argument("--folder", type=folder_argument, action="append", default=[], metavar="PATH",
                        help="a folder that the scripts may use, with all it contains; can be repeated")
    parser.add_argument("--lan", action="store_true", help="also accept other computers on the network")
    parser.add_argument("--port", type=port_argument, default=8765, help="default: 8765")
    parser.add_argument("--set-password", action="store_true", help="choose a new password and stop")
    parser.add_argument("--password-file", type=Path, default=PASSWORD_FILE, metavar="PATH",
                        help="where the password's hash is kept (default: in .config in your home folder)")
    tokens = parser.add_argument_group("access tokens for programs that use the API")
    change = tokens.add_mutually_exclusive_group()  # or one of them would be left out without a word
    change.add_argument("--new-token", metavar="NAME", help="make a token, print it once and stop")
    change.add_argument("--list-tokens", action="store_true", help="show the names of the tokens and stop")
    change.add_argument("--remove-token", metavar="NAME", help="make a token useless and stop")
    tokens.add_argument("--read-only", action="store_true", help="with --new-token: it can look, but not run scripts")
    logging_group = parser.add_argument_group("what is logged")
    logging_group.add_argument("--log-format", choices=logs.FORMATS, default="auto",
                               help="how it looks here (default: auto, which means in color on a terminal)")
    logging_group.add_argument("--log-level", choices=logs.LEVELS, default="info",
                               help="debug also shows every request (default: info)")
    logging_group.add_argument("--log-file", type=Path, metavar="PATH", help="also write it to a file, as JSON")
    args = parser.parse_args()
    if args.read_only and args.new_token is None:
        parser.error("--read-only only works with --new-token")
    sys.stdout.reconfigure(errors="backslashreplace")
    known = Tokens(args.password_file.with_name(TOKENS_FILE))
    try:
        if args.new_token is not None or args.list_tokens or args.remove_token is not None:
            change_tokens(args, known)
            return
        if args.set_password:
            save_password(args.password_file, ask_password())
            print("Saved. Restart the web app if it is running.")
            return
        if not args.folder:
            parser.error("give at least one --folder that the scripts may use")
        if not args.password_file.exists():
            password = new_password()
            save_password(args.password_file, password)
            print(f"Password: {password}\nIt is shown only this once. Choose your own with --set-password.\n")
        doorkeeper = Doorkeeper(*load_password(args.password_file))
        folders = Folders(args.folder, [ROOT, args.password_file.parent, *logs.names(args.log_file)])
        logs.set_up(log.name, args.log_format, args.log_level, args.log_file)
        known.read()  # so that a damaged file is noticed now
        runner = Runner(read_scripts(), folders)
        server = Server(("0.0.0.0" if args.lan else "127.0.0.1", args.port), runner, doorkeeper, known)
    except KeyboardInterrupt:
        sys.exit("Stopped.")
    except DamagedTokens as error:
        sys.exit(f"Error: {error}")
    except subprocess.CalledProcessError:
        sys.exit("Error: one of the scripts can't be loaded (see the message above)")
    except EOFError:
        sys.exit("Error: there is no terminal to type a password in")
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            sys.exit(f"Error: port {args.port} is in use, perhaps by a web app that is still running. "
                     "Stop that one, or choose another port with --port")
        sys.exit(f"Error: {error}")

    print(f"On this computer: http://localhost:{server.server_port}")
    if args.lan:
        print(f"On the network:   http://{network_address() or 'the address of this computer'}:{server.server_port}")
        if in_wsl():
            print("This is WSL, which other computers can't reach by default. Start it with Windows' own Python instead.")
    print(f"API:              http://localhost:{server.server_port}/api/docs")
    try:
        for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
            # nohup ignores SIGHUP on purpose, so leave that alone.
            if hasattr(signal, name) and signal.getsignal(getattr(signal, name)) != signal.SIG_IGN:
                signal.signal(getattr(signal, name), interrupt)
        # Last, because whoever waits for this line may stop the web app right after it.
        print(f"Folders: {', '.join(map(str, folders.allowed))}", flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()
    runner.stop_all()
    print("Stopped.")


if __name__ == "__main__":
    main()
