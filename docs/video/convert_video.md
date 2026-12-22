# convert_video.py

Converts videos to another file type or codec. Needs ffmpeg.

```sh
python3 scripts/video/convert_video.py clip.mkv --to mp4
python3 scripts/video/convert_video.py clip.mp4 --codec h265
python3 scripts/video/convert_video.py *.mp4 --to webm --quality high
```

The first one makes `clip.mp4`. If only the file type changes and the new one can hold the picture as it is, the picture is copied: that takes seconds and loses nothing. It says which of the two happened.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--to` | `mp4`, `mkv`, `webm`, `mov`, `avi` or `ts` | MP4, or what the codec needs. A name after `-o` also counts. |
| `--codec` | How the picture is stored, see below | The picture is copied if the file type allows it |
| `--quality` | `high`, `medium` or `low`. Lower makes smaller files. It only matters when the picture is encoded again. | `medium` |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give `--to`, `--codec` or both, or `-o` with a name.

## Codecs

| Codec | Good for | Fits into |
| --- | --- | --- |
| `h264` | Everything. It plays nearly everywhere. | mp4, mkv, mov, avi, ts |
| `h265` | Smaller files on newer devices | mp4, mkv, mov, ts |
| `vp9` | Websites | webm, mp4, mkv |
| `av1` | The smallest files, but it takes very long and needs new devices | mp4, mkv, webm |
| `prores` | Editing, such as in Final Cut or Premiere. Very big. | mov, mkv |
| `dnxhr` | Editing, such as in Avid or DaVinci Resolve. Very big. | mov, mkv |
| `mpeg4` | Old players and devices | avi, mp4, mkv, mov |
| `ffv1` | Archives. Nothing gets lost when the picture is stored, and it is very big. | mkv, avi |

## Good to know

- To make a video smaller, use [compress_video](compress_video.md), which can also aim for a size. To save only the sound, use [extract_audio](extract_audio.md).
- All audio tracks are kept. They are copied if the file type can hold them, and encoded again if not. Text subtitles are kept in MP4, MOV and MKV.
- AV1 is very slow with the ffmpeg of Ubuntu 20.04. In a test with 4 processor cores, one minute in 720p would have taken almost three hours. Newer versions are much faster. VP9 is the better choice there.
- DNxHR needs a picture of at least 256x120 pixels.
- HDR videos lose their HDR colors when the picture is encoded again.
