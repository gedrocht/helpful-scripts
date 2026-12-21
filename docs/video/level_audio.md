# level_audio.py

Evens out loud and quiet sound, so you can hear the voices without the explosions waking anyone up. This is called dynamic range compression. The picture is copied untouched. Needs ffmpeg.

```sh
python3 scripts/video/level_audio.py movie.mkv
python3 scripts/video/level_audio.py movie.mkv --strength strong
```

The result is `movie-leveled.mkv`. It also works on audio files such as MP3 and FLAC.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos or audio files | |
| `--strength` | `light`, `medium` or `strong`. Strong suits late-night listening. | `medium` |
| `--loudness LUFS` | Overall volume, from -40 to -8. Closer to zero is louder. Broadcast TV is about -23. | -16 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## What it does to the sound

1. Measures each audio track and brings it to the same starting volume, so the settings suit any recording.
2. Turns down the parts above a threshold. The strength sets how much:

   | Strength | Threshold | Ratio |
   | --- | --- | --- |
   | `light` | -22 dB | 2 to 1 |
   | `medium` | -28 dB | 3 to 1 |
   | `strong` | -34 dB | 6 to 1 |

3. Measures again, and sets the overall volume to `--loudness` with peaks below -1.5 dB. If the peaks leave no room for a plain volume change, ffmpeg adjusts the volume as it goes.

## Good to know

- The last line shows the loudness range before and after, in LU. Lower means more even. The measurement ignores very quiet parts, so the number can go up when those parts become loud enough to count.
- Every audio track is leveled. Ones that are silent, or shorter than 0.4 seconds, are left alone.
- The sound is encoded again, so level the original, not an earlier result.
- The output keeps the file type if it can. Types it can't write become `.mkv`.
- Subtitles are kept if the output type allows them.
