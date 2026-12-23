"""Tests for what the API adds for programs: access tokens, live output, counters and its own description."""
import http.client
import json
import socket
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT
from tests.webapp.test_server import API, PASSWORD, SCRIPTS, WebTest, server

import openapi  # test_server makes webapp/ importable

try:
    import jsonschema
    from openapi_spec_validator import validate
except ImportError:
    validate = None

SPEC = openapi.describe_api(SCRIPTS)


class TokenTest(WebTest):
    def bearer(self, token, method, path, data=None, **headers):
        return self.ask(method, path, data, Authorization=f"Bearer {token}", **headers)

    def test_a_token_replaces_the_password(self):
        token = self.tokens.add("postman")
        self.assertEqual(self.bearer(token, "GET", "/info")[1]["read_only"], False)
        status, run, headers = self.bearer(token, "POST", "/scripts/find_duplicates/runs", {"folder": str(self.dir)})
        self.assertEqual((status, headers["Location"]), (201, f"{API}/runs/{run['id']}"))
        # Programs can leave out the body where nothing has to be said.
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        self.addCleanup(connection.close)
        connection.request("POST", f"{API}/runs/{run['id']}/stop", headers={"Authorization": f"bearer {token}"})
        self.assertEqual(connection.getresponse().status, 202)
        connection.request("POST", f"{API}/runs/{run['id']}/stop", headers={
            "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        self.assertEqual(connection.getresponse().status, 202)
        self.assertIn('"token": "postman"', self.logged.getvalue())
        self.assertNotIn(token, self.logged.getvalue())

    def test_a_removed_token_stops_working_at_once(self):
        token = self.tokens.add("old")
        self.assertEqual(self.bearer(token, "GET", "/runs")[0], 200)
        self.tokens.remove("old")
        status, _, headers = self.bearer(token, "GET", "/runs")
        self.assertEqual(status, 401)
        self.assertIn("invalid_token", headers["WWW-Authenticate"])

    def test_wrong_tokens(self):
        self.tokens.add("one")
        self.sign_in()  # a wrong token isn't saved by a session
        for token in ("", "hs_", "é", "hs_" + "a" * 43, next(iter(self.tokens.read().values()))["hash"]):
            self.assertEqual(self.bearer(token.encode("utf-8").decode("latin-1"), "GET", "/runs")[0], 401)
        self.assertEqual(self.ask("GET", "/runs", Authorization="Basic abc")[0], 200)

    def test_read_only(self):
        self.make({"a.mp4": ""})
        token = self.tokens.add("grafana", read_only=True)
        for path in ("/info", "/runs", "/scripts", "/metrics"):
            self.assertEqual(self.bearer(token, "GET", path)[0], 200)
        for path in ("/files", "/files?x=1"):
            self.assertEqual(self.bearer(token, "POST", path, {"path": str(self.dir)})[0], 200)
        job = self.runner.start("find_duplicates", {"folder": str(self.dir)})
        for method, path in (("POST", "/scripts/find_duplicates/runs"), ("POST", f"/runs/{job.id}/stop"),
                             ("POST", f"/runs/{job.id}/apply"), ("DELETE", f"/runs/{job.id}"), ("DELETE", "/session")):
            self.assertEqual(self.bearer(token, method, path, {} if method == "POST" else None)[0], 403, path)
        self.assertEqual(list(self.runner.jobs), [job.id])

    def test_other_sites_can_not_use_a_token(self):
        token = self.tokens.add("one")
        self.assertEqual(self.bearer(token, "POST", "/files", {}, Origin="http://evil.example")[0], 403)

    def test_a_damaged_file_is_explained(self):
        for text in ("{", "[]", '{"a": {"hash": 1, "read_only": true}}', '{"a": {"hash": "x"}}',
                     f'{{"a": {{"hash": "{"é" * 64}", "read_only": true, "created": 1}}}}',
                     f'{{"a": {{"hash": "{"0" * 64}", "read_only": true, "created": "today"}}}}',
                     f'{{"a": {{"hash": "{"0" * 64}", "read_only": 1, "created": 1}}}}',
                     f'{{"a": {{"hash": "{"0" * 64}", "read_only": true, "created": -1}}}}'):
            self.tokens.path.write_text(text)
            status, answer, _ = self.bearer("hs_x", "GET", "/runs")
            self.assertEqual(status, 500)
            self.assertIn("is damaged", answer["detail"])


class ErrorTest(WebTest):
    def test_refusals_have_the_usual_form(self):
        self.sign_in()
        for method, path, status in (("GET", "/missing", 404), ("GET", "/scripts/missing", 404), ("PUT", "/runs", 405),
                                     ("PATCH", "/runs/1", 405)):
            code, answer, headers = self.ask(method, path)
            self.assertEqual((code, answer["status"], answer["request_id"]), (status, status, headers["X-Request-ID"]))
            self.assertEqual(headers.get_content_type(), "application/problem+json")
        self.assertEqual(headers["Allow"], "GET, DELETE")

    def test_problems_with_the_disk_are_logged(self):
        self.sign_in()
        with mock.patch.object(server.Handler, "info", side_effect=OSError(28, "No space left on device")):
            status, answer, _ = self.ask("GET", "/info")
        self.assertEqual(status, 500)
        self.assertIn("No space left", answer["detail"])
        self.assertIn('"level": "error"', self.logged.getvalue())

    def test_health_needs_no_password_and_gives_nothing_away(self):
        self.assertEqual(self.ask("GET", "/health")[:2], (200, {"status": "ok"}))


class FollowTest(WebTest):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def follow(self, run, **headers):
        """Return the events of a run as (kind, data) pairs."""
        text = self.ask("GET", f"/runs/{run}/events", **headers)[1]
        events = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            events.append((lines["event"], json.loads(lines["data"])))
        return events

    def test_everything_arrives_once(self):
        self.make({f"file {number}.txt": "" for number in range(400)})
        run = self.start("tidy_folder", folder=str(self.dir))
        events = self.follow(run["id"])
        whole = self.good(f"/runs/{run['id']}")
        self.assertEqual("".join(data["output"] for kind, data in events if kind == "output"), whole["output"])
        kind, end = events[-1]
        self.assertEqual((kind, end["status"], end["can_apply"], end["length"]), ("end", "done", True, whole["length"]))
        self.assertNotIn("output", end)
        # Someone who lost the connection gets only the rest.
        place = whole["length"] - 5
        for headers, query in (({"Last_Event_ID": str(place)}, ""), ({}, f"?from={place}"), ({}, f"?from={place}&x=1")):
            text = self.ask("GET", f"/runs/{run['id']}/events{query}", **headers)[1]
            self.assertEqual(json.loads(re.search("^data: (.+)$", text, re.M)[1])["output"], whole["output"][-5:])

    def test_nothing_is_lost_when_the_script_ends_at_that_moment(self):
        job = self.runner.find(self.finish(self.start("find_duplicates", folder=str(self.dir)))["id"])
        ended, job.ended, job.text = job.ended, None, "first, "
        real = job.details

        def end_right_after(start):
            details = real(start)
            if job.ended is None:
                job.text, job.ended = "first, last", ended
            return details
        with mock.patch.object(job, "details", end_right_after):
            events = self.follow(job.id)
        self.assertEqual("".join(data["output"] for kind, data in events if kind == "output"), "first, last")

    def test_the_status_is_short(self):
        self.make({"a.txt": ""})
        job = self.runner.find(self.finish(self.start("find_duplicates", folder=str(self.dir)))["id"])
        ended, job.ended = job.ended, None
        threading.Timer(0.5, setattr, (job, "ended", ended)).start()
        events = dict(self.follow(job.id))
        self.assertEqual(events["status"]["status"], "running")
        self.assertFalse({"options", "command"} & set(events["status"]))
        self.assertEqual(events["end"]["options"], {"folder": str(self.dir)})

    def test_there_is_a_limit(self):
        run = self.finish(self.start("find_duplicates", folder=str(self.dir)))
        with mock.patch.object(self.server, "followers", threading.BoundedSemaphore(1)) as free:
            free.acquire()
            self.assertEqual(self.ask("GET", f"/runs/{run['id']}/events")[0], 429)
            free.release()
            for _ in range(3):  # each gives its place back
                self.assertEqual(self.follow(run["id"])[-1][0], "end")

    def test_signing_out_ends_it(self):
        self.make({"a" * 40 + "!": ""})
        run = self.start("bulk_rename", folder=str(self.dir), find="(a+)+$", replace="b", regex=True)
        answers = []
        reader = threading.Thread(target=lambda: answers.append(self.follow(run["id"])))
        reader.start()
        time.sleep(0.5)
        self.server.doorkeeper.sessions.clear()
        reader.join(10)
        self.assertEqual({kind for kind, _ in answers[0]}, {"status"})


class ResultsTest(WebTest):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def convert(self, **options):
        """Turn a table into JSON, which needs no other programs, and return the finished run."""
        self.make({"a.csv": "name,age\nAda,36\n"})
        return self.finish(self.start("convert_table", inputs=[str(self.dir / "a.csv")], to="json", **options))

    def made(self, *names):
        """Return a run that says it has made these files."""
        run = self.convert(overwrite=True)
        self.runner.find(run["id"]).results.found = [(self.dir / name, 1) for name in names]
        return f"/runs/{run['id']}/results"

    def test_lists_and_sends_what_a_run_made(self):
        run = self.convert()
        whole = (self.dir / "a.json").read_text()
        self.assertEqual(run["results"], [{"number": 0, "name": "a.json", "path": str(self.dir / "a.json"),
                                           "size": len(whole), "type": None}])
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        self.addCleanup(connection.close)
        connection.request("GET", f"{API}/runs/{run['id']}/results/0", headers={"Cookie": self.cookie})
        response = connection.getresponse()
        self.assertEqual((response.status, response.read().decode()), (200, whole))
        self.assertEqual(response.headers.get_content_type(), "application/octet-stream")
        self.assertEqual(response.headers["Content-Disposition"], "attachment; filename*=UTF-8''a.json")
        self.assertFalse(Path(self.runner.find(run["id"]).results.list).exists())

    def test_runs_that_made_nothing(self):
        self.assertEqual(self.finish(self.start("find_duplicates", folder=str(self.dir)))["results"], [])
        self.make({"b.csv": ""})
        self.assertEqual(self.finish(self.start("convert_table", inputs=[str(self.dir / "b.csv")], to="json"))["results"], [])

    def test_only_media_is_shown_and_never_as_a_page(self):
        names = {"a.png": "image/png", "b.MP4": "video/mp4", "c.html": None, "d.svg": None, "é \"x\".mp3" if os.name != "nt" else
                 "é x.mp3": "audio/mpeg"}
        self.make(dict.fromkeys(names, "<script>alert(1)</script>"))
        place = self.made(*names)
        for number, (name, kind) in enumerate(names.items()):
            for query, inline in (("", kind), ("?download=1", None)):
                with self.subTest(name, query=query):
                    status, _, headers = self.ask("GET", f"{place}/{number}{query}")
                    self.assertEqual((status, headers["Content-Type"]), (200, kind or "application/octet-stream"))
                    self.assertTrue(headers["Content-Disposition"].startswith("inline" if inline else "attachment"))
                    self.assertIn("sandbox", headers["Content-Security-Policy"])
                    self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
                    self.assertNotIn('"', headers["Content-Disposition"])

    def test_parts(self):
        self.make({"a.mp4": "0123456789"})
        place = self.made("a.mp4") + "/0"
        for asked, status, text, said in (
                ("bytes=0-", 206, "0123456789", "bytes 0-9/10"), ("bytes=2-4", 206, "234", "bytes 2-4/10"),
                ("bytes=7-", 206, "789", "bytes 7-9/10"), ("bytes=-3", 206, "789", "bytes 7-9/10"),
                ("bytes=8-99", 206, "89", "bytes 8-9/10"), ("bytes=-99", 206, "0123456789", "bytes 0-9/10"),
                ("bytes=4-2", 200, "0123456789", None), ("bytes=1-2,4-5", 200, "0123456789", None),
                ("bytes=-", 200, "0123456789", None), ("lines=1-2", 200, "0123456789", None)):
            with self.subTest(asked):
                answer = self.ask("GET", place, Range=asked)
                self.assertEqual((answer[0], answer[1], answer[2]["Content-Range"]), (status, text, said))
                self.assertEqual(answer[2]["Content-Length"], str(len(text)))
        version = self.ask("GET", place)[2]["ETag"]
        for known, status in ((version, 206), ('"other"', 200), ("Tue, 22 Dec 2026 12:00:00 GMT", 200)):
            with self.subTest(known):
                self.assertEqual(self.ask("GET", place, **{"Range": "bytes=2-4", "If-Range": known})[0], status)
        long = "0123456789" * 60_000  # more than is read at once
        self.make({"a.mp4": long})
        self.assertNotEqual(self.ask("GET", place)[2]["ETag"], version)
        self.assertEqual(self.ask("GET", place)[1], long)
        self.assertEqual(self.ask("GET", place, Range="bytes=5-599994")[1], long[5:599_995])
        self.make({"a.mp4": "0123456789"})
        for asked in ("bytes=10-", "bytes=-0"):
            status, _, headers = self.ask("GET", place, Range=asked)
            self.assertEqual((status, headers["Content-Range"]), (416, "bytes */10"))
        (self.dir / "a.mp4").write_bytes(b"")
        self.assertEqual(self.ask("GET", place, Range="bytes=0-")[:2], (200, ""))

    def test_a_file_that_ends_early_gets_nothing_else(self):
        self.make({"a.mp4": "0123456789"})
        place = self.made("a.mp4") + "/0"
        for wrong in (OSError("broken disk"), [b"0123", b""]):
            with self.subTest(str(wrong)), (self.dir / "a.mp4").open("rb") as real, \
                    mock.patch.object(server.Results, "open") as opened:
                file = mock.MagicMock(fileno=real.fileno, read=mock.Mock(side_effect=wrong))
                opened.return_value = (self.dir / "a.mp4", file)
                with self.assertRaises(http.client.IncompleteRead) as caught:  # so programs notice it
                    self.ask("GET", place)
                self.assertEqual(caught.exception.partial, b"" if isinstance(wrong, OSError) else b"0123")
        self.assertIn("broken disk", self.logged.getvalue())

    def test_who_may_open_them(self):
        self.make({"a.png": "a"})
        place = self.made("a.png") + "/0"
        for read_only, status in ((True, 403), (False, 200)):
            token = self.tokens.add(f"token-{read_only}", read_only=read_only)
            self.assertEqual(self.ask("GET", place, Cookie="", Authorization=f"Bearer {token}")[0], status)
        self.assertEqual(self.ask("GET", place, Cookie="")[0], 401)

    def test_only_results_can_be_opened(self):
        self.make({"a.png": "a", "other.png": "b"})
        place = self.made("a.png", "gone.png")
        for number in ("2", "-1", "x", "%30", "0/..", "9" * 20):
            with self.subTest(number):
                self.assertEqual(self.ask("GET", f"{place}/{number}")[0], 404)
        self.assertEqual(self.ask("GET", f"{place}/1")[0], 404)
        # Python calls a raised 2 a digit, but can't read it as a number.
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=30) as raw:
            raw.sendall(f"GET {API}{place}/\xb2 HTTP/1.0\r\nCookie: {self.cookie}\r\n\r\n".encode("latin-1"))
            self.assertIn(b" 404 ", raw.makefile("rb").readline())

    def test_what_a_script_says_is_checked(self):
        results = server.Results(self.runner.folders)
        self.make({"a.png": "a", ".hidden/b.png": "b"})
        (self.dir.parent / "outside.png").write_text("c")
        lines = [self.dir / "a.png", self.dir / "a.png", self.dir.parent / "outside.png", self.dir / ".hidden/b.png", self.dir,
                 self.dir / "missing.png"]
        Path(results.list).write_text("".join(json.dumps(str(line)) + "\n" for line in lines) + '5\n[]\n"half', encoding="ascii")
        results.collect()
        self.assertEqual([item["name"] for item in results.describe()], ["a.png"])
        self.assertFalse(Path(results.list).exists())

    def test_a_link_in_its_place_is_refused(self):
        self.make({"a.png": "a"})
        (self.dir.parent / "secret.png").write_text("secret")
        place = self.made("a.png") + "/0"
        (self.dir / "a.png").unlink()
        try:
            (self.dir / "a.png").symlink_to(self.dir.parent / "secret.png")
        except OSError:
            self.skipTest("this system doesn't allow links")
        self.assertEqual(self.ask("GET", place)[0], 403)

    def test_a_script_that_can_not_start_leaves_no_list(self):
        with mock.patch.object(tempfile, "tempdir", str(self.dir)), \
                mock.patch.object(server.subprocess, "Popen", side_effect=OSError("no")):
            self.assertEqual(self.ask("POST", "/scripts/find_duplicates/runs", {"folder": str(self.dir)})[0], 400)
        self.assertEqual(self.names(), [])


class MetricsTest(WebTest):
    def test_counting(self):
        self.ask("POST", "/session", {"password": "wrong"})
        self.sign_in()
        self.finish(self.start("find_duplicates", folder=str(self.dir)))
        self.finish(self.start("find_duplicates", folder=str(self.dir), min_size="x"))
        self.finish(self.start("find_duplicates", folder=str(self.dir)))
        status, text, headers = self.ask("GET", "/metrics")
        self.assertEqual((status, headers["Content-Type"]), (200, "text/plain; version=0.0.4; charset=utf-8"))
        for line in ('helpful_runs_total{script="find_duplicates",result="done"} 2',
                     'helpful_runs_total{script="find_duplicates",result="failed"} 1', "helpful_runs_running 0",
                     "helpful_wrong_passwords_total 1", 'helpful_http_requests_total{method="POST",status="403"} 1'):
            self.assertIn(f"\n{line}\n", text)
        for line in text.splitlines():
            self.assertRegex(line, r'^(# (HELP|TYPE) helpful_\w+ .+|helpful_\w+(\{\w+="\w+"(,\w+="\w+")*\})? [\d.e+-]+)$')


class DescriptionTest(WebTest):
    def test_describes_exactly_what_there_is(self):
        described = set()
        for path, methods in SPEC["paths"].items():
            for method, details in methods.items():
                script = re.fullmatch(r"/scripts/(\w+)/runs", path)
                described.add((method.upper(), "/scripts/{script}/runs" if script else path,
                               "start_run" if script else details["operationId"]))
        actual = {(method, re.sub(r"\(\?P<(\w+)>\\w\+\)", r"{\1}", pattern.pattern)[len(API):].replace("\\", ""), name)
                  for method, pattern, name in server.ROUTES}
        self.assertEqual(described, actual)
        for method, path, name in actual:
            if name != "start_run":
                details = SPEC["paths"][path][method.lower()]
                self.assertEqual(details.get("security") == [], name in server.WITHOUT_SIGNING_IN, name)

    def test_every_option_is_described(self):
        for item in SCRIPTS:
            body = SPEC["paths"][f"/scripts/{item['id']}/runs"]["post"]["requestBody"]["content"]["application/json"]
            names = {option["name"] for option in item["options"]} - {"apply"}
            self.assertEqual(set(body["schema"]["properties"]), names)
            self.assertLessEqual(set(body["schema"].get("required", [])), set(body["example"]))
            self.assertLessEqual(set(body["example"]), names)

    def test_the_saved_files_are_up_to_date(self):
        result = subprocess.run([sys.executable, str(ROOT / "webapp" / "openapi.py"), "--check"], stdout=subprocess.PIPE)
        self.assertEqual(result.returncode, 0, result.stdout.decode())

    def test_the_postman_collection_has_every_request(self):
        collection = openapi.postman(SPEC)
        requests = [item["request"] for folder in collection["item"] for item in folder["item"]]
        self.assertEqual(len(requests), sum(map(len, SPEC["paths"].values())))
        for folder in collection["item"]:  # or running a whole folder would ask for a run that was just removed
            methods = [item["request"]["method"] for item in folder["item"]]
            self.assertNotIn("DELETE", methods[:len(methods) - methods.count("DELETE")])
        known = {variable["key"] for variable in collection["variable"]}
        self.assertLessEqual(set(re.findall(r"{{(\w+)}}", json.dumps(collection))), known)

    @unittest.skipUnless(validate, "openapi-spec-validator is not installed")
    def test_the_description_is_valid_and_true(self):
        validate(SPEC)
        self.sign_in()
        self.make({"a.txt": "a"})
        run = self.finish(self.start("tidy_folder", folder=str(self.dir)))
        for method, path, real, data in (
                ("get", "/info", None, None), ("get", "/scripts", None, None), ("get", "/runs", None, None),
                ("get", "/scripts/{script}", "/scripts/find_space", None), ("get", "/health", None, None),
                ("get", "/runs/{run}", f"/runs/{run['id']}", None), ("get", "/runs/{run}", "/runs/missing", None),
                ("post", "/files", None, {"path": str(self.dir)}), ("post", "/files", None, {}),
                ("post", "/session", None, {"password": PASSWORD}), ("post", "/session", None, {"password": "wrong"}),
                ("post", "/runs/{run}/apply", f"/runs/{run['id']}/apply", {}),
                ("post", "/runs/{run}/stop", f"/runs/{run['id']}/stop", {})):
            with self.subTest(path, method=method):
                status, answer, headers = self.ask(method.upper(), real or path, data)
                schema = SPEC["paths"][path][method]["responses"][str(status)]["content"][headers.get_content_type()]
                jsonschema.validate(answer, {**schema["schema"], "components": SPEC["components"]})


del WebTest  # or its tests would run here too


if __name__ == "__main__":
    unittest.main()
