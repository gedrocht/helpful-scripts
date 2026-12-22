# change_sound.py

Removes the sound of videos, replaces it, or puts music under it. The picture is copied, so it is fast and loses nothing. Needs ffmpeg.

```sh
python3 scripts/video/change_sound.py clip.mp4 --mute
python3 scripts/video/change_sound.py clip.mp4 --sound music.mp3 --loop --fade
python3 scripts/video/change_sound.py talk.mp4 --sound music.mp3 --keep --volume 20 --loop
```

The results are `clip-muted.mp4`, `clip-sound.mp4` and `talk-sound.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos | |
| `--mute` | Removes the sound | |
| `--sound` | Uses the sound of this audio file or video instead | |
| `--keep` | Keeps the old sound too, and mixes the two | Off |
| `--volume` | How loud the new sound is in percent, 1 to 400 | 100 |
| `--loop` | Repeats the new sound until the video ends | Off, so silence follows |
| `--fade` | Fades the new sound out in the last 3 seconds | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give either `--mute` or `--sound`. The other options need `--sound`.

## Good to know

- The result is as long as the video. Longer music is cut off, so `--fade` makes a nicer end.
- For music under a voice, start with `--volume 20`.
- `--sound` makes one stereo track, and uses only the first audio track of each file.
- The file type stays the same for MP4, MOV, MKV and WebM. Others become MKV.
- To save the sound as a file, use [extract_audio](extract_audio.md).
