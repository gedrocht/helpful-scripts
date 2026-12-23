#!/usr/bin/env python3
"""Build the documentation website from docs/ and from the descriptions in the code."""
import argparse
import ast
import json
import re
import shutil
from html import escape, unescape
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DOCS = ROOT / "docs"
CODE = "https://github.com/gedrocht/helpful-scripts/blob/main/"
NAME = "Helpful scripts"

# The pages that aren't about one script, in the order of the menu.
MANUAL = ["getting-started", "recipes", "command", "jobs", "web-app", "api", "troubleshooting", "glossary"]
TECHNICAL = ["how-it-works", "video-common", "adding-a-script", "testing", "website"]
# These two become the start page.
START = ["README", "overview"]

CATEGORIES = {
    "files": ("Files", "Sort, rename, compare and back up"),
    "video": ("Video", "Convert, cut, caption and add effects"),
    "audio": ("Audio", "Clean up, cut, mix and draw sound"),
    "images": ("Images", "Edit, combine, sort and protect photos"),
    "data": ("Data", "Convert, clean and sum up tables"),
    "system": ("System", "See what is wrong with a server"),
}


def slug(text, _separator=None):
    """The name that GitHub gives a heading in links, so that the same links work on both."""
    return re.sub(r"[^\w\- ]", "", unescape(text).strip().lower()).replace(" ", "-")


def fix_link(match):
    """Turn a link to a .md file in docs/ into one to the web page made from it."""
    link = match[1]
    if ":" not in link:
        link = re.sub(r"\.md(?=#|$)", ".html", link)
        link = re.sub(r"(^|/)(README|overview)\.html", r"\1index.html", link)
    return f'href="{link}"'


def render(text):
    """Return the title, the HTML without the title, and the headings (level, name, text) of a Markdown page."""
    converter = markdown.Markdown(
        extensions=["tables", "fenced_code", "codehilite", "toc", "sane_lists"],
        extension_configs={"codehilite": {"guess_lang": False}, "toc": {"slugify": slug}})
    html = converter.convert(text)
    title = unescape(re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)[1])
    html = re.sub(r"<h1[^>]*>.*?</h1>\n?", "", html, count=1, flags=re.S)
    html = re.sub(r'(?<=<a )href="([^"]+)"', fix_link, html)
    html = html.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    # Short names such as --apply stay in one piece at the end of a line. Longer ones may break.
    html = re.sub(r"<code>([^<\n]{1,30})</code>", r'<code class="short">\1</code>', html)
    headings = [(int(level), name, unescape(re.sub(r"<[^>]+>", "", label)))
                for level, name, label in re.findall(r'<h([23]) id="([^"]+)">(.*?)</h\1>', html, re.S)]
    html = re.sub(r'<h([23]) id="([^"]+)">(.*?)</h\1>',
                  r'<h\1 id="\2">\3 <a class="anchor" href="#\2" aria-label="Link to this section">#</a></h\1>', html)
    return re.sub(r"<[^>]+>", "", title), html, headings


def script_lists():
    """Return {category: [(name, what it does), ...]} from the tables in docs/README.md."""
    lists = {category: [] for category in CATEGORIES}
    text = (DOCS / "README.md").read_text(encoding="utf-8")
    for name, category, summary in re.findall(r"^\| \[(\w+)\]\((\w+)/\w+\.md\) \| (.+) \|$", text, re.M):
        lists[category].append((name, summary))
    return lists


def signature(node):
    """A function as it is called, such as "clock(seconds)"."""
    return f"{node.name}({ast.unparse(node.args)})"


def docstring(node):
    """A docstring as Markdown. Names in it, such as *args, aren't meant as formatting."""
    return re.sub(r"([*_<>\[\]])", r"\\\1", ast.get_docstring(node) or "")


def code_reference(title, folder):
    """Return a Markdown page with every function in one folder."""
    lines = [f"# Code reference: {title}", "",
             f"The functions in `{folder}/`, with the descriptions from the code. The names link to the code on GitHub."]
    paths = sorted((ROOT / folder).glob("*.py"), key=lambda p: (not p.stem.endswith("_common"), p.name))
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        source = CODE + path.relative_to(ROOT).as_posix()
        lines += ["", f"## {path.name}", "", docstring(tree)]
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                lines += ["", f"[`class {node.name}`]({source}#L{node.lineno})", "", docstring(node)]
                members = [(f"{node.name}.", member) for member in node.body if isinstance(member, ast.FunctionDef)]
            elif isinstance(node, ast.FunctionDef) and node.name != "main":
                members = [("", node)]
            else:
                continue
            for prefix, member in members:
                if member.name != "__init__":
                    lines += ["", f"[`{prefix}{signature(member)}`]({source}#L{member.lineno})", "", docstring(member)]
    return "\n".join(lines) + "\n"


def sections(url, title, html):
    """Yield (address, page, heading, text) for the search: one for each part of a page."""
    parts = re.split(r'<h[23] id="([^"]+)">(.*?) <a class="anchor".*?</h[23]>', html, flags=re.S)
    plain = [" ".join(unescape(re.sub(r"<[^>]+>", " ", part)).split()) for part in parts]
    yield url, title, "", plain[0]
    for index in range(1, len(parts), 3):
        yield f"{url}#{parts[index]}", title, plain[index + 1], plain[index + 2]


def menu(scripts, titles, current, base):
    """The list of all pages, with the current one marked."""
    def link(url, label):
        here = ' aria-current="page"' if url == current else ""
        return f'<li><a href="{base}{url}"{here}>{escape(label)}</a></li>'

    def group(label, links):
        return f"<h3>{label}</h3><ul>{''.join(links)}</ul>"

    pages = lambda names: [link(f"{name}.html", titles[f"{name}.html"]) for name in names]  # noqa: E731
    return "".join([
        "<h2>At a glance</h2>", f"<ul>{link('index.html', 'What this is')}</ul>",
        "<h2>Manual</h2>", f"<ul>{''.join(pages(MANUAL))}</ul>",
        *(group(CATEGORIES[category][0], [link(f"{category}/{name}.html", name) for name, _ in entries])
          for category, entries in scripts.items()),
        "<h2>Technical</h2>", f"<ul>{''.join(pages(TECHNICAL))}</ul>",
        group("Code reference", [link(f"code/{category}.html", CATEGORIES[category][0]) for category in scripts]
              + [link("code/toolkit.html", "The helpful command"), link("code/web-app.html", "Web app")]),
    ])


def contents(headings):
    """Links to the parts of a page, or nothing if it is short."""
    top = [(name, text) for level, name, text in headings if level == 2]
    if len(top) < 2:
        return ""
    links = "".join(f'<li><a href="#{name}">{escape(text)}</a></li>' for name, text in top)
    return f'<nav class="contents" aria-label="On this page"><h2>On this page</h2><ul>{links}</ul></nav>'


def fill(name, **values):
    """Put values into a template from this folder."""
    html = (HERE / name).read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda match: values[match[1]], html)


def start_page(scripts):
    """The body of the start page: what it is, every script, and where to go next."""
    groups = "".join(
        f'<section><h3>{title}</h3><p>{summary}</p><ul>'
        + "".join(f'<li><a href="{category}/{name}.html"><b>{escape(what)}</b><code>{name}</code></a></li>'
                  for name, what in scripts[category])
        + "</ul></section>"
        for category, (title, summary) in CATEGORIES.items())
    _, overview, headings = render((DOCS / "overview.md").read_text(encoding="utf-8"))
    count = sum(map(len, scripts.values()))
    return fill("start.html", groups=groups, overview=overview, count=str(count)), overview, headings


def build(output):
    """Write the whole site to a folder. Raise ValueError if a page in docs/ would be left out."""
    output = Path(output)
    scripts = script_lists()
    pages = {f"{path.stem}.html": path.read_text(encoding="utf-8") for path in DOCS.glob("*.md")}
    forgotten = set(pages) - {f"{name}.html" for name in MANUAL + TECHNICAL + START}
    for name in START:
        del pages[f"{name}.html"]
    for path in DOCS.glob("*/*.md"):
        if path.stem not in [name for name, _ in scripts.get(path.parent.name, [])]:
            forgotten.add(path.relative_to(DOCS).as_posix())
        pages[f"{path.parent.name}/{path.stem}.html"] = path.read_text(encoding="utf-8")
    if forgotten:
        raise ValueError(f"not in the menu: {', '.join(sorted(forgotten))}. See docs/website.md")
    for category in scripts:
        pages[f"code/{category}.html"] = code_reference(CATEGORIES[category][0].lower(), f"scripts/{category}")
    pages["code/web-app.html"] = code_reference("web app", "webapp")
    pages["code/toolkit.html"] = code_reference("the helpful command", "toolkit")

    rendered = {url: render(text) for url, text in pages.items()}
    titles = {url: title for url, (title, _, _) in rendered.items()}
    index = []
    # Only what the build itself writes is replaced, so a wrong --output can't delete other files.
    output.mkdir(parents=True, exist_ok=True)
    body, overview, _ = start_page(scripts)
    index += sections("index.html", "What this is", overview)
    (output / "index.html").write_text(fill(
        "page.html", title=f"{NAME}: small programs for everyday computer chores", base="", kind="start",
        menu=menu(scripts, titles, "index.html", ""), body=body), encoding="utf-8")
    for url, (title, html, headings) in rendered.items():
        folder = url.rpartition("/")[0]
        base = "../" if folder else ""
        extra = ""
        if folder in scripts:
            script = f"scripts/{folder}/{Path(url).stem}.py"
            extra = (f'<p class="more">For the technical side, see <a href="{CODE}{script}">the source code</a> and the '
                     f'<a href="{base}code/{folder}.html#{slug(Path(script).name)}">code reference</a>.</p>')
        kind = "Manual" if folder in scripts or Path(url).stem in MANUAL else "Technical"
        body = (f'<main id="main"><article><p class="kind">{kind}</p><h1>{escape(title)}</h1>{html}{extra}</article>'
                f"{contents(headings)}</main>")
        target = output / url
        target.parent.mkdir(exist_ok=True)
        target.write_text(fill("page.html", title=f"{escape(title)} | {NAME}", base=base, kind="page",
                               menu=menu(scripts, titles, url, base), body=body), encoding="utf-8")
        index += sections(url, title, html)
    # A script instead of a JSON file, because browsers don't let a page opened from a folder read other files.
    (output / "search.js").write_text(f"const PAGES = {json.dumps(index, ensure_ascii=False)};\n", encoding="utf-8")
    # The description of the API, for reading only: there is no web app behind the website.
    swagger = ROOT / "webapp" / "static" / "swagger"
    (output / "swagger").mkdir(exist_ok=True)
    for path in swagger.iterdir():
        shutil.copyfile(str(path), str(output / "swagger" / path.name))
    (output / "api-spec.js").write_text(
        f"const SPEC = {(DOCS / 'api' / 'openapi.json').read_text(encoding='utf-8')};\n", encoding="utf-8")
    for name in ("style.css", "page.js", "api-reference.html", "api-reference.js"):
        shutil.copyfile(str(HERE / name), str(output / name))
    shutil.copytree(str(HERE / "fonts"), str(output / "fonts"), dirs_exist_ok=True)
    shutil.copytree(str(DOCS / "pictures"), str(output / "pictures"), dirs_exist_ok=True)
    return len(rendered) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "_site", help="folder for the site (default: _site)")
    args = parser.parse_args()
    print(f"{build(args.output)} pages saved in {args.output}")


if __name__ == "__main__":
    main()
