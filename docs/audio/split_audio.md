# split_audio.py

Splits long recordings and audiobooks into parts. The cuts fall in pauses, not in the middle of a word. Needs ffmpeg.

```sh
python3 scripts/audio/split_audio.py lecture.mp3 --every 30:00
python3 scripts/audio/split_audio.py lecture.mp3 --parts 4
python3 scripts/audio/split_audio.py book.m4b --chapters
```

The parts are `lecture-01.mp3`, `lecture-02.mp3` and so on, in a new folder `lecture-parts`. With `--chapters`, the names include the chapter titles.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more audio files: `.mp3`, `.m4a`, `.m4b`, `.opus`, `.ogg`, `.flac` or `.wav` | |
| `--every TIME` | About how long each part should be, such as `30:00` or `1:00:00` | |
| `--parts N` | How many parts to make, about equally long | |
| `--chapters` | Makes one part for each chapter in the file | |
| `-o`, `--output` | The folder for the parts. It is created if needed, but with several files it has to exist. | `NAME-parts`, beside the original |
| `--overwrite` | Replaces parts from an earlier run | Off |

Choose one of `--every`, `--parts` and `--chapters`.

## Good to know

- It cuts in the longest pause within a fifth of a part's length, and at most a minute, from the planned time. If there is none, it cuts at the planned time and says so.
- With `--every`, a leftover shorter than a quarter of a part is added to the last part.
- The sound isn't encoded again, so nothing is lost. The parts keep the artist and album, and get track numbers. A cover picture isn't copied.
- `--overwrite` replaces parts with the same names. If the earlier run made more parts, delete the rest yourself.
- For other types, such as `.aac`, run [extract_audio](../video/extract_audio.md) with `--format original` first.
