# Adding a script

Every script comes with a test and documentation in the same change. The tests fail if the documentation is missing.

Scripts are sorted into folders by category: `files`, `video`, `audio`, `images`, `data` and `system`. Tests and documentation use the same folders. For a new category, add its folder to all three, and its name to `CATEGORIES` in `website/build.py` and `webapp/static/app.js`.

## What a script needs

- It runs on Python 3.8, with only the standard library, on a server without a screen.
- If it can't do without a package, use one that Ubuntu 20.04 offers through `apt`, and say how to install it when it is missing. `--help` must work without it. So far, only image scripts need any (Pillow and NumPy). Add it to `doctor` in `toolkit/setup.py`.
- It starts with a one-line docstring that says what it does. `--help` shows that line.
- If it changes or moves files, it shows a preview unless `--apply` is given.
- If it writes a file, it never replaces an existing one unless told to.
- It explains expected problems in one line, not with a traceback, and exits with code 1.

A video script uses the helpers in `video_common.py`, which take care of most of this. See [How the video scripts work](video-common.md). Audio, image and data scripts can use them too, by importing `audio_common`, `image_common` or `table_common` first. Shared code goes in a file whose name ends in `_common.py`.

A file script uses `files_common.py`. `folder_argument` refuses empty names, `say` prints without failing when the output is cut off by `| head`, `carry_out` goes through the changes and says how far it got if it is stopped, and `run` handles Ctrl+C and dropped SSH sessions.

## In the helpful command and the web app

A new script appears in [the helpful command](command.md), [the web app](web-app.md) and [the API](api.md) by itself. Run `python3 webapp/openapi.py` afterwards, and after changing options, to bring the files for Swagger and Postman up to date. Don't give it the name of a command, such as `list`. For an option that takes a file or folder, use `Path`, `path_argument` or `folder_argument` as its type, so that the web app checks the path. A preview has to end with a line that starts with `Preview only:` and the number of changes.

## Documentation

1. Add a page with the script's name in the folder in `docs/` that matches the script's folder. Copy an existing one for the headings. It has to mention every option.
2. Link the page in [docs/README.md](README.md) and in the table in the main README.
3. If it has new error messages that need explaining, add them to [Problems and fixes](troubleshooting.md).

When you change a script, change its page too.

## Comments in the code

- Every function has a docstring, except `main` and functions inside other functions. Say what it returns, when it raises an error, and anything a caller could get wrong.
- Use a comment for the reason behind a line: a bug it works around, a limit, or a choice that looks odd. Name the ffmpeg version if that is the reason.
- Leave out comments that repeat the code.

## Test it

```sh
python3 -m unittest discover
```

The video tests are skipped if ffmpeg isn't installed. A script that saves files also needs a line in `EXAMPLES` in `tests/test_promises.py`, which tries it with odd names, damaged files and existing results. If an option makes it save in another way, add that to `OTHER_WAYS` too. [Testing](testing.md) says where new tests go and what GitHub checks.
