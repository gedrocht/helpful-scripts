# Problems and fixes

## File scripts

### "Nothing renamed: ... would both become ..." or "... already exists"

Two files would get the same name, so `bulk_rename.py` changed nothing. Use a longer replacement, or rename the file in the way first.

### "Nothing moved: a file is named 'Other', which is needed as a folder"

`tidy_folder.py` needs a subfolder with that name. Rename the file, then run it again.

### "Stopped after renaming 3 of 10 file(s)" (or moving)

The first three are done and the rest are unchanged. Fix the problem in the message, then run the command without `--apply` to see what is left. Look at the new names first: replacing `IMG` with `IMG_2` again would change the finished files a second time.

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

### "Pillow is not installed"

Run the `sudo apt install` command in the message. Outside Ubuntu, use `python3 -m pip install pillow`.

### "can't read this picture"

The file is damaged, or is a type that Pillow doesn't know, such as an iPhone's HEIC.

## Video scripts

### "ffmpeg is not installed" (or ffprobe, or gifsicle)

Run the `sudo apt install` command in the message.

### "No module named 'video_common'"

The script was copied without `video_common.py`. Keep both in the same folder. For audio and image scripts, keep the `video` folder beside theirs.

### "already exists (add --overwrite to replace it)"

There is a result from an earlier run. Add `--overwrite`, or pick another name with `-o`.

### "the output would replace the original"

The scripts never do this. Choose another name with `-o`.

### "was just made from another input"

Two inputs would get the same output name, such as `a.mov` and `a.mkv`. Convert the second one by itself with `-o`.

### "was saved, but it lasts 40.0 s instead of 60.0 s"

The original is probably damaged or was cut off while copying. Check the result before you rely on it.

### "already well compressed; nothing saved"

The new file would have been bigger. Try `--quality low` or `--size 720`.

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
