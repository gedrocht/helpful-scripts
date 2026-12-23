# The web app

Runs every script from a web browser, on the computer itself or from others on the same network. It needs only Python, like the scripts.

## Start it

```sh
python3 webapp/server.py --folder ~/Videos --folder ~/Downloads
```

On Windows, use `python` instead of `python3`. [`helpful web`](command.md) does the same. Then open `http://localhost:8765`. The first start prints a password. It is shown only that once.

| Option | What it does |
| --- | --- |
| `--folder PATH` | A folder that the scripts may use, with everything in it. Repeat it for more folders. |
| `--lan` | Also accepts other computers on the network. Without it, only this computer can open the web app. |
| `--port PORT` | Another port than 8765 |
| `--set-password` | Asks for a new password, saves it and stops. Leave it empty for a random one. Restart the web app afterwards. |
| `--password-file PATH` | Another place for the password file. Only a hash of the password is in it. |
| `--log-format` | How the log looks: `pretty` with colors, `plain`, `json`, or `auto`, which is pretty on a terminal and plain elsewhere |
| `--log-level` | `debug` also shows every request. `warning` leaves out what went well. |
| `--log-file PATH` | Also writes the log to a file, as JSON |

The options for access tokens are explained in [The API](api.md#get-an-access-token).

Ctrl+C stops the web app and the scripts that it is running.

## Run a script

![The web app after a preview of Tidy folder. It lists five files with the folders they would go to, above a button that says Apply these changes.](pictures/web-app.png)

1. Sign in with the password and pick a script on the left.
2. Choose the files or the folder, and any options. An option that you leave alone keeps its default.
3. Press the button. The output appears below it while the script runs.
4. For a script that moves, renames or deletes files, read the preview. Then press "Apply these changes".

![A finished run of Image effects. The new picture is shown under the output, with a link to save it.](pictures/web-app-result.png)

If the script made pictures, videos or sound, they appear under the output. You can look at them, play them and save them right there. Other files get only a link to save them.

For scripts with effects or styles, the list shows what each one does. [The page about the effects](video/video_effects.md#effects) has a picture of every one.

"The same as a command" shows what to type in a terminal to do the same.

## Use it from other computers

Add `--lan`. The web app then prints the address to open on the other computers, such as `http://192.168.1.20:8765`.

If they can't reach it, a firewall is in the way:

- **Windows** asks at the first start with `--lan`. Allow it for private networks only.
- **Ubuntu** with ufw: `sudo ufw allow from 192.168.1.0/24 to any port 8765 proto tcp`, with the first three numbers of your own network.

Inside WSL, other computers can't reach it by default. Start it with Windows' own Python instead. Only `check_server` needs Linux.

## What it can and can't touch

- Everybody needs the password, or [an access token](api.md#get-an-access-token), also on the computer itself. Only the page itself, and whether the web app is running, can be seen without. After 5 wrong ones, an address has to wait a minute. A sign-in lasts 12 hours, or until the web app restarts.
- The scripts can use only the folders given with `--folder`. Links that lead out of them, hidden files and folders, and the folder of the scripts themselves are refused. The whole system disk isn't accepted as a folder.
- That is about what you choose. A script that goes through a whole folder treats it as it does on the command line. `backup_folder` also saves the hidden files in it, and copies of files that links in it lead to, even from outside. So don't add a folder in which people you don't trust can make links.
- On Windows, files that are marked as hidden aren't shown, but only names that start with a dot are refused.
- A script that moves, renames or deletes files always shows a preview first. "Apply these changes" then runs it again with the same options. If files were added in the meantime, those are included. "Replace an earlier result" has no preview: it replaces the file that has the name of the result.
- Everybody with the password can do the same things, and sees the same list of runs.
- The web app sends out only files that one of the remembered runs has made, and only from the folders that it may use. With many scripts, such as `trim_video`, that is as good as the original. So give the password only to people who may see everything in those folders.
- It has no uploads.

**The connection isn't encrypted.** Someone who can listen in on the network could read the password. Use it only on a network you trust, with a password that you use nowhere else, and never open the port to the internet.

Run it as yourself and not as root, so that it can do no more than your own account.

## Good to know

- Up to 4 scripts run at the same time. They keep running if you close the browser. "Recent runs" brings the output back.
- The file chooser shows up to 5,000 names from a folder. The filter searches the others too.
- You can also paste a path. Quotes around it, as "Copy as path" on Windows adds them, don't matter.
- If you change the options after a preview, or while it is still running, preview again before you apply it.
- Browsers can't play every video. H.265, ProRes and most MKV files only get a link to save them. [convert_video](video/convert_video.md) makes an MP4 that plays everywhere.
- Moved and renamed files, and backups, aren't shown as results. Of very many results, the first 1,000 are listed.
- The last 50 runs are remembered until the web app restarts.
- "The same with the API" shows how a program of your own can do what you just did. See [The API](api.md).

## The log

The terminal shows who signed in, what they ran and how it ended:

```
2026-01-31 14:02:11 INFO    signed in  address=192.168.1.30 request=9f1c02ab77e4
2026-01-31 14:02:40 INFO    run started  address=192.168.1.30 request=51d0c3b8a912 run=6b0f3c1d9e2a4875 script=find_duplicates command="python3 scripts/files/find_duplicates.py -- /home/you/Pictures"
2026-01-31 14:02:41 INFO    run done  run=6b0f3c1d9e2a4875 script=find_duplicates exit_code=0 seconds=0.84
```

With `--log-file`, the same goes to a file with one JSON object on each line, which programs such as `jq`, Loki or Elasticsearch can read. A new file can be read only by you. One that exists already keeps its permissions. At 5 MB a new one is started, and the last 5 old ones are kept:

```sh
jq 'select(.message == "run failed")' web.log
```

The log never has passwords or tokens in it, but it does have the names of your files.

## Start it together with an Ubuntu server

Start it once by hand to get the password. Then save this as `/etc/systemd/system/helpful-scripts.service`, with your own user name and folders:

```ini
[Unit]
Description=Helpful scripts web app
After=network-online.target
Wants=network-online.target

[Service]
User=you
ExecStart=/usr/bin/python3 /home/you/helpful-scripts/webapp/server.py --lan --folder /home/you/Videos
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```sh
sudo systemctl enable --now helpful-scripts
```

`journalctl -u helpful-scripts` shows what it prints.

## How it works

| File | What it does |
| --- | --- |
| `webapp/describe.py` | Asks every script for its options, so new scripts and options appear by themselves |
| `webapp/server.py` | The API: checks the password and the paths, and runs the scripts |
| `webapp/openapi.py` | Describes the API for Swagger and Postman |
| `webapp/tokens.py` | Access tokens for programs |
| `webapp/metrics.py` | Counts runs and requests |
| `toolkit/logs.py` | Writes the log |
| `webapp/run_on_windows.py` | Lets a script clean up when it is stopped on Windows |
| `webapp/static/` | The page, which gets everything through [the API](api.md) |

A new kind of option that takes a file or folder has to be added to `kind_of` in `describe.py`. Otherwise its path wouldn't be checked. A test fails until that is done.
