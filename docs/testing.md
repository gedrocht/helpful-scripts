# Testing

Run all tests from the main folder of the repository:

```sh
python3 -m unittest discover
```

This needs only Python. Without ffmpeg, the tests that convert real videos are skipped. Without Playwright and Chrome, the tests of the web app's page are skipped. A full run takes about two minutes. To run less, name a file: `python3 -m unittest tests.video.test_trim_video`.

## Where tests go

Tests mirror the scripts: `scripts/files/tidy_folder.py` is tested by `tests/files/test_tidy_folder.py`.

| File | What it holds |
| --- | --- |
| `tests/test_repository.py` | Rules for all scripts: each has tests, works with `--help`, is in the README, and avoids syntax newer than Python 3.8 |
| `tests/files/test_random_folders.py` | Runs the file scripts on random folders and checks that no file is lost or changed. `RANDOM_ROUNDS=4000` tries more |
| `tests/video/test_shared_behavior.py` | What several video scripts promise, such as never replacing the original |
| `tests/toolkit/` | The `helpful` command and jobs, with a home folder of their own so that yours isn't touched |
| `tests/webapp/test_server.py` | The web app: signing in, the folders it may use, and running and stopping scripts |
| `tests/webapp/test_api.py` | Access tokens, live output, counters, and that the description of the API is true |
| `tests/webapp/test_page.py` | The web app's page in a real browser: every form, the file chooser, previews and phone size |
| `tests/helpers.py`, `tests/video/media.py` | Code that tests share, such as `run_script` and the sample clips |

For a new category, add a folder to `scripts/` and one with the same name to `tests/`. The one in `tests/` needs an empty `__init__.py`, or its tests are not found.

## Checks on GitHub

They run on every pull request, on every change to `main`, and every Monday.

| Check | What it covers |
| --- | --- |
| `ubuntu-20-04` | Python 3.8 and ffmpeg 4.2, as on the servers the scripts are for |
| `ubuntu-latest` | Current versions, code style (ruff), and how much of the code the tests run. Below 95% fails |
| `other-systems` | Windows and Mac, with ffmpeg |
| `codeql` | Looks for security problems in the scripts, the web app and the checks themselves. What it finds is in the repository's Security tab |

To run the style and coverage checks, and the tests of the web app's page, yourself:

```sh
pip install -r requirements-dev.txt
ruff check .
coverage run -m unittest discover
coverage combine
coverage report
```
