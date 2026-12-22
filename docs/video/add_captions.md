# add_captions.py

Adds captions to a video, from a subtitle file or as one text. Needs ffmpeg.

```sh
python3 scripts/video/add_captions.py talk.mp4 --captions talk.srt
python3 scripts/video/add_captions.py talk.mp4 --text "Berlin, 1989" --start 0:02 --end 0:06 --position top
python3 scripts/video/add_captions.py talk.mp4 --captions talk.srt --switchable --language eng
```

The result is `talk-captions.mp4`. With `--switchable`, it is an MKV file, unless the video is an MP4 or MOV file.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One video | |
| `--captions` | A subtitle file: `.srt`, `.vtt`, `.ass` or `.ssa` | |
| `--text` | One text to show instead. `\n` starts a new line. It can't have `{` or `}` in it. | |
| `--start`, `--end` | With `--text`: when it appears and disappears | The whole video |
| `--switchable` | Adds the captions as a track that the player can show or hide | Off, so they become part of the picture |
| `--language` | With `--switchable`: three letters such as `eng`, `fre` or `ger`, which players show as a name | |
| `--size` | `small`, `medium` or `large` letters | `medium` |
| `--position` | `bottom`, `middle` or `top` | `bottom` |
| `--color` | `white`, `yellow`, `cyan`, `green` or `black` | `white` |
| `--box` | Puts a box behind the letters, for restless pictures | Off |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give either `--captions` or `--text`.

## In the picture or as a track

| | In the picture | With `--switchable` |
| --- | --- | --- |
| Who sees them | Everyone, everywhere | Only who switches them on. Many websites and phones ignore them. |
| Speed | Slower, because the video is encoded again | Almost instant, and the picture stays exactly the same |
| Size, position, color and box | As you choose | Up to the player |

## Good to know

- The scripts can't listen, so they can't write the captions for you. Many video websites offer that as a download in `.srt` or `.vtt`.
- `.ass` and `.ssa` files bring their own look, so the options for size, position, color and box don't change them.
- Files from Windows with older kinds of letters work too, for Western European languages. For others, save the file as UTF-8 first.
- Captions that are in the video already are not kept.
