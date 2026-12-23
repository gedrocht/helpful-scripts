"""Checks that the documentation website is complete and that its links work."""
import importlib.util
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, SCRIPTS
from tests.video.media import needs_ffmpeg

# The website is built with a current Python. The scripts also run on 3.8.
CAN_BUILD = sys.version_info >= (3, 10) and all(map(importlib.util.find_spec, ("markdown", "pygments")))


def load(name):
    """Return one of the programs in website/ as a module."""
    spec = importlib.util.spec_from_file_location(f"website_{name}", ROOT / "website" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Page(HTMLParser):
    """The links, the loaded files and the names that a page can be linked to."""

    def __init__(self, path):
        super().__init__()
        self.links, self.loads, self.names = [], [], []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        self.names += [values["id"]] if "id" in values else []
        if tag == "a":
            self.links.append(values["href"])
        else:
            self.loads += [values[name] for name in ("href", "src") if name in values]


@unittest.skipUnless(CAN_BUILD, "needs Python 3.10 and requirements-dev.txt")
class WebsiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.site = Path(temp.name)
        cls.builder = load("build")
        cls.builder.build(cls.site)
        cls.pages = {path: Page(path) for path in cls.site.rglob("*.html")}

    def test_every_page_is_there_and_in_the_menu(self):
        start = (self.site / "index.html").read_text(encoding="utf-8")
        for path in (ROOT / "docs").rglob("*.md"):
            if path.stem in self.builder.START:
                continue
            url = path.relative_to(ROOT / "docs").with_suffix(".html").as_posix()
            with self.subTest(url):
                self.assertTrue((self.site / url).is_file())
                self.assertIn(f'<li><a href="{url}">', start)

    def test_links_work(self):
        for path, page in self.pages.items():
            self.assertEqual(len(page.names), len(set(page.names)), f"{path.name} uses a name twice")
            for link in page.links:
                if link.startswith("https:"):
                    continue
                with self.subTest(page=path.name, link=link):
                    name, _, anchor = link.partition("#")
                    target = (path.parent / name).resolve() if name else path
                    self.assertTrue(target.is_file())
                    if anchor:
                        self.assertIn(anchor, next(p for f, p in self.pages.items() if f.samefile(target)).names)

    def test_only_links_to_our_own_pages_are_changed(self):
        text = "# T\n\n[a](files/a.md#b) [c](https://example.com/README.md)"
        self.assertEqual(re.findall('href="([^"]+)"', self.builder.render(text)[1]),
                         ["files/a.html#b", "https://example.com/README.md"])

    def test_nothing_is_loaded_from_elsewhere(self):
        for path, page in self.pages.items():
            for name in page.loads:
                with self.subTest(page=path.name, name=name):
                    self.assertTrue(name.startswith("data:") or (path.parent / name).is_file())
        for name in re.findall(r"url\(([^)]+)\)", (self.site / "style.css").read_text(encoding="utf-8")):
            self.assertTrue((self.site / name).is_file(), name)

    def test_code_reference_has_every_function(self):
        for path in [*SCRIPTS.rglob("*.py"), *(ROOT / "webapp").glob("*.py"), *(ROOT / "toolkit").glob("*.py")]:
            name = "web-app" if path.parent.name == "webapp" else path.parent.name
            page = (self.site / "code" / f"{name}.html").read_text(encoding="utf-8")
            for name in re.findall(r"^def (\w+)", path.read_text(encoding="utf-8"), re.M):
                if name != "main":
                    with self.subTest(file=path.name, name=name):
                        self.assertIn(f"{name}(", page)

    def test_a_forgotten_page_stops_the_build(self):
        with mock.patch.object(self.builder, "MANUAL", ["getting-started"]), \
                tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "glossary"):
            self.builder.build(folder)


@unittest.skipUnless(CAN_BUILD and importlib.util.find_spec("PIL"), "needs Python 3.10 and requirements-dev.txt")
class PicturesTest(unittest.TestCase):
    def setUp(self):
        self.pictures = load("pictures")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def test_the_picture_of_the_effects_has_all_of_them(self):
        from PIL import Image
        blank = Image.new("RGB", (320, 214))
        names = ["the original", *self.pictures.EFFECTS]
        with Image.open(ROOT / "docs" / "pictures" / "effects.jpg") as made:
            self.assertEqual(made.size, self.pictures.sheet([(name, blank) for name in names], 4, blank.size).size,
                             "run website/pictures.py")

    def test_every_example_is_on_a_page(self):
        text = "".join(path.read_text(encoding="utf-8") for path in (ROOT / "docs").rglob("*.md"))
        for path in (ROOT / "docs" / "pictures").iterdir():
            with self.subTest(path.name):
                self.assertIn(f"pictures/{path.name}", text)
        for name in self.pictures.SHEETS:
            self.assertTrue((ROOT / "docs" / "pictures" / name).is_file(), name)

    @needs_ffmpeg
    def test_examples_are_made_by_the_scripts(self):
        sample = self.dir / "sample.png"
        self.pictures.landscape().save(sample)
        with mock.patch.object(self.pictures, "EFFECTS", ["negative"]):
            result = self.pictures.effects(self.dir, sample)
        self.assertEqual(result.size, (4 * 336 - 16, 250))
        sun = (230, 83)
        before, after = result.getpixel(sun), result.getpixel((sun[0] + 336, sun[1]))
        for old, new in zip(before, after):
            self.assertAlmostEqual(255 - old, new, delta=12)


if __name__ == "__main__":
    unittest.main()
