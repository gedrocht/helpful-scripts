# carve_images.py

Makes pictures narrower, wider, lower or taller without squeezing what is in them. This is called content-aware scaling or seam carving. Needs Pillow and NumPy: `sudo apt install python3-pil python3-numpy`.

```sh
python3 scripts/images/carve_images.py beach.jpg --width 800
python3 scripts/images/carve_images.py beach.jpg --width 1200 --height 600
```

The result is named after its size, such as `beach-800x600.jpg`.

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more pictures | |
| `--width` | New width in pixels, up to twice the old one | As it is |
| `--height` | New height in pixels, up to twice the old one | As it is |
| `-o`, `--output` | [Output file or folder](../getting-started.md#options-that-the-video-scripts-share) | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

Give `--width`, `--height` or both.

## How it works

It looks for a path of pixels from top to bottom where the picture hardly changes, such as through sky, sand or a wall, and cuts it out. It does that again until the picture is narrow enough. To make a picture wider, it doubles such paths instead. People and things in between keep their shape.

![A landscape made a third narrower. Carved, the house, the tree and the boat keep their shape, and the mountains get steps. Squeezed, everything is thinner. Cropped, a part of the house is missing.](../pictures/carving.jpg)

The picture shows the limits too: the house, the tree and the boat are as before, but the slopes of the mountains have steps where paths were cut out.

## Good to know

- It works best with calm backgrounds. If a picture is full everywhere, or has straight lines and faces that fill it, those get bent.
- Small changes look best. Try up to a third.
- It takes a few seconds for a picture of 1000 pixels, and minutes for one straight from a camera. [shrink_images](shrink_images.md) makes it smaller first.
- To cut a picture to a shape instead, use [adjust_images](adjust_images.md) with `--crop`.
