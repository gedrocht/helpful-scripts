# What this is

Helpful scripts is a collection of small programs for everyday computer chores: sorting a messy folder, making a video small enough to send, cleaning up a list of contacts, backing up a server, or finding out why a disk is full. Each program does one job. You start it by typing one line, and it tells you in plain words what it did.

[One command](command.md) finds and runs them all. [Jobs](jobs.md) run several in a row, such as every night. [Common tasks](recipes.md) shows what you can do by combining them.

## Who it is for

Anyone who can open a terminal and type a command. You don't need to know how to program. The scripts were written for Ubuntu servers without a screen, where you can't open a video editor or a file manager. Most of them also work on Windows and Mac.

If you would rather click than type, [the web app](web-app.md) runs the same scripts from a browser. One person has to start it with a command, and after that nobody needs a terminal. If you write programs yourself, they can use [its API](api.md).

## What using one is like

1. You type the name of a script and what it should work on.
2. If the script would move, rename or delete your files, it first shows you a list and changes nothing.
3. If the list looks right, you run the same line again with `--apply` at the end.

Scripts that make something new, such as a smaller video, skip the preview. They save a new file beside the original.

## What happens to your files

- **Nothing is moved, renamed or deleted without `--apply`.** Only four scripts can do that at all: [tidy_folder](files/tidy_folder.md), [bulk_rename](files/bulk_rename.md), [prune_backups](files/prune_backups.md) and [sort_photos](images/sort_photos.md).
- **A file is only replaced if you add `--overwrite`.** Scripts that convert something then replace any file that already has the name of the result, but never one of the originals you gave them.
- **Originals are kept.** A script that converts something saves a new file.
- **Nothing is half finished.** A result gets its real name only when it is complete.
- **Nothing is sent anywhere.** The scripts don't use the internet, and they don't collect anything. The web app is off until you start it, and [other computers can reach it](web-app.md#use-it-from-other-computers) only if you allow that.

There is no undo, so read the preview before you add `--apply`.

## What it isn't

There are no windows or buttons, only commands, unless you start [the web app](web-app.md). The scripts don't run by themselves either, but you can [put them on a schedule](jobs.md#run-it-on-a-schedule).

If a word here is new to you, look it up in [Words explained](glossary.md).
