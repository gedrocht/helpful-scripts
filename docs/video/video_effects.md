# video_effects.py

Changes the look of videos, with one of 35 effects. Needs ffmpeg.

```sh
python3 scripts/video/video_effects.py cartoon clip.mp4 --try-at 0:10
python3 scripts/video/video_effects.py cartoon clip.mp4 --strength 70
```

The first one saves a single picture, `clip-cartoon.jpg`, so that you can see what you will get. The second one makes the whole video, `clip-cartoon.mp4`.

| Option | What it does | Default |
| --- | --- | --- |
| `effect` | The name of an effect, see below | |
| `file` | One or more videos | |
| `--strength` | From 1 to 100. 1 is subtle and 100 is extreme. | 50 |
| `--try-at` | Saves only one picture from this time, such as `0:10` | The whole video |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Effects

[![The same landscape with each of the 35 effects, and the name of the effect below it.](../pictures/effects.jpg)](../pictures/effects.jpg)

All of them are at the usual strength of 50. Open the picture to see it bigger.

| Effect | What it looks like |
| --- | --- |
| `posterize` | Only a few shades of each color, like a printed poster |
| `grayscale` | Less color, down to black and white |
| `sepia` | Brown tones, like an old photo |
| `negative` | Opposite colors, like a film negative |
| `solarize` | Bright parts turn dark, like a photo that got light in the darkroom |
| `vivid` | Stronger colors and contrast |
| `warm` | Evening light |
| `cold` | Winter light |
| `thermal` | False colors, like a heat camera |
| `night_vision` | Green and grainy, like night goggles |
| `dither` | Few colors mixed with dots, like an old computer |
| `newspaper` | Only black and white dots |
| `pocket_game` | Four shades of green and big pixels, like a handheld game of 1989 |
| `fisheye` | The middle bulges out, like through a door viewer |
| `pinch` | The middle is squeezed together |
| `swirl` | The picture is stirred around its middle |
| `ripple` | Waves, like a reflection in water |
| `mirror` | The left half is mirrored to the right. The strength makes no difference |
| `kaleidoscope` | One corner is mirrored to all four. The strength makes no difference |
| `pixelate` | Big square pixels |
| `blur` | Everything out of focus |
| `sharpen` | Crisper edges |
| `glow` | Bright parts shine, like in a dream |
| `tilt_shift` | Sharp only in the middle, so that everything looks like a toy |
| `edges` | White outlines on black |
| `sketch` | A pencil drawing |
| `cartoon` | Flat colors with dark outlines |
| `emboss` | Pressed into metal |
| `vignette` | Darker corners |
| `film_grain` | Moving grain, like on film |
| `old_film` | Brown, grainy, flickering and with dark corners |
| `vhs` | Smeared colors, noise and lines, like a video tape |
| `scanlines` | Dark lines, like an old television |
| `color_shift` | Red and blue slide apart, like a 3D film without glasses |
| `glitch` | Broken colors and stripes, like a bad connection |

## Good to know

- To combine effects, use the result of one as the input of the next.
- The size of dots, lines and blurs follows the size of the picture, so a small preview looks like the big video. The exception is `dither`, which works on single pixels.
- Fine patterns, such as those from `dither`, `newspaper` and `film_grain`, make big files.
- `mirror` and `kaleidoscope` look the same at every strength.
- All audio tracks are kept. Subtitles are not. Name the output `.mkv` or `.mov` for another file type.
