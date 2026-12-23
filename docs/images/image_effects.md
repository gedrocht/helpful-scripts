# image_effects.py

Changes the look of pictures, with one of 35 effects. Needs ffmpeg.

```sh
python3 scripts/images/image_effects.py cartoon photo.jpg
python3 scripts/images/image_effects.py fisheye photo.jpg --strength 80
```

The result is `photo-cartoon.jpg`, beside the original.

| Option | What it does | Default |
| --- | --- | --- |
| `effect` | The name of an effect, from [the list for videos](../video/video_effects.md#effects) | |
| `file` | One or more pictures | |
| `--strength` | From 1 to 100. 1 is subtle and 100 is extreme. | 50 |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Effects

[![The same landscape with each of the 35 effects, and the name of the effect below it.](../pictures/effects.jpg)](../pictures/effects.jpg)

All of them are at the usual strength of 50. [The list for videos](../video/video_effects.md#effects) describes each one.

## Good to know

- To combine effects, use the result of one as the input of the next.
- It writes JPEG, PNG and WebP. Other types become JPEG.
- See-through parts become white, and hidden details such as the date and place are not kept.
- The sides of the result are even numbers, so it can be one pixel smaller.
- Photos with a wide range of colors, as from newer iPhones, can look a little duller, because their color profile is not kept.
