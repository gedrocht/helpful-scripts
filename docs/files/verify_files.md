# verify_files.py

Notices files that get damaged or disappear over the years, such as old photos on an aging disk. It makes a list of every file the first time, and compares the folder with that list every time after.

```sh
python3 scripts/files/verify_files.py ~/Pictures
```

The first time:

```
1843 file(s) noted in /home/you/Pictures/.file-checks.json. Run this again later to check them.
```

Later:

```
changed  2021/notes.txt
DAMAGED  2009/wedding.jpg
MISSING  2011/garden.jpg
1840 good, 12 new, 1 changed, 1 damaged, 1 missing.
Get damaged and missing files back from a backup. If this is how it should be, add --accept.
```

| Option | What it does | Default |
| --- | --- | --- |
| `folder` | The folder to check, with everything in it | |
| `--accept` | Takes damaged and missing files as they are now, and stops reporting them | Off |

The exit code is 1 if a file is damaged, missing or can't be read. New and changed files are fine: they are added to the list.

## What the words mean

- **Changed**: the contents and the date are different, so somebody saved the file.
- **Damaged**: the contents are different, but the date isn't. Programs change the date when they save a file, so this usually means that the disk or a copy went wrong. A few programs put the old date back on purpose, such as some that edit photo details.
- **Missing**: the file was deleted, renamed or moved. A renamed file is missing under its old name and new under the other.

Damaged and missing files are reported every time until you put them back or add `--accept`.

## Good to know

- It can't repair anything. Keep backups, and get the file from one that was made before the damage.
- It reads every file completely, so it takes a while. Once a month is enough for most folders. [A job](../jobs.md) can do that.
- The list is a hidden file in the folder itself, `.file-checks.json`, so it moves along with the folder and is part of its backups. Nothing else is written.
- Without the list, the next run starts from nothing and calls everything fine. If it says "noted" when you expected a check, the list is gone.
- **Copy the folder with its dates**, such as with `cp -a` or `rsync -a`. After a plain `cp -r` every file has a new date, so a file that was damaged while copying counts as changed, and its damaged contents go into the list. To check a fresh copy, use [compare_folders](compare_folders.md).
- It needs to write in the folder. On a read-only disk it stops right away.
- Links aren't followed or checked. A file that was replaced by a link is dropped from the list without a message.
- A folder that can't be opened is reported, and the files in it don't count as missing.
- If it is stopped, the old list stays as it was.
