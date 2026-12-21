# Notes for Claude

- Every change comes with its tests and documentation. Follow [docs/adding-a-script.md](docs/adding-a-script.md) for new scripts, and update the script's page in `docs/files/` or `docs/video/` when its options or behavior change.
- Scripts must run on Ubuntu 20.04 with its own Python 3.8 and ffmpeg 4.2, and use only the standard library.
- Read [docs/video-common.md](docs/video-common.md) before changing a video script. It lists code that looks unnecessary but works around ffmpeg 4.2 problems.
- Run `python3 -m unittest discover` before you push.
