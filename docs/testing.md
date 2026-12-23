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
| `tests/test_promises.py` | What every script that saves files promises: originals and earlier results are never replaced, odd names work, and a damaged file leaves nothing behind |
| `tests/files/test_random_folders.py` | Runs the file scripts on random folders and checks that no file is lost or changed, and that damage is always noticed. `RANDOM_ROUNDS=4000` tries more |
| `tests/video/test_shared_behavior.py` | What several video scripts promise, such as never replacing the original |
| `tests/toolkit/` | The `helpful` command and jobs, with a home folder of their own so that yours isn't touched |
| `tests/webapp/test_server.py` | The web app: signing in, the folders it may use, and running and stopping scripts |
| `tests/webapp/test_api.py` | Access tokens, live output, counters, and that the description of the API is true |
| `tests/webapp/test_page.py` | The web app's page in a real browser: every form, the file chooser, previews and phone size |
| `tests/test_docs.py` | The documentation: every script has a page with all its options, the commands in the examples use scripts and options that exist, and links work |
| `tests/test_website.py` | The website: every page is in the menu, links work, and the example pictures show every effect |
| `tests/test_release.py` | The files of a release, the coverage badge, and the names of the required checks |
| `tests/helpers.py`, `tests/video/media.py` | Code that tests share, such as `run_script` and the sample clips |

For a new category, add a folder to `scripts/` and one with the same name to `tests/`. The one in `tests/` needs an empty `__init__.py`, or its tests are not found.

## Checks on GitHub

They run on every pull request, on every change to `main`, and every Monday.

| Check | What it covers |
| --- | --- |
| `ubuntu-20-04` | Python 3.8 and ffmpeg 4.2, as on the servers the scripts are for |
| `ubuntu-latest` | Current versions, code style (ruff), mistakes in the workflow files (actionlint), and how much of the code the tests run. Below 95% fails |
| `other-systems` | Windows and Mac, with ffmpeg |
| `packages` | Refuses a new or updated package with a known security problem. Only on pull requests |
| `labels` | Not a check: it labels a pull request by the files that it changes |
| `codeql` | Looks for security problems in the scripts, the web app and the checks themselves. What it finds is in the repository's Security tab |

To run the style and coverage checks, and the tests of the web app's page, yourself:

```sh
pip install -r requirements-dev.txt
ruff check .
actionlint
coverage run -m unittest discover
coverage combine
coverage report
coverage html      # the same line by line: open htmlcov/index.html
```

[The website has that report](https://gedrocht.github.io/helpful-scripts/coverage/) for what is on `main`, and the badge in the README shows the total. For a pull request, download `coverage-report` from the page of its `ubuntu-latest` check.

## Make a release

1. Change `VERSION` in `toolkit/__init__.py`, in a pull request.
2. After it is merged, open [Release in the Actions tab](https://github.com/gedrocht/helpful-scripts/actions/workflows/release.yml) and press "Run workflow".

That adds the tag and publishes a `.zip` file with everything that is needed to run the scripts, the descriptions of the API, and checksums. The notes list the merged pull requests, sorted by their labels. `skip-notes` leaves one out. `gh attestation verify FILE --repo gedrocht/helpful-scripts` proves that a file was made by this workflow. To see the files first, run `python3 website/release.py`.
