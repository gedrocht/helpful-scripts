# backup_folder.py

Saves a folder, with its subfolders, as a dated zip file. Older backups are kept.

```sh
python3 scripts/files/backup_folder.py ~/Documents /mnt/backups
```

```
Saved /mnt/backups/Documents_2026-12-21_163000.zip (4,210,334 bytes)
```

| Option | What it does |
| --- | --- |
| `source` | The folder to back up |
| `destination` | The folder for the zip file. It is created if needed, and can't be inside the source folder. |

It has no options besides `--help`.

## Restore a backup

```sh
unzip /mnt/backups/Documents_2026-12-21_163000.zip -d ~/restored
```

The files end up in `~/restored/Documents`.

## Good to know

- After saving, it reads the zip file back to check it. The file gets its final name only if the check passes.
- If anything can't be read, it stops with an error and saves nothing, so a backup is never incomplete without telling you.
- It leaves out links to folders, broken links and special files, and lists each one. A link to a file is saved as a copy of that file.
- Each backup is a full copy, and old ones are never deleted. [prune_backups](prune_backups.md) does that.
- Only you can open the zip file, because the folder can hold files that others may not read. To let someone else read it, use `chmod`. It is not encrypted.
- Files that are deleted while it runs are left out and listed. If the whole folder goes away, such as when its disk is unmounted, it stops and saves nothing. It can't tell this for another disk mounted inside the folder, so look at the list.
- File names that aren't valid Unicode, as some old files have, are stored with the odd bytes written as `%E9`, and listed.
- If it is stopped, by Ctrl+C or a dropped SSH session, it removes the unfinished zip file.
- To run it every night, see [Run one on a schedule](../getting-started.md#run-one-on-a-schedule).
