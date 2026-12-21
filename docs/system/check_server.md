# check_server.py

Checks a Linux server for common problems: full disks, low memory, high load, failed services, and updates that need a restart. It changes nothing.

```sh
python3 scripts/system/check_server.py
python3 scripts/system/check_server.py --service nginx --service ssh
```

```
PROBLEM Disk /: 91% full, 4.2 GB free
ok      Memory: 38% used, 2.5 GB available
ok      Load: 0.2, 0.3 and 0.2 over 1, 5 and 15 minutes, with 2 processor core(s)
ok      Services: none have failed
PROBLEM Restart needed to finish updates: linux-base
2 problem(s) found.
```

| Option | What it does | Default |
| --- | --- | --- |
| `--disk PERCENT` | A disk this full is a problem | 85 |
| `--memory PERCENT` | This much memory or swap in use is a problem | 90 |
| `--load NUMBER` | This much load for each processor core, over 15 minutes, is a problem | 1.5 |
| `--service NAME` | A service that must be running. Can be repeated. | |
| `--ignore-restart` | Doesn't count a needed restart as a problem | Off |
| `--quiet` | Prints only problems, and nothing if there are none | Off |

It exits with code 1 if there is a problem, so other scripts can use it.

## Get mail when something is wrong

Cron sends mail only when a command prints something. If the server can send mail, this checks every hour and writes only when there is a problem:

```
MAILTO=you@example.com
0 * * * * python3 /home/you/helpful-scripts/scripts/system/check_server.py --quiet
```

## Good to know

- It also counts file slots (inodes). A disk can run out of those with space left, usually because of millions of tiny files.
- Network disks are left out, because checking one can hang when its server is down.
- If a disk is full, [find_space](find_space.md) shows why.
- `systemctl status NAME` shows why a service failed, and `sudo systemctl reset-failed` clears old failures.
