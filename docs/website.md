# The documentation website

The website is made from the files in `docs/` and from the descriptions in the code. To change a page, edit its file in `docs/`. Never edit the website itself.

## Build it on your computer

```sh
pip install -r requirements-dev.txt
python3 website/build.py
```

Then open `_site/index.html` in a browser. It works without a web server or an internet connection. On Windows, use `python` instead of `python3`. Building needs Python 3.10 or newer, unlike the scripts.

## What makes which page

| Page | Made from |
| --- | --- |
| Start page | [What this is](overview.md), and the tables of scripts in `docs/README.md` |
| Manual and technical pages | The file in `docs/` with the same name |
| Code reference | The docstrings in `scripts/`, `toolkit/` and `webapp/` |
| API reference | `docs/api/openapi.json`, shown with the Swagger UI from `webapp/static/swagger/` |
| Coverage report | The tests, which run again while the site is made. It isn't there when you build it yourself |
| Example pictures | The scripts themselves, with `website/pictures.py` |
| Search | The headings and text of all pages |

The look is in `website/style.css`, and the search and the copy buttons are in `website/page.js`. The fonts are part of the repository, so the site loads nothing from elsewhere.

## Add a page

A page for a script appears by itself once it is linked in `docs/README.md`. For any other page, add its name to `MANUAL` or `TECHNICAL` at the top of `website/build.py`. The build stops with a message if a page is in neither.

Pictures go in `docs/pictures/`. There are two kinds:

- **Examples of what scripts make**, such as all effects side by side. `python3 website/pictures.py` makes them by running the scripts on a landscape that it draws itself. Run it again after changing an effect, or what another script on these pictures does. It needs ffmpeg, NumPy and Pillow 10.1 or newer, so it doesn't run with the Pillow of Ubuntu 20.04. A test fails if an effect is missing from the picture.
- **Screenshots of the web app**, `web-app.png` and `web-app-result.png`. Replace them when its look changes. Use only made-up files and names, because everyone can see them.

## How it gets online

When a change reaches `main`, the workflow `.github/workflows/website.yml` builds the site and puts it on GitHub Pages. It takes a few minutes, because the tests run for the coverage report. If a test fails, the site is published all the same. If building it fails, the old site stays. The address is <https://gedrocht.github.io/helpful-scripts/>.
