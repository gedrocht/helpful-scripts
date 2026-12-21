# clean_audio.py

Reduces background noise, rumble and hum in recordings, such as hiss, a fan or air conditioning. It works on audio files and videos. A video's picture is copied untouched. Needs ffmpeg.

```sh
python3 scripts/audio/clean_audio.py interview.mp3
python3 scripts/audio/clean_audio.py talk.mp4 --strength strong --hum 60
```

The result is `interview-clean.mp3`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more audio files or videos | |
| `--strength` | `light`, `medium` or `strong`. The noise gets up to 8, 14 or 24 dB quieter. | `medium` |
| `--hum` | Also removes the hum of mains power: `60` in North America, `50` in most other places | Off |
| `--low-cut HZ` | Removes rumble below this pitch, such as wind and traffic. `0` keeps it. | 80 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- It finds the noise by listening to the quietest moments, so a recording needs a few short pauses. Without them, it changes little.
- It removes steady noise. Barking dogs, other voices and echo stay.
- `strong` can make voices sound watery. Listen to a part before you do a whole series.
- For music, use `--strength light --low-cut 0`, or the bass gets weaker.
- To also even out the volume, run [level_audio](../video/level_audio.md) on the result. The other way around makes the noise louder first.
- Types it can't write become `.mkv`.
