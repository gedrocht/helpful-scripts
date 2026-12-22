"""Tests for the page of the web app, in a real browser. They need Playwright, and Chrome."""
import os
import re
import unittest
from unittest import mock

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
        self.page.route(re.compile("/api/jobs/"), held.append)  # so that the preview seems to be running still
        self.preview(folder=str(self.dir), find="a", replace="b")
        self.status("Running")
        self.page.locator("#field-replace").fill("c")
        self.page.unroute(re.compile("/api/jobs/"))
        for route in held:
            route.continue_()
        self.status("Finished")
        expect(self.page.get_by_text("You changed the options")).to_be_visible()
        expect(self.button("Apply these changes")).to_have_count(0)
        self.button("Preview").click()
        self.button("Apply these changes").click()
        expect(self.page.locator("pre.output")).to_contain_text("1 file(s) renamed")
        self.assertEqual(self.names(), ["c.txt"])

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


del WebTest  # or its tests would run here too


if __name__ == "__main__":
    unittest.main()
