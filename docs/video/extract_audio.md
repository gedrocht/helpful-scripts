# extract_audio.py

Saves the sound of videos as audio files, or converts audio files to another type. Needs ffmpeg.

```sh
python3 scripts/video/extract_audio.py talk.mp4
python3 scripts/video/extract_audio.py talk.mp4 --format original
python3 scripts/video/extract_audio.py song.flac --format mp3 --quality high
```

The result is `talk.mp3`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more videos or audio files | |
| `--format` | `mp3`, `m4a`, `opus`, `flac`, `wav` or `original` | `mp3` |
| `--quality` | `high`, `medium` or `low`, for MP3, M4A and Opus. Lower makes smaller files. | `medium` |
| `--track` | Which audio track, for videos with several languages | 1 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share). The name has to end in the format's extension. | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Which format

| Format | Best for |
| --- | --- |
| `mp3` | Playing anywhere |
| `m4a` | Phones and Apple devices |
| `opus` | Small files, such as speech |
| `flac` | Editing or keeping, without further loss, in a smaller file than WAV |
| `wav` | Programs that need WAV |
| `original` | An exact copy of the sound, and the fastest. The file type depends on the video, usually `.m4a`. |

## Good to know

- FLAC and WAV can't bring back quality that the video's own sound has already lost.
- MP3 and Opus are saved in stereo, even if the video has surround sound.
- Chapters are not kept.
