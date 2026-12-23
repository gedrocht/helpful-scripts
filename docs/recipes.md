# Common tasks

Most things take one script. This page has the ones that take several, or where it isn't obvious which script does it.

The commands use the short form, `helpful NAME`, which works after [installing the command](command.md#use-it-from-any-folder). Without it, type `python3 helpful.py NAME` in the folder of the scripts. In [the web app](web-app.md), pick the script with the same name. On Windows, `*` in a name [only works in a job](command.md#good-to-know).

Every script saves a new file beside the original, and the next step uses that file. When you are happy with the last one, delete those in between.

## Send a video that is too big

```sh
helpful compress_video talk.mp4 --target-mb 25
```

Put the limit of the email or chat program after `--target-mb`. If the result looks bad, cut the video first with [trim_video](video/trim_video.md), or add `--size 480`. More in [compress_video](video/compress_video.md).

## Make an upright clip for phones from a wide video

Cut out the part, change its shape, and put a line of text on it:

```sh
helpful trim_video talk.mp4 --start 2:00 --end 2:40 --exact
helpful resize_video talk-trimmed.mp4 --size 1080p --shape 9:16 --fit blur
helpful add_captions talk-trimmed-1080x1920.mp4 --text "The whole talk is on our website" --position top --box
```

[resize_video](video/resize_video.md#when-the-shape-changes) shows what the other ways to change the shape look like. Add the text last, so that it isn't cut off or blurred.

## Put music under someone who talks

```sh
helpful level_audio talk.mp4
helpful change_sound talk-leveled.mp4 --sound music.mp3 --keep --volume 20 --loop --fade
```

The first step makes the voice even, so that the music doesn't drown the quiet parts. Both leave the picture as it is, so you can try other volumes quickly. Add `--overwrite` to replace the last try.

## Turn a recording into an episode, and into a video

```sh
helpful clean_audio episode.wav
helpful join_audio intro.mp3 episode-clean.wav -o episode.mp3
helpful draw_audio bars episode.mp3 --background cover.jpg
```

`episode.mp3` is for podcast apps. `episode-bars.mp4` is for video websites, which don't take sound alone. [trim_silence](audio/trim_silence.md) shortens long pauses before you add the intro.

## Improve an old or shaky recording

```sh
helpful remove_black_bars tape.mp4
helpful stabilize_video tape-cropped.mp4
```

Do it in this order, because the bars don't shake along with the picture. For hiss and hum in the sound, use [clean_audio](audio/clean_audio.md) on the result.

## Try an effect before you wait for the whole video

```sh
helpful video_effects old_film clip.mp4 --try-at 0:03
helpful video_effects old_film clip.mp4 --strength 80
```

The first line saves one picture. [All 35 effects side by side](video/video_effects.md#effects) help you choose, and [image_effects](images/image_effects.md) has the same ones for photos.

## Post photos without saying where you live

```sh
helpful remove_photo_info IMG_1.jpg --check
helpful shrink_images IMG_1.jpg --max-size 1600
```

The first line shows what is hidden in the photo, such as the place where it was taken. The second one saves a smaller copy without any of that. To keep the full size and quality, use `remove_photo_info` without `--check`.

## Show a trip in one file

```sh
helpful make_collage IMG_*.jpg -o trip.jpg
helpful make_slideshow IMG_*.jpg --music song.mp3 -o trip.mp4
helpful animate_images IMG_*.jpg --seconds 0.3 -o trip.gif
```

These are three ways to do it: one picture, a video with music, or a short animation. Pictures appear in the order of their names. [sort_photos](images/sort_photos.md) puts photos into folders by date first.

## Clean up a list before you open it in Excel

```sh
helpful summarize_table contacts.csv
helpful clean_table contacts.csv --unique email --sort name
helpful convert_table contacts-clean.csv -o contacts-excel.csv --excel
```

The first line shows the columns and what is in them, and changes nothing. In a country that writes 1,5 for one and a half, add `--separator semicolon` to the last one.

## Keep photos safe for years

Make a job with `helpful job new photos`, and put this into its file:

```
verify_files ~/Pictures
backup_folder ~/Pictures /mnt/backups
prune_backups /mnt/backups --apply
```

If a photo was damaged or has disappeared, `verify_files` stops the job. So the damage isn't copied into a new backup, and the old ones aren't deleted. The same happens after you delete a photo on purpose: `helpful verify_files ~/Pictures --accept` says that this is how it should be. Start the job once by hand, and then [put it on a schedule](jobs.md#run-it-on-a-schedule). Run `prune_backups` without `--apply` first, to see which backups it would delete.

After copying a folder to another disk, `helpful compare_folders ~/Pictures /mnt/usb/Pictures` checks that everything arrived.

## Do any of this from your own program

[The API](api.md) can start every script, follow it, and fetch the result.
