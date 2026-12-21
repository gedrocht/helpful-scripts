# find_space.py

Shows what fills a disk: the biggest folders and files, and deleted files that still take up space. It changes nothing.

```sh
sudo python3 scripts/system/find_space.py
python3 scripts/system/find_space.py ~ --top 30
```

```
38.4 GB in /

Biggest folders, with everything in them:
     38.4 GB  /
     21.7 GB  /var/lib/docker
      9.1 GB  /home/you/videos

Biggest files:
      4.2 GB  /home/you/videos/talk.mkv

Deleted, but still taking up space until the program is restarted:
      6.0 GB  /var/log/app.log, held by node (process 812)
```

| Option | What it does | Default |
| --- | --- | --- |
| `folder` | Where to look | The whole disk (`/`) |
| `--top N` | How many of each to show | 15 |

## Good to know

- Use `sudo` for the whole disk. Without it, folders of other users are not counted, and a note says how many.
- It stays on one disk. To check another one, name the folder where it is mounted.
- The size of a folder includes its subfolders. A folder is left out if one subfolder makes up more than nine tenths of it.
- It counts the space that files really take up, so a disk image with empty parts can show less than its length.
- Deleted files are only shown on Linux.
- 1 GB is 1,000,000,000 bytes. `du -h` and `df -h` use slightly bigger units, so their numbers are lower.
