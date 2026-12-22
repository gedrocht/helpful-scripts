# Notes for Claude

- Every change comes with its tests and documentation. Follow [docs/adding-a-script.md](docs/adding-a-script.md) for new scripts, and update the script's page in `docs/` when its options or behavior change.
- Scripts must run on Ubuntu 20.04 with its own Python 3.8 and ffmpeg 4.2, and use only the standard library. The exceptions are image scripts, which may use Pillow 7.0 (`python3-pil`) and NumPy 1.17 (`python3-numpy`).
- Read [docs/video-common.md](docs/video-common.md) before changing a video script. It lists code that looks unnecessary but works around ffmpeg 4.2 problems.
- `helpful.py` and `toolkit/` run the scripts from the outside. Scripts never import them, so that each one also works alone.
- The website is built from `docs/` and the docstrings by `website/build.py`. See [docs/website.md](docs/website.md) before adding a page that isn't about one script.
- The web app in `webapp/` can be reached from the network. Read [docs/web-app.md](docs/web-app.md) before changing it, and keep every path going through `Folders.check`.
- The web page only uses the API. Describe a change to the API in `webapp/openapi.py`, and run `python3 webapp/openapi.py` after it and after changing a script's options. See [docs/api.md](docs/api.md).
- Run `python3 -m unittest discover` before you push.
