# preview_sheet.py

Makes one picture with frames from across a video, to see what is in it without playing it. Needs ffmpeg.

```sh
python3 scripts/video/preview_sheet.py talk.mp4
python3 scripts/video/preview_sheet.py talk.mp4 --columns 6 --rows 5
```

The result is `talk-preview.jpg`. It also prints the time of each frame:

```
talk-preview.jpg (0.2 MB)
  Row 1 0.6s 1.9s 3.1s 4.4s
  Row 2 5.6s 6.9s 8.1s 9.4s
  Row 3 10.6s 11.9s 13.1s 14.4s
  Row 4 15.6s 16.9s 18.1s 19.4s
```

Longer videos show times such as `0:12:30`, which you can give to [trim_video.py](trim_video.md).

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--columns` | Frames across, 1 to 12 | 4 |
| `--rows` | Frames down, 1 to 20 | 4 |
| `--width` | Width of each frame in pixels, 64 to 1920 | 320 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share). The name can end in `.jpg`, `.jpeg` or `.png`. | A JPG beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- The frames are spread evenly, and each comes from the middle of its part of the video.
- A JPEG can be at most 65,500 pixels high or wide. Many rows of large frames from an upright video can go over that.
- If the sound lasts longer than the picture, the last frame is repeated, and a note says so.
