# prune_backups.py

Deletes old backups made by [backup_folder](backup_folder.md), and keeps some of each age. It shows a preview unless you add `--apply`.

```sh
python3 scripts/files/prune_backups.py /mnt/backups
python3 scripts/files/prune_backups.py /mnt/backups --apply
```

```
Documents: 3 backup(s)
  keep    Documents_2026-12-21_023000.zip (latest)
  keep    Documents_2026-12-20_023000.zip (daily)
  delete  Documents_2026-12-20_011500.zip
Preview only: 1 backup(s) would be deleted, 4.2 MB. Add --apply to do it.
```

| Option | What it does | Default |
| --- | --- | --- |
| `folder` | The folder with the zip files | |
| `--latest` | How many of the newest to keep, whatever their age. At least 1. | 3 |
| `--daily` | For how many days to keep the last backup of the day | 7 |
| `--weekly` | For how many weeks to keep the last backup of the week | 4 |
| `--monthly` | For how many months to keep the last backup of the month | 12 |
| `--name` | Only looks at backups of the folder with this name | All |
| `--apply` | Deletes the files | Off |

A backup is kept if any of these rules keeps it. With the defaults, a nightly backup leaves about 20 files that go back a year.

## Clean up after every backup

This cron line makes a backup every night and then deletes old ones. The `&&` means that nothing is deleted if the backup failed:

```
30 2 * * * cd /home/you/helpful-scripts/scripts/files && python3 backup_folder.py /home/you/Documents /mnt/backups && python3 prune_backups.py /mnt/backups --apply
```

[A job](../jobs.md) does the same without the long line, and keeps a log.

## Good to know

- Only files with names that `backup_folder.py` writes, such as `Documents_2026-12-21_023000.zip`, are ever deleted.
- Each backed up folder is counted separately, by its name. **Keep backups of two folders with the same name in different places**, such as `/home/ann/Documents` and `/home/bob/Documents`. Together they count as one, so the backups of one can push out those of the other.
- Only days, weeks and months with a backup count. If backups stop for a year, the old ones stay.
- It checks that each zip file opens, but doesn't read all of it. A zip file that can't be opened is reported and left alone, and a good one is kept in its place. The exit code is then 1.
- A backup dated in the future is kept and doesn't count for the rules, because the clock was wrong when it was made.
- It carries on if its output is cut off, such as by `| head`. If it is stopped, it says how many backups it deleted.
- There is no undo.
