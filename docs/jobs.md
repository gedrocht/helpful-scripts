# Jobs

A job is a list of scripts that run one after the other, such as a backup, then deleting old backups, then checking the server. You write it once, and start it with one command or on a schedule. It keeps a log.

## Make one

```sh
helpful job new nightly
```

This makes a text file and says where it is: `~/.config/helpful-scripts/jobs/nightly.txt`. Open it in a text editor, and write one script on each line, as you would after `helpful`:

```
# Save the documents, and keep the backup disk from filling up
backup_folder ~/Documents /mnt/backups
prune_backups /mnt/backups --apply
try check_server
```

Then look for mistakes, and run it:

```sh
helpful job check nightly
helpful job run nightly
```

`check` runs nothing. It looks at the name and the options of every script, and at whether the files and folders are there. If a script needs a file that an earlier line makes, `check` calls that wrong, but the job can still work. Some scripts look at the size of a number only when they start, so `check` can miss a wrong one.

If `helpful` isn't [installed](command.md#use-it-from-any-folder), type `python3 helpful.py` in its place.

## If a script fails

The job stops there, and the scripts after it don't run. In the example, no old backup is deleted if the new one failed.

With `try` in front of a line, the job carries on when that script fails. The job as a whole still counts as failed, with exit code 1, so that you hear about it.

`check_server`, `check_videos`, `compare_folders` and `verify_files` also count as failed when they find a problem. Put `try` in front, or put them last, if the rest should run anyway.

## Run it on a schedule

```sh
helpful job schedule nightly 2:30
```

This prints a line to add to your schedule, and how. On Windows, it prints a command for the Task Scheduler, to paste into a command prompt (cmd) and not into PowerShell. It changes nothing itself.

Scheduled jobs run with `--quiet`, so they print nothing unless something fails. Then they print everything from that run, which cron mails to you if the computer is set up to send mail.

## All commands

| Command | What it does |
| --- | --- |
| `helpful job` | Shows your jobs and what they do |
| `helpful job new NAME` | Makes a job for you to fill in |
| `helpful job check NAME` | Looks for mistakes without running anything |
| `helpful job run NAME` | Runs it. With `--quiet`, it prints only if something fails. |
| `helpful job log NAME` | Shows the last run |
| `helpful job schedule NAME TIME` | Shows how to run it every day at this time |

To delete a job, delete its file.

## How lines are read

- A line that starts with `#` is a remark.
- Only the scripts of this project can run, not other programs.
- Paths that don't start with `/` or `~` start from your home folder, wherever you start the job.
- Put quotes around names with spaces: `"/mnt/My disk"`. A `~` has to stay outside of them: `~/"My videos"`.
- `*` and `?` stand for any file names, as in a terminal. If nothing matches, the script counts as failed. Put them in quotes if they aren't meant for file names.
- A backslash has no special meaning, because Windows paths have them. `$` hasn't either, so `$HOME` doesn't work.

## Good to know

- **Scripts that move, rename or delete files still only show a preview unless the line has `--apply`.** `check` and `run` point that out. In a job nobody reads the preview first, so try the script by hand before you add it.
- Every line is read before the first script starts. A misspelled script name stops the job before it does anything.
- A job that is still running can't be started a second time.
- Ctrl+C stops the job and the script that is running, which removes its unfinished files. On Windows, ending the job in another way can leave a file whose name starts with `.partial-`.
- If the job itself is ended by force, with `kill -9` or in the Task Manager, the script that was running carries on alone. On Linux and Mac, the job can't start again until that script has ended. On Windows it can, so end the script too.
- The log is `~/.config/helpful-scripts/logs/nightly.log`. Only you can read it. After 5 MB it starts again, and the full one is kept as `nightly.old.log`.
