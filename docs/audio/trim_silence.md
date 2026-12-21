# trim_silence.py

Shortens long pauses in audio recordings, such as lectures, interviews and voice memos. Needs ffmpeg.

```sh
python3 scripts/audio/trim_silence.py lecture.mp3
python3 scripts/audio/trim_silence.py memo.m4a --pause 0.3
```

```
lecture-trimmed.mp3 (41.2 MB, 212 pauses shortened, 0:58:03 to 0:49:20)
```

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more audio files | |
| `--pause SECONDS` | Pauses longer than this are cut down to this. `0` removes every pause of at least 0.1 seconds. | 0.7 |
| `--threshold DB` | What counts as quiet, from -90 to -10. Closer to zero cuts more. | Chosen for each recording |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## If it cuts too much or too little

It normally counts sound as quiet when it is 16 dB below the loudness of the recording.

- **Too little is cut:** the background noise is too loud. Run [clean_audio](clean_audio.md) first, or try `--threshold -30`.
- **Soft words are cut:** try a lower number, such as `--threshold -50`.

## Good to know

- Half of what is left of a pause comes from its start and half from its end, so words aren't clipped.
- It is for audio only. Save a video's sound with [extract_audio](../video/extract_audio.md) first.
- If there are no long pauses, nothing is saved.
- Chapters are not kept, because their times would be wrong. Only the first audio track is used.
