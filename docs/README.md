# Documentation

The same pages are easier to read on [the website](https://gedrocht.github.io/helpful-scripts/).

New here? Read [What this is](overview.md), then [Getting started](getting-started.md).

## Using the scripts

- [Getting started](getting-started.md): installing, running a script, and running one on a server or on a schedule
- [Common tasks](recipes.md): which scripts to use for what, and how to combine them
- [The helpful command](command.md): one command that finds and runs every script
- [Jobs](jobs.md): running several scripts in order, by hand or on a schedule
- [The web app](web-app.md): running the scripts from a browser, also from other computers on the network
- [The API](api.md): running the scripts from your own programs, with Swagger and Postman
- [Problems and fixes](troubleshooting.md): what the error messages mean
- [Words explained](glossary.md): short explanations of technical words

| File scripts | |
| --- | --- |
| [find_duplicates](files/find_duplicates.md) | List files with identical contents |
| [bulk_rename](files/bulk_rename.md) | Find and replace text in file names |
| [tidy_folder](files/tidy_folder.md) | Sort loose files into subfolders by type |
| [backup_folder](files/backup_folder.md) | Save a folder as a dated zip file |
| [prune_backups](files/prune_backups.md) | Delete old backups, keeping some of each age |
| [compare_folders](files/compare_folders.md) | List what is missing or different between two folders |
| [verify_files](files/verify_files.md) | Notice files that get damaged or disappear |

| Video scripts | |
| --- | --- |
| [video_to_gif](video/video_to_gif.md) | Turn a video, or part of one, into a GIF |
| [compress_video](video/compress_video.md) | Make videos smaller |
| [level_audio](video/level_audio.md) | Even out loud and quiet sound |
| [change_speed](video/change_speed.md) | Speed up or slow down videos |
| [trim_video](video/trim_video.md) | Keep one part of a video, or remove parts |
| [join_videos](video/join_videos.md) | Join videos end to end |
| [extract_audio](video/extract_audio.md) | Save the sound as an audio file, or convert audio |
| [preview_sheet](video/preview_sheet.md) | Make one picture with frames from across a video |
| [check_videos](video/check_videos.md) | Find damaged or cut-off videos |
| [convert_video](video/convert_video.md) | Convert videos to another file type or codec |
| [resize_video](video/resize_video.md) | Resize videos to a standard resolution or another shape |
| [add_captions](video/add_captions.md) | Add captions to a video |
| [video_effects](video/video_effects.md) | Change the look of videos with effects |
| [change_sound](video/change_sound.md) | Remove or replace the sound, or add music |
| [rotate_video](video/rotate_video.md) | Turn or mirror videos |
| [stabilize_video](video/stabilize_video.md) | Calm down shaky videos |
| [add_watermark](video/add_watermark.md) | Put a logo or text on videos |
| [remove_black_bars](video/remove_black_bars.md) | Cut off black bars |
| [make_slideshow](video/make_slideshow.md) | Make a video from pictures |

| Audio scripts | |
| --- | --- |
| [clean_audio](audio/clean_audio.md) | Reduce background noise, rumble and hum |
| [trim_silence](audio/trim_silence.md) | Shorten long pauses |
| [split_audio](audio/split_audio.md) | Split long recordings and audiobooks into parts |
| [audio_effects](audio/audio_effects.md) | Change the sound with effects |
| [trim_audio](audio/trim_audio.md) | Keep one part, with fades |
| [join_audio](audio/join_audio.md) | Join or mix audio files |
| [draw_audio](audio/draw_audio.md) | Draw sound as a picture or video |

| Image scripts | |
| --- | --- |
| [shrink_images](images/shrink_images.md) | Make pictures smaller, and convert them |
| [remove_photo_info](images/remove_photo_info.md) | Remove hidden details, such as the location |
| [sort_photos](images/sort_photos.md) | Sort photos into folders by date |
| [image_effects](images/image_effects.md) | Change the look of pictures with effects |
| [carve_images](images/carve_images.md) | Make pictures narrower or wider without squeezing what is in them |
| [adjust_images](images/adjust_images.md) | Turn, crop, and change brightness and color |
| [make_collage](images/make_collage.md) | Put several pictures into one |
| [animate_images](images/animate_images.md) | Make an animated GIF or WebP from pictures |

| Data scripts | |
| --- | --- |
| [convert_table](data/convert_table.md) | Convert tables between CSV, TSV, JSON and Markdown |
| [clean_table](data/clean_table.md) | Remove duplicate rows, empty rows and stray spaces |
| [summarize_table](data/summarize_table.md) | Show what is in a table |

| System scripts | |
| --- | --- |
| [check_server](system/check_server.md) | Check a Linux server for common problems |
| [find_space](system/find_space.md) | Show what fills a disk |

## Changing the scripts

- [How the project is built](how-it-works.md): the parts, how scripts share code, and the reasons behind it
- [Adding a script](adding-a-script.md): what a new script needs, including its documentation
- [Testing](testing.md): how to run the tests, where new ones go, and what GitHub checks
- [How the video scripts work](video-common.md): the shared code, and the ffmpeg 4.2 problems it works around
- [The documentation website](website.md): how these pages become a website
