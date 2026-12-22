# audio_effects.py

Changes how recordings, music and videos sound, with one of 27 effects. Needs ffmpeg.

```sh
python3 scripts/audio/audio_effects.py telephone voice.wav
python3 scripts/audio/audio_effects.py nightcore song.mp3 --strength 70
```

The result is `voice-telephone.wav`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `effect` | The name of an effect, see below | |
| `file` | One or more audio files or videos | |
| `--strength` | From 1 to 100. 1 is subtle and 100 is extreme. | 50 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Effects

| Effect | What it sounds like |
| --- | --- |
| `echo` | Repeats that fade away, as in the mountains |
| `hall` | A big, empty room |
| `bathroom` | A small room with tiles |
| `underwater` | Dull and bubbly, as under water |
| `next_door` | Music from behind a wall |
| `telephone` | A phone call |
| `old_radio` | Thin and rough, like an old radio |
| `megaphone` | Loud, narrow and distorted |
| `retro_game` | Crunchy sound with few steps, like an old game console |
| `robot` | A flat, metallic voice |
| `chipmunk` | A high voice, at the same speed |
| `giant` | A deep voice, at the same speed |
| `whisper` | A voice without its tone |
| `karaoke` | Softens what is in the middle, which is often the singer. It needs stereo music |
| `nightcore` | Faster and higher |
| `slowed` | Slower and deeper, with some reverb |
| `bass_boost` | More bass |
| `bright` | More treble |
| `around` | Wanders from ear to ear. Best with headphones |
| `wide` | A wider stereo picture |
| `chorus` | As if several played together |
| `flanger` | A whoosh like a passing jet |
| `phaser` | Swirling, like an electric piano of the seventies |
| `tremble` | Quickly louder and softer |
| `wobble` | Quickly higher and lower, like a worn tape |
| `distortion` | Overdriven, like an electric guitar |
| `backward` | Played from the end to the start. The strength makes no difference |

## Good to know

- To combine effects, use the result of one as the input of the next.
- The picture of a video is copied without loss. `nightcore`, `slowed` and `backward` only work for audio files, because they change when things are heard.
- The result is always stereo.
- `karaoke` can't tell a singer from other sounds in the middle, and does nothing for mono recordings but make them softer.
- To remove noise, use [clean_audio](clean_audio.md). To change only the speed, use [change_speed](../video/change_speed.md).
