# bulk_rename.py

Finds and replaces text in the names of all files in a folder. It shows a preview unless you add `--apply`.

```sh
python3 scripts/files/bulk_rename.py ~/Pictures/trip IMG_ rome-
python3 scripts/files/bulk_rename.py ~/Pictures/trip IMG_ rome- --apply
```

```
IMG_1.jpg -> rome-1.jpg
IMG_2.jpg -> rome-2.jpg
Preview only: 2 file(s) would be renamed. Add --apply to do it.
```

| Option | What it does |
| --- | --- |
| `folder` | The folder with the files |
| `find` | The text to look for. Capital letters matter. |
| `replace` | The text to put in its place. Use `""` to remove the text. |
| `--regex` | Treats the text to find as a [Python regular expression](https://docs.python.org/3/library/re.html#regular-expression-syntax) |
| `--apply` | Renames the files |

## More examples

Remove text that starts with a dash. Options go first, then `--`:

```sh
python3 scripts/files/bulk_rename.py --apply -- ~/Pictures/trip -copy ""
```

Turn `2026-12-21 notes.txt` into `notes 2026-12-21.txt`. In the replacement, `\1` is the first part in brackets:

```sh
python3 scripts/files/bulk_rename.py ~/notes '^(\d{4}-\d\d-\d\d) (.*)\.txt$' '\2 \1.txt' --regex
```

## Good to know

- It replaces every match in the name, including in the extension.
- It doesn't rename folders or hidden files, such as `.bashrc`, and it doesn't look inside subfolders.
- If any new name is empty, too long, starts with a dot (which hides the file), contains a slash, already exists, or would be used twice, it renames nothing.
- If the system refuses a name for another reason, it stops there and says how many files are done. Windows, for example, doesn't allow `:` or `?` in names.
- If you stop it with Ctrl+C, it says how many files are done.
- Some regular expressions, such as `(a+)+$`, take practically forever on long names. If nothing appears, press Ctrl+C. Nothing is renamed before the first line appears.
- There is no undo.
