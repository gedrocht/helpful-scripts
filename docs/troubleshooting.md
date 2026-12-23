# Problems and fixes

## File scripts

### "Nothing renamed: ... would both become ..." or "... already exists"

Two files would get the same name, so `bulk_rename.py` changed nothing. Use a longer replacement, or rename the file in the way first.

### "Nothing moved: a file is named 'Other', which is needed as a folder"

`tidy_folder.py` needs a subfolder with that name. Rename the file, then run it again.

### "Stopped after renaming 3 of 10 file(s)" (or moving)

The first three are done and the rest are unchanged. Fix the problem in the message, then run the command without `--apply` to see what is left. Look at the new names first: replacing `IMG` with `IMG_2` again would change the finished files a second time.

### "the folder name is empty"

The command got `""` as the folder, usually because a variable such as `$FOLDER` isn't set in your shell script. Use `.` if you mean the folder you are in.

### "won't tidy the top folder of a disk"

`tidy_folder.py` doesn't touch `/`, because the system may need files there. If you wrote `"$FOLDER/"`, the variable isn't set.

### "the new name ... is too long"

Most systems allow names of up to 255 bytes. Nothing was renamed. Use a shorter replacement.

### "not backed up (removed during the backup)"

Something deleted the file while the backup was running, which is normal for logs and temporary files. The rest is saved.

### "stored as caf%E9.txt, because its name isn't valid text"

The name comes from a system with another encoding, and a zip file can't hold it. The contents are saved under the name in the message, and the original keeps its name.

### "Backup failed: ... Permission denied"

Something in the folder can't be read. No backup is saved, because it would be incomplete. Fix the permissions, or run the script as a user who can read the folder.

### "the backup location can't be inside the folder being backed up"

Choose a folder outside it, or the backup would include itself.

### A name or search text that starts with a dash is taken for an option

Put options first, then `--`, then the rest: `bulk_rename.py --apply -- ~/Pictures/trip -copy ""`

## Audio and image scripts

They share many messages with the video scripts below.

### "this is a video; save its sound with ... first"

`trim_silence.py` and `split_audio.py` are only for audio files. [extract_audio](video/extract_audio.md) makes one.

### "no pause near 0:30:00"

`split_audio.py` found no quiet moment around that time, so listen to how that part ends. A different `--every` can help.

### "Pillow is not installed" or "NumPy is not installed"

Run the `sudo apt install` command in the message. Outside Ubuntu, use `python3 -m pip install pillow numpy`.

### "can't read this picture"

The file is damaged, or is a type that Pillow doesn't know, such as an iPhone's HEIC.

### "changes the timing, so the sound wouldn't fit the picture any more"

`nightcore`, `slowed` and `backward` can't be used on a video. Save its sound with [extract_audio](video/extract_audio.md), and use the effect on that. To make a whole video faster or slower, use [change_speed](video/change_speed.md).

### "--crossfade is too long for the shortest file"

Every file has to be longer than the part in which it blends into the next one. Use a smaller number, or leave the short file out.

### "16-bit grayscale pictures are not supported"

Scanners and scientific cameras make these. Turn the picture into an ordinary one first: `ffmpeg -i scan.png -pix_fmt gray scan-8bit.png`.

### "this moves; use scripts/video/video_effects.py"

An animated GIF or WebP counts as a video. `video_effects.py` reads GIFs and saves an MP4, and [video_to_gif](video/video_to_gif.md) makes a GIF of that again.

## The web app

### Other computers can't open it

Start it with `--lan`, use the address that it prints, and check the firewall. [Use it from other computers](web-app.md#use-it-from-other-computers) has the steps.

### You forgot the password

Stop the web app, run it once with `--set-password`, and start it again. The old password can't be shown, because only a hash of it is stored.

### "Too many wrong passwords. Wait a minute and try again."

After 5 wrong passwords in a minute, the same computer has to wait. Then try again.

### "This is outside the folders that the web app may use"

Only the folders given with `--folder` can be used, and links that lead out of them don't count. Start the web app again with one more `--folder`.

### "Hidden files and folders can't be used here"

Names that start with a dot often hold settings and keys, so the web app refuses them. Use the script in a terminal instead.

### "port 8765 is in use"

The web app is probably running already, so try to open `http://localhost:8765` first. If something else uses the port, choose another one with `--port`, such as `--port 8800`.

### "You changed the options after this preview"

The preview shows what the earlier options do. Press "Preview" again, and then apply that one.

### "These are too many files for one run"

The system limits how long one command can be. On Windows that is about 32,000 characters, often a few hundred files. Choose fewer files, and run the script again for the rest.

### "was made by something else in the meantime"

While the script was working, something else saved a file with the name of the result, such as a second run in the web app. That file was kept. Run the script again under another name, or turn on "Replace an earlier result" (`--overwrite` in a terminal) to replace it.

### "4 scripts are running already"

Wait for one to finish, or open one under "Recent runs" and press "Stop".

### "The web app doesn't answer. Is it still running?"

If only the connection was gone, reload the page once it is back. Your scripts have kept running, and are listed under "Recent runs".

If the web app itself was stopped, start it again. That also stopped the scripts it was running, and the list of recent runs starts empty.

### A result has only a link to save it, or "is no longer there"

Browsers can't show every type. [Good to know](web-app.md#good-to-know) says which ones. "is no longer there" means that the file was moved, renamed or deleted after the run. Run the script again to get it back.

### "This access token isn't valid", "can only read" or "can't open results"

A program used the API with a token that was removed or copied wrongly, or with one that was made with `--read-only`. [Make a new one](api.md#get-an-access-token). If the web app was started with `--password-file`, the command for the token needs the same option.

### "the folder of the scripts themselves can't be used"

A `--folder` may not be the `helpful-scripts` folder or anything in it. Choose another one.

## Video scripts

### "ffmpeg is not installed" (or ffprobe, or gifsicle)

Run the `sudo apt install` command in the message.

### "No module named 'video_common'" (or 'files_common')

The script was copied without that file. Keep both in the same folder. For audio and image scripts, keep the `video` and `files` folders beside theirs.

### "already exists (add --overwrite to replace it)"

There is a result from an earlier run. Add `--overwrite`, or pick another name with `-o`.

### "Skipped talk-2x.mp4, because it looks like an earlier result"

You gave the script `talk.mp4` and also the result it made from it, as `*.mp4` does the second time. Give the result by itself if you do want to convert it.

### "the output would replace the original"

The scripts never do this. It also appears when an earlier result is among the inputs, as `*.mp4` does the second time. Delete the old results first, or choose another name with `-o`.

### "was just made from another input"

Two inputs would get the same output name, such as `a.mov` and `a.mkv`. Convert the second one by itself with `-o`.

### "was saved, but it lasts 40.0 s instead of 60.0 s"

The original is probably damaged or was cut off while copying. Check the result before you rely on it.

### "already well compressed; nothing saved"

The new file would have been bigger. Try `--quality low` or `--size 720`.

### "this ffmpeg was built without ..."

Some versions of ffmpeg leave parts out. The one from Ubuntu (`sudo apt install ffmpeg`) has everything that the scripts need. On Windows, choose a build that is called "full".

### "ffmpeg crashed"

That is a bug in ffmpeg and not in your video. It often works the second time. If it doesn't, install another version.

### "is too small for a video this long"

Raise `--target-mb`, or trim the video first. A smaller `--size` doesn't help here, because the limit leaves too little for each second.

### "can't get under ... MB"

For `compress_video.py`, shrink the picture with `--size`, raise `--target-mb`, or trim the video first. For `video_to_gif.py`, pick a shorter part, lower `--fps`, or raise `--max-mb`.

### "this is an HDR video"

The result has standard colors and can look washed out. The scripts don't convert HDR colors.

### "subtitles are not carried over"

The output type, or the kind of change, can't keep them. The original still has them.

### "ffmpeg failed (see the messages above)"

The lines above it are ffmpeg's own explanation. A full disk and a damaged input are common causes.

### "files can't hold" a codec

Each file type takes only certain codecs. The message names those that fit, and so does [the table for convert_video](video/convert_video.md#codecs).

### "this is mp4 with h264 already"

There is nothing to convert. If the video doesn't play somewhere, the sound or the resolution may be the reason, so try [resize_video](video/resize_video.md) or [compress_video](video/compress_video.md). If it is too big, use `compress_video` too.

### "there are no captions in ..."

The file is empty, or isn't really a subtitle file. Open it in a text editor: an `.srt` file has a number, a line with two times such as `00:00:01,000 --> 00:00:04,000`, and then the text.

### "there are no black bars" although you see some

They may not be quite black. Raise `--darkness`, such as to 40. If a logo or subtitles are inside the bars, they count as picture and the bars stay.

## Tables

### "isn't valid CSV"

The message says in which line. Often a quote is never closed, or there is text right after a closing quote. Correct the line in a text editor.

### Everything ends up in one column

The separator was recognized wrongly. Name it, such as `convert_table.py --input-separator semicolon`.

### "can't read .xlsx"

Open the file in Excel or LibreOffice, and save it as CSV.

### "this JSON isn't a table"

A table is a list of objects that have the same names in them, such as `[{"name": "Ann"}, {"name": "Bob"}]`. If the list is deeper inside the file, copy it out into a file of its own.

### "this file isn't UTF-8, so it was read as Windows text"

Older Windows programs save text in another way. If letters with accents look wrong in the result, save the original as UTF-8 in the program it comes from.

## The helpful command and jobs

### "helpful: command not found"

Run `python3 helpful.py install` in the folder of the scripts, and then sign out and in again. If you moved that folder, run it once more.

### "no file matches"

A `*` or `?` in a job stands for file names, and there were none. Paths start from your home folder, so write `~/Videos/*.mov` and not `*.mov`. If it isn't about files, put it in quotes.

### "a quote isn't closed"

There is a single `'` or `"` in that line of the job. Put double quotes around a name with a `'` in it: `~/"Ann's files"`.

### "is still running"

The job was started before and hasn't finished. `helpful job log NAME` shows how far it is.

### A job works by hand but not on a schedule

Read `helpful job log NAME`. Often a disk wasn't connected, or the schedule belongs to another user, such as root, whose jobs and home folder are different.
