"""Tests for the page of the web app, in a real browser. They need Playwright, and Chrome."""
import json
import os
import re
import threading
import unittest
from pathlib import Path
from unittest import mock

from tests.video.media import ffmpeg, needs_ffmpeg
from tests.webapp.test_server import PASSWORD, SCRIPTS, WebTest, server

try:
    from playwright.sync_api import Error, expect, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class PageTest(WebTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        # The Chrome that is installed already, so that nothing has to be downloaded.
        try:
            cls.browser = playwright.chromium.launch(channel="chrome")
        except Error as error:
            if "is not found" not in str(error) or os.environ.get("CI"):  # GitHub sets CI, and must not skip these
                raise
            raise unittest.SkipTest("Chrome is not installed") from error
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        super().setUp()
        self.problems = []
        context = self.browser.new_context()
        self.addCleanup(context.close)
        self.page = context.new_page()
        self.page.set_default_timeout(15_000)
        self.page.on("pageerror", lambda error: self.problems.append(str(error)))
        self.page.on("console", self.hear)
        self.url = f"http://127.0.0.1:{self.server.server_port}/"
        self.page.goto(self.url)

    def hear(self, message):
        # Chrome itself mentions every refused request, such as before signing in.
        if message.type == "error" and "Failed to load resource" not in message.text:
            self.problems.append(message.text)

    def tearDown(self):
        self.assertEqual(self.problems, [], "the page has errors")
        super().tearDown()

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def enter(self, script=""):
        """Sign in, and open the page of a script."""
        self.page.get_by_label("Password").fill(PASSWORD)
        self.button("Sign in").click()
        expect(self.page.get_by_role("heading", name="Choose a script")).to_be_visible()
        if script:
            self.open(script)

    def open(self, script):
        self.page.evaluate("place => { location.hash = place; }", f"#/{script}")
        heading = script.replace("_", " ").capitalize().replace("gif", "GIF")
        expect(self.page.get_by_role("heading", level=1)).to_have_text(heading)

    def status(self, text):
        expect(self.page.get_by_role("status")).to_have_text(text, timeout=30_000)


class SigningInTest(PageTest):
    def test_signing_in_and_out(self):
        self.page.get_by_label("Password").fill("wrong")
        self.button("Sign in").click()
        expect(self.page.get_by_role("alert")).to_have_text("That password isn't right.")
        self.enter()
        self.page.reload()
        expect(self.page.get_by_role("heading", name="Choose a script")).to_be_visible()
        self.button("Sign out").click()
        expect(self.page.get_by_label("Password")).to_be_visible()

    def test_a_session_that_ended_asks_for_the_password(self):
        self.enter("find_duplicates")
        self.server.doorkeeper.sessions.clear()
        self.button("Choose folder").click()
        expect(self.page.get_by_label("Password")).to_be_visible()

    def test_says_when_the_web_app_is_gone(self):
        self.enter("tidy_folder")
        self.page.get_by_label("Folder", exact=True).fill(str(self.dir))
        self.page.route("**/api/**", lambda route: route.abort())
        self.button("Preview").click()
        expect(self.page.get_by_role("alert").first).to_have_text("The web app doesn't answer. Is it still running?")


class FormTest(PageTest):
    def test_every_script_has_a_working_form(self):
        self.enter()
        links = self.page.locator("nav section a")
        self.assertEqual(links.count(), len(SCRIPTS))
        for script in SCRIPTS:
            with self.subTest(script["id"]):
                self.open(script["id"])
                names = [option["name"] for option in script["options"] if option["name"] != "apply"]
                for name in names:
                    self.assertEqual(self.page.locator(f"#field-{name}").count(), 1, name)
                self.assertEqual(self.page.locator("form .help:text-matches('--|\\\\.py|undefined|null')").count(), 0)

    def test_filling_in_one_choice_empties_the_other(self):
        self.enter("compress_video")
        target = self.page.locator("#field-target_mb")
        quality = self.page.locator("#field-quality")
        target.fill("25")
        quality.select_option("low")
        expect(target).to_have_value("")
        target.fill("25")
        expect(quality).not_to_have_value("low")

    def test_finding_a_script(self):
        self.enter()
        self.page.get_by_label("Find a script").fill("gif")
        shown = self.page.locator("nav section a:visible")
        self.assertIn("Video to GIF", shown.all_text_contents())
        self.assertLess(shown.count(), len(SCRIPTS))
        expect(self.page.locator("nav").get_by_role("heading", name="System")).to_be_hidden()  # nothing there fits

    def test_fits_a_phone(self):
        self.enter()
        self.page.set_viewport_size({"width": 360, "height": 740})
        for script in SCRIPTS:
            with self.subTest(script["id"]):
                self.open(script["id"])
                self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 360)
        link = self.page.locator("nav").get_by_role("link", name="Tidy folder")
        expect(link).to_be_hidden()
        self.button("Menu").click()
        link.click()
        expect(self.page.get_by_role("heading", level=1)).to_have_text("Tidy folder")


class ChooserTest(PageTest):
    def test_choosing_several_files(self):
        self.make({"clips/a.mp4": "", "clips/b.mp4": "", "clips/c.mp4": "", "clips/notes.txt": ""})
        self.enter("join_videos")
        self.button("Choose files").click()
        chooser = self.page.get_by_role("dialog")
        for name in (str(self.dir), "clips"):
            chooser.get_by_role("button", name=name, exact=True).click()
        expect(chooser.get_by_role("checkbox")).to_have_count(4)
        chooser.get_by_label("Filter").fill(".MP4")
        expect(chooser.get_by_role("checkbox")).to_have_count(3)
        chooser.get_by_role("button", name="Select all 3").click()
        chooser.get_by_role("button", name="Select none").click()
        expect(chooser.get_by_role("checkbox", checked=True)).to_have_count(0)
        chooser.get_by_role("button", name="Select all 3").click()
        chooser.get_by_role("button", name="Add 3 files").click()
        files = self.page.locator(".files li > span")
        expect(files).to_have_text(["a.mp4", "b.mp4", "c.mp4"])
        # Their order is the order of the joined video.
        self.page.get_by_role("button", name=f"Move {self.dir / 'clips' / 'c.mp4'} up").click()
        self.page.get_by_role("button", name=f"Remove {self.dir / 'clips' / 'a.mp4'}").click()
        expect(files).to_have_text(["c.mp4", "b.mp4"])
        self.button("Add more").click()
        chooser.get_by_role("button", name="Cancel").click()
        expect(files).to_have_text(["c.mp4", "b.mp4"])

    def test_the_filter_finds_files_that_are_not_shown(self):
        self.make({"a.mp4": "", "b.mp4": "", "c.mp4": ""})
        self.enter("join_videos")
        with mock.patch.object(server, "MOST_LISTED", 2):
            self.button("Choose files").click()
            chooser = self.page.get_by_role("dialog")
            chooser.get_by_role("button", name=str(self.dir), exact=True).click()
            expect(chooser.get_by_role("alert")).to_contain_text("Only the first 2 are shown")
            chooser.get_by_label("Filter").fill("C.")
            expect(chooser.get_by_text("c.mp4")).to_be_visible()
            chooser.get_by_label("Filter").fill("")
            expect(chooser.get_by_role("checkbox")).to_have_count(2)

    def test_choosing_a_folder(self):
        self.make({"photos/a.jpg": ""})
        self.enter("tidy_folder")
        chooser = self.page.get_by_role("dialog")
        self.button("Choose folder").click()
        expect(chooser.get_by_role("button", name="Use this folder")).to_be_disabled()  # no folder is open yet
        for name in (str(self.dir), "photos", "Use this folder"):
            chooser.get_by_role("button", name=name, exact=True).click()
        expect(self.page.locator("#field-folder")).to_have_value(str(self.dir / "photos"))
        self.button("Choose folder").click()
        self.page.keyboard.press("Escape")
        expect(self.page.locator("#field-folder")).to_have_value(str(self.dir / "photos"))


class RunTest(PageTest):
    def preview(self, **fields):
        for name, value in fields.items():
            self.page.locator(f"#field-{name}").fill(value)
        self.button("Preview").click()

    def test_preview_then_apply(self):
        self.make({"IMG_1.jpg": "1"})
        self.enter("bulk_rename")
        self.preview(folder=str(self.dir), find="IMG_", replace="")  # an empty replacement is allowed
        self.status("Finished")
        self.assertEqual(self.names(), ["IMG_1.jpg"])
        self.button("Apply these changes").click()
        expect(self.page.locator("pre.output")).to_contain_text("1 file(s) renamed")
        self.status("Finished")
        self.assertEqual(self.names(), ["1.jpg"])
        expect(self.button("Apply these changes")).to_have_count(0)
        expect(self.page.locator("main")).not_to_contain_text("null")

    def test_a_changed_form_needs_a_new_preview(self):
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        self.preview(folder=str(self.dir), find="a", replace="b")
        expect(self.button("Apply these changes")).to_be_visible()
        self.page.locator("#field-replace").fill("c")
        expect(self.button("Apply these changes")).to_have_count(0)

    def test_a_form_changed_during_the_preview_needs_a_new_one(self):
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        held = []
        self.page.route(re.compile("/api/v1/runs/"), held.append)  # so that the preview seems to be running still
        self.preview(folder=str(self.dir), find="a", replace="b")
        self.status("Running")
        self.page.locator("#field-replace").fill("c")
        for route in held:
            route.continue_()
        self.page.unroute(re.compile("/api/v1/runs/"))
        self.status("Finished")
        expect(self.page.get_by_text("You changed the options")).to_be_visible()
        expect(self.button("Apply these changes")).to_have_count(0)
        self.button("Preview").click()
        self.button("Apply these changes").click()
        expect(self.page.locator("pre.output")).to_contain_text("1 file(s) renamed")
        self.assertEqual(self.names(), ["c.txt"])

    def test_a_refused_preview_does_not_bring_back_the_old_one(self):
        """What a preview shows must be what applying it does, also if the next preview couldn't start."""
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        held = []
        self.page.route(re.compile("/api/v1/runs/"), held.append)  # so that the preview seems to be running still
        self.preview(folder=str(self.dir), find="a", replace="b")
        self.status("Running")
        self.page.locator("#field-replace").fill("c")
        with mock.patch.object(server, "MOST_RUNNING", 0):
            self.button("Preview").click()
            expect(self.page.get_by_text("running already")).to_be_visible()
        for route in held:
            route.continue_()
        self.page.unroute(re.compile("/api/v1/runs/"))
        self.status("Finished")
        expect(self.page.get_by_text("You changed the options")).to_be_visible()
        expect(self.button("Apply these changes")).to_have_count(0)

    def test_a_cancelled_choice_keeps_the_preview(self):
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        self.preview(folder=str(self.dir), find="a", replace="b")
        expect(self.button("Apply these changes")).to_be_visible()
        self.button("Choose folder").click()
        self.page.get_by_role("dialog").get_by_role("button", name="Cancel").click()
        expect(self.page.get_by_role("dialog")).to_be_hidden()
        self.button("Apply these changes").click()
        expect(self.page.locator("pre.output")).to_contain_text("1 file(s) renamed")

    def test_the_output_arrives_while_the_script_runs(self):
        self.make({f"{number}.txt": "x" for number in range(3)})
        self.enter("find_duplicates")
        with mock.patch.object(server.Handler, "send_event", autospec=True, side_effect=server.Handler.send_event) as sent:
            self.page.locator("#field-folder").fill(str(self.dir))
            self.button("Run").click()
            self.status("Finished")
        self.assertEqual(sent.call_args[0][1], "end")
        expect(self.page.locator("pre.output")).to_contain_text("1 set(s) of duplicates found")

    def test_a_lost_connection_is_picked_up_again(self):
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        lost = []
        real = server.Handler.follow_run

        def drop_once(handler, data, run):
            if lost:
                return real(handler, data, run)
            lost.append(run)
            raise ConnectionResetError
        with mock.patch.object(server.Handler, "follow_run", drop_once):
            self.preview(folder=str(self.dir), find="a", replace="b")
            self.status("Finished")
        self.assertEqual(len(lost), 1)
        self.assertEqual(self.page.locator("pre.output").text_content().count("a.txt"), 1)

    def test_a_hidden_tab_leaves_the_connection_to_others(self):
        # Browsers open only 6 to one address, and a seventh tab with a running script would never load.
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        go, asked = threading.Event(), []
        self.addCleanup(go.set)
        real = server.Handler.follow_run

        def count(handler, data, run):
            asked.append(run)
            return real(handler, data, run)

        def hide(hidden):
            self.page.evaluate("""hidden => {
                Object.defineProperty(document, "hidden", {value: hidden, configurable: true});
                document.dispatchEvent(new Event("visibilitychange"));
            }""", hidden)
        with mock.patch.object(server.Handler, "follow_run", count), \
                mock.patch.object(server.Job, "ended", property(
                    lambda job: job.__dict__.get("ended") if go.is_set() else None,
                    lambda job, value: job.__dict__.update(ended=value)), create=True):
            self.preview(folder=str(self.dir), find="a", replace="b")
            expect(self.page.locator("pre.output")).to_contain_text("Preview only")
            free = self.server.followers._value
            hide(True)
            for _ in range(50):
                if self.server.followers._value > free:
                    break
                self.page.wait_for_timeout(100)
            self.assertEqual(self.server.followers._value, server.MOST_FOLLOWERS)
            hide(False)
            for _ in range(50):
                if len(asked) == 2:
                    break
                self.page.wait_for_timeout(100)
            go.set()
            self.status("Finished")
        self.assertEqual(len(asked), 2)
        self.assertEqual(self.page.locator("pre.output").text_content().count("Preview only"), 1)

    def test_applying_can_be_tried_again(self):
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        self.preview(folder=str(self.dir), find="a", replace="b")
        expect(self.button("Apply these changes")).to_be_visible()  # or the preview itself would be refused
        with mock.patch.object(server, "MOST_RUNNING", 0):
            self.button("Apply these changes").click()
            expect(self.page.get_by_text("running already")).to_be_visible()
        self.button("Apply these changes").click()
        expect(self.page.locator("pre.output")).to_contain_text("1 file(s) renamed")

    def test_keeps_trying_when_the_web_app_is_away_for_a_while(self):
        self.make({"a.txt": "1"})
        self.enter("bulk_rename")
        away = {"events": 0, "run": 0}
        self.page.route("**/events?*", lambda route: self.fail_once(away, "events", route, status=502))
        self.page.route(re.compile(r"/runs/\w+$"), lambda route: self.fail_once(away, "run", route))
        self.preview(folder=str(self.dir), find="a", replace="b")
        self.status("Finished")
        self.assertEqual(away["events"], 1)
        self.assertGreaterEqual(away["run"], 2)

    @staticmethod
    def fail_once(counts, name, route, status=None):
        counts[name] += 1
        if counts[name] > 1:
            route.continue_()
        elif status:
            route.fulfill(status=status)
        else:
            route.abort()

    def test_shows_the_request_to_the_api(self):
        self.make({"it's.txt": "1"})
        self.enter("find_duplicates")
        self.page.locator("#field-folder").fill(str(self.dir))
        self.page.locator("#field-min_size").fill("2")
        self.button("Run").click()
        self.status("Finished")
        self.page.get_by_text("The same with the API").click()
        shown = self.page.locator("details[open] pre")
        expect(shown).to_contain_text(f"{self.url}api/v1/scripts/find_duplicates/runs")
        expect(shown).to_contain_text('"min_size":2')

    @needs_ffmpeg
    def test_shows_pictures_videos_and_sound(self):
        self.sign_in()
        self.enter()
        ffmpeg("-f", "lavfi", "-i", "testsrc=s=64x48:d=1:r=5", "-f", "lavfi", "-i", "sine=d=1", "-pix_fmt", "yuv420p",
               self.dir / "a.mp4")
        for script, tag, size in (("preview_sheet", "img", "naturalWidth"), ("trim_video", "video", "videoWidth"),
                                  ("extract_audio", "audio", "duration")):
            with self.subTest(script):
                self.open(script)
                run = self.start(script, **({"inputs": [str(self.dir / "a.mp4")]} if script != "trim_video" else
                                            {"input": str(self.dir / "a.mp4"), "end": "0:00.5", "exact": True}))
                self.page.evaluate("place => { location.hash = place; }", f"#/runs/{run['id']}")
                self.status("Finished")
                results = self.page.get_by_role("region", name="Results", exact=True)
                expect(results.locator(tag)).to_have_count(1)
                # Not wait_for_function, because the page's security rules stop it whenever it has to look twice.
                results.locator(tag).evaluate("""(item, size) => new Promise((done, failed) => {
                    const end = Date.now() + 20000;
                    const look = () => item[size] > 0 ? done() : Date.now() > end ? failed(Error(size)) : setTimeout(look, 50);
                    look();
                })""", size)
                with self.page.expect_download() as saving:
                    results.get_by_role("link", name="Save").click()
                made = self.runner.find(run["id"]).results.found[0][0]
                self.assertEqual(saving.value.suggested_filename, made.name)
                self.assertEqual(Path(str(saving.value.path())).read_bytes(), made.read_bytes())

    def test_a_result_that_can_not_be_shown_can_still_be_saved(self):
        self.sign_in()
        self.enter()
        self.make({"a.csv": "name\nAda\n", "<b>.png" if os.name != "nt" else "b.png": "no picture"})
        run = self.finish(self.start("convert_table", inputs=[str(self.dir / "a.csv")], to="json"))
        found = self.runner.find(run["id"]).results.found
        found += [(path, 10) for path in self.dir.glob("*.png")]
        self.page.evaluate("place => { location.hash = place; }", f"#/runs/{run['id']}")
        results = self.page.get_by_role("region", name="Results", exact=True)
        expect(results.get_by_role("heading")).to_have_text("2 results")
        expect(results.get_by_role("link", name="Save")).to_have_count(2)
        expect(results).to_contain_text("This browser can't show this file")

    def test_mistakes_are_explained(self):
        self.enter("tidy_folder")
        self.preview(folder=str(self.dir.parent))
        expect(self.page.get_by_role("alert").first).to_contain_text("outside the folders")

    def test_stopping(self):
        self.make({"a" * 40 + "!": ""})
        self.enter("bulk_rename")
        self.page.locator("#field-regex").check()
        self.preview(folder=str(self.dir), find="(a+)+$", replace="b")  # takes practically forever
        self.status("Running")
        away = {"stop": 0}
        self.page.route("**/stop", lambda route: self.fail_once(away, "stop", route))
        self.button("Stop").click()
        expect(self.page.get_by_text("doesn't answer")).to_be_visible()
        self.button("Stop").click()
        self.status("Stopped")

    def test_recent_runs_bring_back_the_form_and_the_output(self):
        self.make({"a": "same", "b": "same"})
        self.enter("find_duplicates")
        self.page.locator("#field-folder").fill(str(self.dir))
        self.button("Run").click()
        self.status("Finished")
        self.page.get_by_role("link", name="Recent runs").click()
        self.page.get_by_role("table").get_by_role("link", name="Find duplicates").click()
        expect(self.page.locator("#field-folder")).to_have_value(str(self.dir))
        expect(self.page.locator("pre.output")).to_contain_text("1 set(s) of duplicates found")

    def test_several_names_with_spaces_in_one_field(self):
        self.make({"a.csv": "First name,Age,City\nAda,36,London\n"})
        self.sign_in()
        self.enter()
        run = self.finish(self.start("clean_table", inputs=[str(self.dir / "a.csv")], column=["City"], overwrite=True))
        self.page.evaluate("place => { location.hash = place; }", f"#/runs/{run['id']}")
        self.page.locator("#field-column").fill("First name , Age,")
        self.button("Run").click()
        expect(self.page.locator("details pre").first).to_contain_text("First name")  # so this is the new run
        self.status("Finished")
        self.assertIn("First name,Age\n", (self.dir / "a-clean.csv").read_text())

    @unittest.skipUnless(os.name == "posix", "these names are not allowed on Windows")
    def test_file_names_are_never_taken_for_html(self):
        name = "<img src=x onerror=alert(1)>.txt"
        self.make({name: "1"})
        self.enter("tidy_folder")
        self.preview(folder=str(self.dir))
        expect(self.page.locator("pre.output")).to_contain_text(name)
        self.button("Choose folder").click()
        expect(self.page.get_by_role("dialog").get_by_text(name)).to_be_visible()
        self.assertEqual(self.page.locator("img").count(), 0)


class ApiPageTest(PageTest):
    def test_needs_signing_in(self):
        self.page.goto(f"{self.url}api/docs")
        expect(self.page.get_by_role("link", name="Sign in to the web app")).to_be_visible()

    def test_a_script_can_be_run_from_the_description(self):
        self.make({"a": "same", "b": "same"})
        self.enter()
        self.page.get_by_role("link", name="API", exact=True).click()
        expect(self.page.get_by_role("heading", name="Helpful scripts")).to_be_visible()
        # The checks of the API's own description are in test_api.py. This is about the page and its limits.
        self.page.locator("#tag-files_scripts, [id^='operations-tag-files_scripts']").first.click()
        block = self.page.locator("#operations-files_scripts-find_duplicates")
        block.locator("button").first.click()
        block.locator("textarea").fill(json.dumps({"folder": str(self.dir)}))
        block.get_by_role("button", name="Execute").click()
        expect(block.locator(".live-responses-table tbody .response-col_status").first).to_contain_text("201")
        self.runner.stop_all()


del WebTest  # or its tests would run here too


if __name__ == "__main__":
    unittest.main()
