#!/usr/bin/env python3
"""Run the scripts from a web browser, on this computer or from others on the same network."""
import argparse
import errno
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import shlex
import signal
import socket
import socketserver
import subprocess
import sys
import threading
import time
from codecs import getincrementaldecoder
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WINDOWS = os.name == "nt"
PASSWORD_FILE = Path.home() / ".config" / "helpful-scripts" / "web-password.json"
PATH_KINDS = {"file", "folder", "new_folder", "any", "save"}
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
# The page may load only its own files, and no other site may show it in a frame.
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
LONGEST_REQUEST = 1_000_000  # bytes
LONGEST_OUTPUT = 400_000  # characters of a script's output to keep
MOST_RUNNING = 4  # scripts at the same time
MOST_REMEMBERED = 50  # finished runs
MOST_LISTED = 5000  # files shown for a folder
SESSION_HOURS = 12
SHORTEST_PASSWORD = 10
GUESSES = 5  # wrong passwords from one address per minute
STOP_SECONDS = 10  # how long a script may take to clean up when it is stopped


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
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.unlink(missing_ok=True)  # so that the permissions below are really used
    with open(partial, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
        json.dump({"salt": salt.hex(), "hash": scramble(password, salt).hex()}, file)
    os.replace(partial, path)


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

def build_arguments(script, values, folders):
    """Turn the values from a form into command-line arguments. Raise Refused for anything that isn't allowed.

    The script itself still checks things such as numbers, so its own messages explain those.
    """
    if not isinstance(values, dict):
        raise Refused("The form is damaged. Load the page again.")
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


class Job:
    """One run of a script."""

    def __init__(self, script, values, arguments, applies=False):
        """Start the script. Raise Refused if that fails."""
        self.id = secrets.token_hex(8)
        self.script, self.values, self.arguments, self.applies = script, values, arguments, applies
        self.started, self.ended = time.time(), None
        self.code, self.stopped, self.applied = None, False, None
        self.text, self.left_out, self.tail = "", 0, ""
        path = ROOT / "scripts" / script["category"] / f"{script['id']}.py"
        shown = ["python" if WINDOWS else "python3", str(path.relative_to(ROOT)), *arguments]
        self.command = subprocess.list2cmdline(shown) if WINDOWS else " ".join(map(shlex.quote, shown))
        # Text arrives as soon as it is printed, and as UTF-8 also on Windows.
        environment = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
        wrapper = [str(HERE / "run_on_windows.py")] if WINDOWS else []
        # A group of its own, so that stopping it also reaches ffmpeg, and not this server.
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
        try:
            self.process = subprocess.Popen([sys.executable, *wrapper, str(path), *arguments], cwd=str(ROOT),
                                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, env=environment, **group)
        except (OSError, ValueError) as error:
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
        self.code, self.ended = code, time.time()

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

    def summary(self):
        """Return what the list of runs shows."""
        return {"id": self.id, "script": self.script["id"], "status": self.status, "started": self.started,
                "seconds": (self.ended or time.time()) - self.started, "applies": self.applies}

    def details(self, start=0):
        """Return everything about the run, with the output from character start."""
        # The status is read first. If the script ends in between, the page asks once more.
        summary, applies, text = self.summary(), self.can_apply, self.text
        return {**summary, "code": self.code, "values": self.values, "command": self.command, "applied": self.applied,
                "can_apply": applies, "text": text[start:], "length": len(text)}


class Runner:
    """Starts scripts and remembers the last ones."""

    def __init__(self, scripts, folders):
        """scripts is the list from describe.py."""
        self.scripts = {script["id"]: script for script in scripts}
        self.folders = folders
        self.jobs = {}
        self.lock = threading.RLock()  # apply holds it while it calls add

    def add(self, *job, **options):
        """Start a Job and remember it. Raise Refused if too many are running."""
        with self.lock:
            if sum(job.ended is None for job in self.jobs.values()) >= MOST_RUNNING:
                raise Refused(f"{MOST_RUNNING} scripts are running already. Wait for one to finish, or stop one.", 429)
            started = Job(*job, **options)
            self.jobs[started.id] = started
            finished = [job.id for job in self.jobs.values() if job.ended is not None]
            for old in finished[:max(0, len(finished) - MOST_REMEMBERED)]:
                del self.jobs[old]
            return started

    def start(self, name, values):
        """Run a script with the values from its form. One that can change files only shows a preview."""
        script = self.scripts.get(name) if isinstance(name, str) else None
        if not script:
            raise Refused("There is no such script.", 404)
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

    def __init__(self, address, runner, doorkeeper):
        """Start listening on address, a pair of an IP address and a port."""
        self.runner, self.doorkeeper = runner, doorkeeper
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

    def log_message(self, *_args):
        """Keep the terminal quiet. log says what matters."""

    def log(self, text):
        """Print what someone did, with the time and their address."""
        # A line break in a name could pass for another line of this list, and other codes could change the terminal.
        text = "".join(char if char.isprintable() else repr(char)[1:-1] for char in text)
        try:
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {self.client_address[0]} {text}", flush=True)
        except OSError:
            pass  # the terminal was closed, or its disk is full. That must not look as if the request failed.

    def send(self, status, body, kind="application/json", headers=()):
        """Send a whole answer."""
        self.send_response(status)
        for name, value in [*HEADERS.items(), *headers]:
            self.send_header(name, value)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def answer(self, action):
        """Send what action returns as JSON, or explain why it is refused."""
        headers = []
        try:
            status, data = 200, action(headers)
        except Refused as error:
            status, data = error.status, {"error": str(error)}
        except OSError as error:
            status, data = 500, {"error": f"That didn't work: {error}"}
        self.send(status, json.dumps(data).encode(), headers=headers)

    @property
    def cookie(self):
        """The name of the session cookie. Browsers share cookies between ports, so the port is part of it."""
        return f"helpful_scripts_{self.server.server_port}"

    def token(self):
        """Return the session token that the browser sent, or an empty text."""
        try:
            return SimpleCookie(self.headers.get("Cookie", ""))[self.cookie].value
        except (KeyError, CookieError):
            return ""

    def need_session(self):
        """Raise Refused unless this browser is signed in."""
        if not self.server.doorkeeper.knows(self.token()):
            raise Refused("Sign in first.", 401)

    def set_cookie(self, headers, value, seconds):
        """Add a header with the session cookie. Scripts on a page can't read it, and other sites can't use it."""
        headers.append(("Set-Cookie", f"{self.cookie}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={seconds}"))

    def do_GET(self):
        """Send a page, or information for it."""
        path, _, query = self.path.partition("?")
        if path in PAGES:
            name, kind = PAGES[path]
            self.send(200, (HERE / "static" / name).read_bytes(), kind)
            return

        def action(_headers):
            self.need_session()
            runner = self.server.runner
            if path == "/api/state":
                return {"scripts": list(runner.scripts.values()), "computer": socket.gethostname(),
                        "jobs": runner.recent()}
            if path == "/api/jobs":
                return {"jobs": runner.recent()}
            if match := re.fullmatch(r"/api/jobs/(\w+)", path):
                start = re.fullmatch(r"from=(\d{1,9})", query)
                return runner.find(match[1]).details(int(start[1]) if start else 0)
            raise Refused("There is nothing here.", 404)
        self.answer(action)

    def read_request(self):
        """Return the JSON object that the browser sent. Raise Refused if another site sent it."""
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if not 0 <= length <= LONGEST_REQUEST:
            self.close_connection = True
            raise Refused("The request is too long.", 413)
        body = self.rfile.read(length)
        # Another site can make a browser send a form here, but not JSON, and the browser says where it comes from.
        origin = self.headers.get("Origin")
        if (self.headers.get_content_type() != "application/json"
                or origin is not None and origin.partition("://")[2] != self.headers.get("Host")):
            raise Refused("This request came from another site.", 403)
        try:
            # Python 3.8 needs many seconds to read a very long whole number, and no other request is answered meanwhile.
            # Anyone could send one without signing in. Reading it as a float takes no time.
            data = json.loads(body, parse_int=float)
        except (ValueError, RecursionError):
            data = None
        if not isinstance(data, dict):
            raise Refused("The request is damaged.")
        return data

    def do_POST(self):
        """Sign in or out, list a folder, or start, apply or stop a script."""
        def action(headers):
            data = self.read_request()
            doorkeeper, runner = self.server.doorkeeper, self.server.runner
            if self.path == "/api/sign-in":
                try:
                    token = doorkeeper.sign_in(str(data.get("password", "")), self.client_address[0])
                except Refused:
                    self.log("gave a wrong password")
                    raise
                self.log("signed in")
                self.set_cookie(headers, token, SESSION_HOURS * 3600)
                return {}
            self.need_session()
            if self.path == "/api/sign-out":
                doorkeeper.sign_out(self.token())
                self.set_cookie(headers, "", 0)
                return {}
            if self.path == "/api/files":
                return runner.folders.list(data.get("path"), data.get("filter"))
            if self.path == "/api/jobs":
                job = runner.start(data.get("script"), data.get("values"))
                self.log(f"started: {job.command}")
                return job.details()
            if match := re.fullmatch(r"/api/jobs/(\w+)/(apply|stop)", self.path):
                job = runner.find(match[1])
                if match[2] == "apply":
                    job = runner.apply(job)
                    self.log(f"started: {job.command}")
                else:
                    job.stop()
                    self.log(f"stopped: {job.command}")
                return job.details()
            raise Refused("There is nothing here.", 404)
        self.answer(action)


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
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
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
        folders = Folders(args.folder, [ROOT, args.password_file.parent])
        runner = Runner(read_scripts(), folders)
        server = Server(("0.0.0.0" if args.lan else "127.0.0.1", args.port), runner, doorkeeper)
    except KeyboardInterrupt:
        sys.exit("Stopped.")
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
    print(f"Folders: {', '.join(map(str, folders.allowed))}", flush=True)
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        # nohup ignores SIGHUP on purpose, so leave that alone.
        if hasattr(signal, name) and signal.getsignal(getattr(signal, name)) != signal.SIG_IGN:
            signal.signal(getattr(signal, name), interrupt)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()
    runner.stop_all()
    print("Stopped.")


if __name__ == "__main__":
    main()
