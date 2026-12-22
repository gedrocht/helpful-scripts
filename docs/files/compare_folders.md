# compare_folders.py

Compares two folders, such as a copy with its original, and lists what is missing or different. It changes nothing.

```sh
python3 scripts/files/compare_folders.py ~/Pictures /mnt/usb/Pictures
```

```
different           2021/beach.jpg  (2,481,220 and 1,048,576 bytes)
only in the first   2021/sunset.jpg
only in the second  old/
1840 the same, 1 different, 1 only in /home/you/Pictures, 1 only in /mnt/usb/Pictures.
```

| Option | What it does | Default |
| --- | --- | --- |
| `first` | The first folder, such as the original | |
| `second` | The folder to compare it with, such as the copy | |
| `--quick` | Doesn't read files that have the same size and date in both folders | Off, so every file is read |

The exit code is 0 if the folders are the same, and 1 if anything differs or can't be read.

## Good to know

- Without `--quick` it reads every file in both folders, so it takes about as long as copying them. With `--quick` it misses damage that leaves the size and date as they were.
- A folder that is on one side only is listed once, with a `/` at the end, and not everything in it.
- A file that was renamed or moved shows up twice: once as only in the first folder, and once as only in the second.
- Dates and permissions aren't compared.
- Links are compared by where they lead. They aren't followed.
- Two empty folders are the same. In a job, that can also mean that neither disk is connected.
- Empty folders and hidden files count too.
