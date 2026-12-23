"""Checks that every script is documented, so that the pages can't fall behind the code."""
import ast
import functools
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULES = sorted((ROOT / "scripts").rglob("*.py"))
SCRIPTS = [path for path in MODULES if not path.stem.endswith("_common")]  # those are only imported
PAGES = {ROOT / "docs" / path.parent.name / f"{path.stem}.md": path for path in SCRIPTS}


def read(path):
    return path.read_text(encoding="utf-8")


def slug(heading):
    """The name GitHub gives a heading in links."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


@functools.lru_cache(maxsize=None)
def options_of(script):
    """The names of all options that --help of a script shows."""
    text = subprocess.run([sys.executable, str(script), "--help"], check=True, stdout=subprocess.PIPE).stdout.decode()
    return set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", text))


class DocsTest(unittest.TestCase):
    def test_every_script_has_a_page_with_every_option(self):
        self.assertTrue(SCRIPTS)
        for page, script in PAGES.items():
            with self.subTest(script.name):
                self.assertTrue(page.is_file(), f"write {page.relative_to(ROOT)}")
                options = options_of(script) - {"--help"}
                documented = set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", read(page)))
                self.assertEqual(options - documented, set(), "options missing from the page")
                rows = "\n".join(re.findall(r"^\| (`-[^|]*)\|", read(page), re.M))
                listed = set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", rows))
                self.assertEqual(listed - options, set(), "the table lists options that the script doesn't have")

    def test_examples_use_scripts_and_options_that_exist(self):
        paths = {path.stem: path for path in SCRIPTS}
        found = set()
        for page in [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]:
            for name, options in re.findall(r"^(?:.*scripts/\w+/|.*helpful(?:\.py)? )?(\w+)(?:\.py)? (.*)$", read(page), re.M):
                if name in paths:
                    options = re.sub(r"\s#.*", "", options)  # a remark behind the command
                    found |= {(page.name, name, option) for option in re.findall(r"(?<=\s)--[a-z][a-z-]*", f" {options}")}
        self.assertGreater(len(found), 60)
        for page, name, option in sorted(found):
            with self.subTest(page=page, script=name, option=option):
                self.assertIn(option, options_of(paths[name]))

    def test_examples_name_scripts_that_exist(self):
        names = {path.stem for path in SCRIPTS} | {"job", "list", "find", "docs", "web", "doctor", "install", "help"}
        for page in [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]:
            for block in re.findall(r"^ *```sh\n(.*?)```", read(page), re.S | re.M):
                for name in re.findall(r"\bhelpful(?:\.py)? ([a-z]\w*)", block):
                    with self.subTest(page=page.name, name=name):
                        self.assertIn(name, names)

    def test_every_page_has_a_script_and_is_linked(self):
        for page in (ROOT / "docs").glob("*/*.md"):
            with self.subTest(page.name):
                self.assertIn(page, PAGES, "there is no script for this page")
                link = f"{page.parent.name}/{page.name}"
                self.assertIn(f"({link})", read(ROOT / "docs" / "README.md"))
                self.assertIn(f"(docs/{link})", read(ROOT / "README.md"))

    def test_links_between_pages_work(self):
        for page in [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]:
            for link in re.findall(r"\]\(([^)\s]+)\)", read(page)):
                if re.match(r"[a-z]+:", link):
                    continue
                name, _, anchor = link.partition("#")
                target = page.parent / name if name else page
                with self.subTest(page=page.name, link=link):
                    self.assertTrue(target.exists())
                    if anchor:
                        self.assertIn(anchor, map(slug, re.findall(r"^#+ (.+)$", read(target), re.M)))

    def test_every_function_has_a_docstring(self):
        for path in [*MODULES, *(ROOT / "webapp").glob("*.py"), *(ROOT / "toolkit").glob("*.py"), ROOT / "helpful.py"]:
            tree = ast.parse(read(path))
            classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
            for parent in [tree, *classes]:
                for node in [parent, *parent.body]:
                    if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
                        name = getattr(node, "name", "the file")
                        with self.subTest(file=path.name, name=name):
                            self.assertTrue(name == "main" or ast.get_docstring(node), "add a docstring")


if __name__ == "__main__":
    unittest.main()
