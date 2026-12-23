# draw_audio.py

Turns sound into something to look at: a picture of its waveform, or a video that moves with it. Needs ffmpeg.

```sh
python3 scripts/audio/draw_audio.py waveform talk.mp3
python3 scripts/audio/draw_audio.py bars song.mp3 --background cover.jpg --color orange
```

The results are `talk-waveform.png` and `song-bars.mp4`. The videos have the sound in them, so they can go straight to a video website.

| Option | What it does | Default |
| --- | --- | --- |
| `style` | What to draw, see below | |
| `file` | One or more audio files or videos | |
| `--color` | `white`, `black`, `blue`, `green`, `orange`, `pink` or `red` | `blue` |
| `--background` | A picture to draw on. It is cropped to fit. | Black, or white for black lines |
| `--width`, `--height` | Size in pixels, 64 to 4096 | 1280 and 720 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

| Style | What it draws |
| --- | --- |
| `waveform` | The whole recording as one wave, as a picture |
| `spectrogram` | The pitches over time, as a picture. It has its own colors, and no background. |
| `wave` | A line that moves with the sound, as a video |
| `bars` | Bars for low to high pitches, as a video |
| `circle` | A figure that shows how left and right differ, as a video. Mono sound gives only a line. |

![The five styles for the same tune, in orange. The last three are single moments of a video.](../pictures/sound.png)

## Good to know

- For an upright video, use `--width 1080 --height 1920`.
- Pictures can be saved as `.png` or `.jpg`, and videos as `.mp4`, `.mov` or `.mkv`.
