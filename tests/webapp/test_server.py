"""Tests for the web app: who may use it, which files it may touch, and how it runs scripts."""
import errno
import http.client
import io
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, ScriptTest, needs_signals, needs_symlinks

sys.path.insert(0, str(ROOT / "webapp"))

import server

from toolkit import logs

API = "/api/v1"
PASSWORD = "only-for-tests"
SALT = b"salt"
SCRIPTS = server.read_scripts()


def script(name):
    return next(item for item in SCRIPTS if item["id"] == name)


class FoldersTest(ScriptTest):
    def setUp(self):
        super().setUp()
        self.make({"open/a.txt": "a", "open/.ssh/key": "k", "open/sub/b.txt": "b", "open/private/hash": "h",
                   "secret/c.txt": "c", "open-too/d.txt": "d"})
        self.folders = server.Folders([self.dir / "open"], [self.dir / "open" / "private"])

    def refused(self, path):
        with self.subTest(path), self.assertRaises(server.Refused):
            self.folders.check(path)

    def test_allows_what_is_inside(self):
        for name in ("open", "open/a.txt", "open/sub", "open/new.mp4", "open/sub/../a.txt"):
            self.assertEqual(self.folders.check(str(self.dir / name)), (self.dir / name).resolve())

    def test_refuses_everything_else(self):
        for name in ("", "secret", "secret/c.txt", "open/../secret/c.txt", "open-too/d.txt", "open/.ssh", "open/.ssh/key",
                     "open/.new", "open/private", "open/private/hash"):
            self.refused(str(self.dir / name))
        for path in ("", "a.txt", ".", "/", "/etc/passwd", "C:\\Windows", "\\\\server\\share", "//server/share",
                     f"{self.dir / 'open'}\0", None, 5, ["x"]):
            self.refused(path)

    def test_never_asks_the_system_about_a_path_outside(self):
        # On Windows, that would contact the server in \\server\share.
        with mock.patch.object(Path, "resolve", side_effect=AssertionError):
            self.refused("//server/share/file")

    @needs_symlinks
    def test_links_can_not_lead_outside(self):
        (self.dir / "open/out").symlink_to(self.dir / "secret", target_is_directory=True)
        (self.dir / "open/in").symlink_to(self.dir / "open/sub", target_is_directory=True)
        self.refused(str(self.dir / "open/out"))
        self.refused(str(self.dir / "open/out/c.txt"))
        self.assertEqual(self.folders.check(str(self.dir / "open/in/b.txt")), self.dir / "open/sub/b.txt")
        self.assertEqual([entry["name"] for entry in self.folders.list(str(self.dir / "open"))["entries"]],
                         ["in", "sub", "a.txt"])

    def test_list(self):
        top = self.folders.list("")
        self.assertEqual([entry["path"] for entry in top["entries"]], [str(self.dir / "open")])
        self.assertIsNone(top["parent"])
        answer = self.folders.list(str(self.dir / "open"))
        self.assertEqual([(entry["name"], entry["folder"]) for entry in answer["entries"]],
                         [("sub", True), ("a.txt", False)])
        self.assertEqual(answer["parent"], "")
        self.assertEqual(self.folders.list(str(self.dir / "open/sub"))["parent"], str(self.dir / "open"))
        for name in ("secret", "open/a.txt", "open/missing"):
            with self.subTest(name), self.assertRaises(server.Refused):
                self.folders.list(str(self.dir / name))


    def test_the_filter_reaches_files_beyond_the_limit(self):
        self.make({"many/Real.jpg": "", **{f"many/{number}.jpg": "" for number in range(5)}})
        folders = server.Folders([self.dir / "many"])
        with mock.patch.object(server, "MOST_LISTED", 3):
            self.assertTrue(folders.list(str(self.dir / "many"))["cut"])
            found = folders.list(str(self.dir / "many"), " rEAL ")
        self.assertEqual(([entry["name"] for entry in found["entries"]], found["cut"]), (["Real.jpg"], False))
        self.assertEqual(folders.list(str(self.dir / "many"), "lizard")["entries"], [])

    def test_a_pasted_path_can_have_quotes(self):
        file = self.dir / "open" / "a.txt"
        for text in ('"{}"', ' "{}" ', " {}"):
            self.assertEqual(self.folders.check(text.format(file)), file)
        self.refused(f'"{self.dir / "secret"}"')


class ArgumentsTest(ScriptTest):
    def setUp(self):
        super().setUp()
        self.make({"open/a.mp4": "a", "open/-b.mp4": "b", "secret/c.mp4": "c"})
        self.open = self.dir / "open"
        self.folders = server.Folders([self.open])

    def build(self, name, /, **values):
        return server.build_arguments(script(name), values, self.folders)

    def test_values_can_not_become_options(self):
        self.assertEqual(self.build("bulk_rename", folder=str(self.open), find="--apply", replace="-x", regex=True),
                         ["--regex", "--", str(self.open), "--apply", "-x"])
        self.assertEqual(self.build("prune_backups", folder=str(self.open), name="--apply", daily="3"),
                         ["--daily=3", "--name=--apply", "--", str(self.open)])
        self.assertEqual(self.build("check_server", service=["ssh", "--quiet"]), ["--service=ssh", "--service=--quiet"])

    def test_files_and_output(self):
        files = [str(self.open / "a.mp4"), str(self.open / "-b.mp4")]
        self.assertEqual(self.build("compress_video", inputs=files, output=str(self.open), overwrite=True, size=""),
                         [f"--output={self.open}", "--overwrite", "--", *files])

    def test_numbers(self):
        files = [str(self.open / "a.mp4")]
        for given, expected in ((720, "720"), (720.0, "720"), ("720", "720"), (1e300, str(int(1e300))), (-1, "-1")):
            self.assertEqual(self.build("compress_video", inputs=files, size=given), [f"--size={expected}", "--", *files])
        self.assertEqual(self.build("clean_audio", inputs=files, hum=50), ["--hum=50", "--", *files])
        self.assertEqual(self.build("trim_video", input=files[0], start=1.5), ["--start=1.5", "--", *files])

    def test_refuses(self):
        inside, outside = str(self.open / "a.mp4"), str(self.dir / "secret/c.mp4")
        for name, values in [
            ("compress_video", {}),
            ("compress_video", {"inputs": []}),
            ("compress_video", {"inputs": inside}),
            ("compress_video", {"inputs": [inside, outside]}),
            ("compress_video", {"inputs": [inside], "output": outside}),
            ("compress_video", {"inputs": [inside], "output": [inside]}),
            ("compress_video", {"inputs": [inside], "overwrite": "yes"}),
            ("compress_video", {"inputs": [inside], "size": True}),
            ("compress_video", {"inputs": [inside], "size": float("inf")}),
            ("compress_video", {"inputs": [5]}),
            ("bulk_rename", {"folder": str(self.open), "find": 1, "replace": ""}),
            ("compress_video", {"inputs": [inside], "unknown": "1"}),
            ("find_space", {}),
            ("tidy_folder", {"folder": str(self.open), "apply": True}),
            ("bulk_rename", {"folder": str(self.open), "find": "a\0", "replace": ""}),
        ]:
            with self.subTest(name, values=values), self.assertRaises(server.Refused):
                self.build(name, **values)
        with self.assertRaises(server.Refused):
            server.build_arguments(script("tidy_folder"), ["folder"], self.folders)

    def test_two_dashes_alone(self):
        values = {"folder": str(self.open), "find": "--", "replace": "-"}
        with mock.patch.object(sys, "version_info", (3, 8)), self.assertRaises(server.Refused):
            self.build("bulk_rename", **values)
        with mock.patch.object(sys, "version_info", (3, 13)):
            self.assertEqual(self.build("bulk_rename", **values), ["--", str(self.open), "--", "-"])


class WebTest(ScriptTest):
    """Starts the web app on this computer only."""

    def setUp(self):
        super().setUp()
        self.runner = server.Runner(SCRIPTS, server.Folders([self.dir]))
        doorkeeper = server.Doorkeeper(SALT, server.scramble(PASSWORD, SALT))
        self.tokens = server.Tokens(self.dir.parent / "tokens.json")
        self.server = server.Server(("127.0.0.1", 0), self.runner, doorkeeper, self.tokens)
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.runner.stop_all)
        self.logged = io.StringIO()
        logs.set_up(server.log.name, "json", "debug", stream=self.logged)
        self.cookie = ""

    def ask(self, method, path, data=None, **headers):
        """Send a request to the API, or for a page if path has two slashes. Return the status, the answer and the headers."""
        path = path[1:] if path.startswith("//") else API + path
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        self.addCleanup(connection.close)
        headers = {"Cookie": self.cookie, **{name.replace("_", "-"): value for name, value in headers.items()}}
        if method == "POST":
            headers.setdefault("Content-Type", "application/json")
        body = data if isinstance(data, bytes) else json.dumps(data).encode() if data is not None else None
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        text = response.read()
        json_answer = text and response.headers.get_content_type() in ("application/json", "application/problem+json")
        return response.status, json.loads(text) if json_answer else text.decode(), response.headers

    def sign_in(self):
        status, _, headers = self.ask("POST", "/session", {"password": PASSWORD})
        self.assertEqual(status, 200)
        self.cookie = headers["Set-Cookie"].split(";")[0]
        return headers["Set-Cookie"]

    def good(self, path, data=None):
        status, answer, _ = self.ask("GET" if data is None else "POST", path, data)
        self.assertIn(status, (200, 201, 202, 204), answer)
        return answer

    def finish(self, job, seconds=30):
        """Wait until a run ends, and return its details."""
        deadline = time.monotonic() + seconds
        while (now := self.good(f"/runs/{job['id']}"))["status"] == "running":
            self.assertLess(time.monotonic(), deadline, "it takes too long")
            time.sleep(0.05)
        self.runner.find(job["id"]).reader.join(5)  # it counts and logs the run just after that
        return now

    def start(self, name, **values):
        return self.good(f"/scripts/{name}/runs", values)


class DoorTest(WebTest):
    def test_pages_are_protected(self):
        for path in server.PAGES:
            status, text, headers = self.ask("GET", f"/{path}")
            self.assertEqual(status, 200)
            self.assertTrue(text)
            self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_nothing_works_without_signing_in(self):
        for cookie in ("", f"helpful_scripts_{self.server.server_port}=guess", "broken=\"; ;"):
            self.cookie = cookie
            for path in ("/info", "/scripts", "/runs", "/runs/1", "/runs/1/events", "/metrics", "/openapi.json", "/other",
                         "//api/other", "//../server.py"):
                self.assertEqual(self.ask("GET", path)[0], 401, path)
            for path in ("/files", "/scripts/find_space/runs", "/runs/1/stop", "/runs/1/apply", "/health", "/other"):
                self.assertEqual(self.ask("POST", path, {})[0], 401, path)
            for path in ("/session", "/runs/1"):
                self.assertEqual(self.ask("DELETE", path)[0], 401, path)
        self.assertEqual(self.runner.jobs, {})

    def test_signing_in_and_out(self):
        cookie = self.sign_in()
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertEqual(len(self.good("/scripts")["scripts"]), len(SCRIPTS))
        self.assertEqual(self.ask("DELETE", "/session")[0], 204)
        self.assertEqual(self.ask("GET", "/info")[0], 401)

    def test_sessions_end(self):
        self.sign_in()
        with mock.patch.object(server.time, "monotonic", return_value=time.monotonic() + 13 * 3600):
            self.assertEqual(self.ask("GET", "/info")[0], 401)

    def test_guessing_is_slowed_down(self):
        for _ in range(server.GUESSES):
            self.assertEqual(self.ask("POST", "/session", {"password": "wrong"})[0], 403)
        self.assertEqual(self.ask("POST", "/session", {"password": PASSWORD})[0], 429)
        with mock.patch.object(server.time, "monotonic", return_value=time.monotonic() + 61):
            self.sign_in()

    def test_other_sites_are_refused(self):
        self.sign_in()
        own = f"http://127.0.0.1:{self.server.server_port}"
        self.assertEqual(self.ask("POST", "/files", {}, Origin=own)[0], 200)
        for headers, status in (({"Origin": "http://evil.example"}, 403), ({"Origin": "null"}, 403),
                                ({"Content_Type": "text/plain"}, 415),
                                ({"Content_Type": "application/x-www-form-urlencoded"}, 415)):
            with self.subTest(headers):
                self.assertEqual(self.ask("POST", "/files", {}, **headers)[0], status)
                self.assertEqual(self.ask("POST", "/runs/1/stop", b"", **headers)[0], status)
        self.assertEqual(self.ask("DELETE", "/session", Origin="http://evil.example")[0], 403)
        self.good("/info")  # still signed in

    def test_long_numbers_do_not_keep_the_server_busy(self):
        # Python 3.8 would need about 15 seconds for this one. Nobody has to be signed in to send it.
        begin = time.monotonic()
        self.assertEqual(self.ask("POST", "/session", b'{"password": ' + b"9" * 900_000 + b"}")[0], 403)
        self.assertLess(time.monotonic() - begin, 5)

    def test_the_log_says_who_did_what(self):
        self.ask("POST", "/session", {"password": "wrong"})
        self.sign_in()
        self.finish(self.start("find_duplicates", folder=str(self.dir)))
        self.server.shutdown()
        events = [json.loads(line) for line in self.logged.getvalue().splitlines()]
        messages = [event["message"] for event in events if event["message"] != "request"]
        self.assertEqual(messages, ["sign-in refused", "signed in", "run started", "run done"])
        started = next(event for event in events if event["message"] == "run started")
        self.assertEqual((started["script"], started["address"]), ("find_duplicates", "127.0.0.1"))
        self.assertNotIn("wrong\"", self.logged.getvalue())  # nobody's password, not even a mistyped one
        self.assertNotIn(PASSWORD, self.logged.getvalue())

    def test_damaged_requests(self):
        self.sign_in()
        for body in (b"", b"[]", b"{", b"\xff", b"[" * 100_000):
            self.assertEqual(self.ask("POST", "/files", body)[0], 400)
        self.assertEqual(self.ask("POST", "/files", b"", Content_Length="99999999")[0], 413)
        self.assertEqual(self.ask("POST", "/files", b"{}", Transfer_Encoding="chunked", Content_Length="2")[0], 413)
        self.assertEqual(self.ask("GET", "/other")[0], 404)
        self.assertEqual(self.ask("POST", "/other", {})[0], 404)


class RunTest(WebTest):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def test_files(self):
        self.make({"music/a.mp3": "a"})
        answer = self.good("/files", {"path": str(self.dir / "music")})
        self.assertEqual([entry["name"] for entry in answer["entries"]], ["a.mp3"])
        self.assertEqual(self.ask("POST", "/files", {"path": str(self.dir.parent)})[0], 403)

    def test_a_script_runs(self):
        self.make({"a": "same", "b": "same", "é": "other"})
        job = self.finish(self.start("find_duplicates", folder=str(self.dir)))
        self.assertEqual((job["status"], job["exit_code"], job["can_apply"]), ("done", 0, False))
        self.assertIn("1 set(s) of duplicates found.\n", job["output"])
        self.assertIn("find_duplicates.py", job["command"])
        time.sleep(0.05)
        self.assertEqual(self.good(f"/runs/{job['id']}")["seconds"], job["seconds"])  # the clock stops at the end
        self.assertEqual(self.good(f"/runs/{job['id']}?from={job['length'] - 7}")["output"], "found.\n")
        self.assertEqual([run["id"] for run in self.good("/runs")["runs"]], [job["id"]])

    def test_unusual_names_arrive_whole(self):
        self.make({"é ü 日本.txt": "x"})
        job = self.finish(self.start("tidy_folder", folder=str(self.dir)))
        self.assertIn("é ü 日本.txt", job["output"])

    def test_a_mistake_is_explained(self):
        job = self.finish(self.start("find_duplicates", folder=str(self.dir), min_size="-1"))
        self.assertEqual((job["status"], job["exit_code"]), ("failed", 2))
        self.assertIn("not a whole number", job["output"])
        self.assertEqual(self.ask("POST", "/scripts/x/runs", {})[0], 404)
        self.assertEqual(self.ask("POST", "/scripts/../x/runs", {})[0], 404)

    def test_changes_need_a_preview(self):
        self.make({"a.txt": "a"})
        values = {"folder": str(self.dir)}
        self.assertEqual(self.ask("POST", "/scripts/tidy_folder/runs", {**values, "apply": True})[0],
                         400)
        preview = self.finish(self.start("tidy_folder", **values))
        self.assertTrue(preview["can_apply"])
        self.assertEqual(self.names(), ["a.txt"])
        applied = self.finish(self.good(f"/runs/{preview['id']}/apply", {}))
        self.assertEqual((applied["status"], applied["applies"], applied["can_apply"]), ("done", True, False))
        self.assertEqual(self.names(), ["Documents/a.txt"])
        # Neither of them can be applied again.
        for job in (preview, applied):
            self.assertEqual(self.ask("POST", f"/runs/{job['id']}/apply", {})[0], 409)

    def test_a_preview_is_applied_only_once(self):
        self.make({f"{number}.txt": "" for number in range(50)})
        preview = self.finish(self.start("tidy_folder", folder=str(self.dir)))
        answers = []
        clicks = [threading.Thread(target=lambda: answers.append(
            self.ask("POST", f"/runs/{preview['id']}/apply", {})[0])) for _ in range(4)]
        # Starting takes a moment here, so that all the requests arrive in it.
        popen = subprocess.Popen
        with mock.patch.object(server.subprocess, "Popen", lambda *args, **more: time.sleep(0.3) or popen(*args, **more)):
            for click in clicks:
                click.start()
            for click in clicks:
                click.join()
        self.assertEqual(sorted(answers), [201, 409, 409, 409])
        self.runner.stop_all()

    def test_an_empty_preview_can_not_be_applied(self):
        self.assertFalse(self.finish(self.start("tidy_folder", folder=str(self.dir)))["can_apply"])

    def slow(self):
        """Start a script that takes practically forever: a regular expression that tries every combination."""
        self.make({"a" * 40 + "!": ""})
        return self.start("bulk_rename", folder=str(self.dir), find="(a+)+$", replace="b", regex=True)

    def test_stopping(self):
        job = self.slow()
        self.assertEqual(job["status"], "running")
        time.sleep(0.5)  # so that the script is past its start, and can say goodbye
        self.good(f"/runs/{job['id']}/stop", {})
        job = self.finish(job)
        self.assertEqual((job["status"], job["can_apply"]), ("stopped", False))
        self.assertEqual(self.names(), ["a" * 40 + "!"])
        self.good(f"/runs/{job['id']}/stop", {})  # does nothing

    def test_a_script_that_does_not_listen_is_ended(self):
        job = self.slow()
        name = "send_signal" if server.WINDOWS else "killpg"
        real = subprocess.Popen.send_signal if server.WINDOWS else os.killpg
        target = subprocess.Popen if server.WINDOWS else os

        def deaf(process, number):
            if number != (signal.CTRL_BREAK_EVENT if server.WINDOWS else signal.SIGTERM):
                real(process, number)
        with mock.patch.object(target, name, deaf), mock.patch.object(server, "STOP_SECONDS", 0.3):
            self.good(f"/runs/{job['id']}/stop", {})
            self.assertEqual(self.finish(job)["status"], "stopped")

    def test_too_many_at_once(self):
        with mock.patch.object(server, "MOST_RUNNING", 1), mock.patch.object(server, "MOST_REMEMBERED", 1):
            job = self.slow()
            values = {"folder": str(self.dir)}
            self.assertEqual(self.ask("POST", "/scripts/find_duplicates/runs", values)[0], 429)
            self.good(f"/runs/{job['id']}/stop", {})
            self.finish(job)
            first = self.finish(self.start("find_duplicates", **values))
            second = self.finish(self.start("find_duplicates", **values))
            # Older ones are forgotten when a new one starts.
            self.assertEqual([run["id"] for run in self.good("/runs")["runs"]], [second["id"], first["id"]])
            self.assertEqual(self.ask("GET", f"/runs/{job['id']}")[0], 404)

    def test_long_output_keeps_its_start_and_end(self):
        self.make({f"file {number:04}.txt": "" for number in range(300)})
        with mock.patch.object(server, "LONGEST_OUTPUT", 1000):
            job = self.finish(self.start("tidy_folder", folder=str(self.dir)))
        self.assertLess(job["length"], 3200)
        self.assertTrue(job["output"].startswith("file 0000.txt ->"))
        self.assertIn("characters left out]", job["output"])
        self.assertTrue(job["can_apply"])

    def test_too_many_files_for_one_command(self):
        too_long = OSError("The filename or extension is too long")
        too_long.winerror = 206
        for error in (too_long, OSError(errno.E2BIG, "Argument list too long")):
            with mock.patch.object(server.subprocess, "Popen", side_effect=error), \
                    self.assertRaisesRegex(server.Refused, "too many files"):
                self.runner.start("find_space", {"folder": str(self.dir)})

    def test_a_script_that_can_not_start(self):
        with mock.patch.object(server.subprocess, "Popen", side_effect=OSError("too long")):
            status, answer, _ = self.ask("POST", "/scripts/check_server/runs", {})
        self.assertEqual((status, answer["detail"]), (400, "The script couldn't be started: too long"))


    def test_forgetting_a_run(self):
        job = self.slow()
        self.assertEqual(self.ask("DELETE", f"/runs/{job['id']}")[0], 409)
        self.good(f"/runs/{job['id']}/stop", {})
        self.finish(job)
        self.assertEqual(self.ask("DELETE", f"/runs/{job['id']}")[0], 204)
        self.assertEqual(self.ask("GET", f"/runs/{job['id']}")[0], 404)
        self.assertEqual(self.good("/runs")["runs"], [])


class StartTest(ScriptTest):
    def run_server(self, *args, ok=True, **options):
        result = subprocess.run([sys.executable, str(ROOT / "webapp/server.py"), *map(str, args)], capture_output=True,
                                stdin=subprocess.DEVNULL, **options)
        text = (result.stdout + result.stderr).decode()
        self.assertEqual(result.returncode == 0, ok, text)
        self.assertNotIn("Traceback", text)
        return text

    def test_refuses_dangerous_folders(self):
        top = f"{os.environ['SystemDrive']}\\" if server.WINDOWS else "/"
        self.assertIn("whole system disk", self.run_server("--folder", top, ok=False))
        self.assertIn("scripts themselves", self.run_server("--folder", ROOT / "docs", ok=False))
        self.assertIn("not a folder", self.run_server("--folder", self.dir / "missing", ok=False))
        self.assertIn("at least one --folder", self.run_server(ok=False))
        self.assertIn("not a port", self.run_server("--folder", self.dir, "--port", "99999", ok=False))

    def test_a_damaged_password_file(self):
        self.make({"password.json": "{}"})
        self.assertIn("is damaged", self.run_server("--folder", self.dir, "--password-file", self.dir / "password.json",
                                                    ok=False))

    def test_problems_at_the_start_are_explained(self):
        file = self.dir / "password.json"
        with socket.socket() as other:
            other.bind(("127.0.0.1", 0))
            other.listen()
            port = other.getsockname()[1]
            with self.assertRaises(SystemExit) as caught:
                self.main("--folder", self.dir, "--password-file", file, "--port", port)
        self.assertIn(f"port {port} is in use", caught.exception.code)
        with mock.patch.object(server.getpass, "getpass", side_effect=EOFError), self.assertRaises(SystemExit) as caught:
            self.main("--set-password", "--password-file", file)
        self.assertIn("no terminal", caught.exception.code)

    def test_the_first_start(self):
        file = self.dir / "new" / "password.json"
        process = subprocess.Popen([sys.executable, str(ROOT / "webapp/server.py"), "--folder", str(self.dir), "--port",
                                    "0", "--password-file", str(file)], stdout=subprocess.PIPE)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        lines = []
        while not (lines and lines[-1].startswith("Folders:")):
            line = process.stdout.readline().decode()
            self.assertTrue(line, lines)
            lines.append(line.strip())
        text = "\n".join(lines)
        password = re.search(r"^Password: (\S+)$", text, re.M)[1]
        self.assertNotIn(password, file.read_text())
        if os.name == "posix":
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("On the network", text)
        port = int(re.search(r"http://localhost:(\d+)", text)[1])
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        self.addCleanup(connection.close)
        connection.request("POST", f"{API}/session", json.dumps({"password": password}),
                           {"Content-Type": "application/json"})
        self.assertEqual(connection.getresponse().status, 200)
        if os.name == "posix":
            process.send_signal(signal.SIGTERM)
            self.assertIn("Stopped.", process.stdout.read().decode())
            self.assertEqual(process.wait(20), 0)

    def main(self, *args):
        with mock.patch.object(sys, "argv", ["server.py", *map(str, args)]), \
                mock.patch.object(sys, "stdout", open(os.devnull, "w")) as nowhere, nowhere:
            server.main()

    def test_only_lan_listens_on_the_network(self):
        # Without really listening on the network, because Windows would then ask about its firewall.
        for options, address in (([], "127.0.0.1"), (["--lan"], "0.0.0.0")):
            with mock.patch.object(server, "Server", side_effect=OSError("stop here")) as made, \
                    self.assertRaises(SystemExit):
                self.main("--folder", self.dir, "--password-file", self.dir / "password.json", *options)
            self.assertEqual(made.call_args[0][0], (address, 8765))

    def test_the_scripts_and_the_password_are_out_of_reach(self):
        # Even if they are inside a folder that may be used, such as the whole home folder.
        with mock.patch.object(server, "Folders", side_effect=OSError("stop here")) as made, self.assertRaises(SystemExit):
            self.main("--folder", self.dir, "--password-file", self.dir / "settings" / "password.json")
        self.assertEqual(made.call_args[0], ([self.dir], [ROOT, self.dir / "settings"]))
        log = self.dir / "web.log"
        with mock.patch.object(server, "Folders", side_effect=OSError("stop here")) as made, self.assertRaises(SystemExit):
            self.main("--folder", self.dir, "--password-file", self.dir / "settings" / "password.json", "--log-file", log)
        self.assertLessEqual({log, self.dir / "web.log.1", self.dir / "web.log.5"}, set(made.call_args[0][1]))

    def test_choosing_a_password(self):
        file = self.dir / "password.json"
        with mock.patch.object(server.getpass, "getpass", return_value="correct horse"):
            self.main("--set-password", "--password-file", file)
        salt, expected = server.load_password(file)
        self.assertEqual(server.scramble("correct horse", salt), expected)
        with mock.patch.object(server.getpass, "getpass", return_value=""):
            self.main("--set-password", "--password-file", file)
        self.assertNotEqual(server.load_password(file)[1], expected)
        for answers in (["short"], ["long enough 1", "long enough 2"]):
            with mock.patch.object(server.getpass, "getpass", side_effect=answers), self.assertRaises(SystemExit):
                self.main("--set-password", "--password-file", file)

    def test_tokens(self):
        where = ("--password-file", self.dir / "password.json")
        text = self.run_server("--new-token", "postman", *where)
        token = re.search("^Token: (hs_.+)$", text, re.M)[1]
        self.assertNotIn(token, (self.dir / "web-tokens.json").read_text())
        self.run_server("--new-token", "grafana", "--read-only", *where)
        self.assertRegex(self.run_server("--list-tokens", *where), "(?s)^postman  full access, made 20.*grafana  read only")
        self.assertIn("already", self.run_server("--new-token", "postman", *where, ok=False))
        self.assertIn("use only letters", self.run_server("--new-token", "a b", *where, ok=False))
        self.assertIn("Removed postman", self.run_server("--remove-token", "postman", *where))
        self.assertIn("no token called postman", self.run_server("--remove-token", "postman", *where, ok=False))
        self.assertIn("only works with", self.run_server("--read-only", *where, ok=False))
        both = self.run_server("--new-token", "new", "--remove-token", "grafana", *where, ok=False)
        self.assertIn("not allowed with", both)
        for option in ("--new-token", "--remove-token"):  # such as when a variable is empty
            text = self.run_server(option, "", *where, "--folder", self.dir, ok=False)
            self.assertRegex(text, "^Error: (use only|there is no token)")
        self.make({"web-tokens.json": '{"a": 1}'})
        self.assertIn("is damaged", self.run_server("--list-tokens", *where, ok=False))
        self.assertFalse((self.dir / "password.json").exists())

    @needs_signals
    def test_stopping_the_server_stops_its_scripts(self):
        self.make({"a" * 40 + "!": ""})
        runner = server.Runner(SCRIPTS, server.Folders([self.dir]))
        job = runner.start("bulk_rename", {"folder": str(self.dir), "find": "(a+)+$", "replace": "b", "regex": True})
        time.sleep(0.5)
        runner.stop_all()
        self.assertEqual((job.status, job.text), ("stopped", "Stopped. Nothing renamed.\n"))


if __name__ == "__main__":
    unittest.main()
