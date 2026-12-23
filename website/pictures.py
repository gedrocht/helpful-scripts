#!/usr/bin/env python3
"""Make the example pictures in docs/pictures/ by running the scripts on a drawn landscape. Needs ffmpeg, NumPy and Pillow 10.1."""
import argparse
import array
import math
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, __version__

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS / "video"))

from effects_common import EFFECTS

# The colors of the website, so that the sheets fit into its pages.
BACKGROUND, TEXT = "#1a0f18", "#f5ecef"
STYLES = ("waveform", "spectrogram", "wave", "bars", "circle")
FITS = ("bars", "blur", "crop", "stretch")


def run(script, *arguments):
    """Run one of the scripts. Raise CalledProcessError if it fails."""
    subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, arguments)], check=True, stdout=subprocess.DEVNULL)


def ffmpeg(*arguments):
    """Run ffmpeg without its messages. Raise CalledProcessError if it fails."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, arguments)], check=True, stdin=subprocess.DEVNULL)


def blend(first, second, share):
    """Return the color that lies between two others. A share of 0 gives the first, and 1 the second."""
    return tuple(round(a + (b - a) * share) for a, b in zip(first, second))


def landscape():
    """Return the picture that the examples start from. It is drawn, so that it belongs to nobody and shows no real place."""
    scale = 2  # drawn bigger and then shrunk, which makes the edges smooth
    picture = Image.new("RGB", (960 * scale, 640 * scale))
    draw = ImageDraw.Draw(picture)

    def shape(color, *points):
        draw.polygon([(x * scale, y * scale) for x, y in points], fill=color)

    def box(color, left, top, right, bottom):
        draw.rectangle([value * scale for value in (left, top, right, bottom)], fill=color)

    def disc(color, x, y, radius):
        draw.ellipse([value * scale for value in (x - radius, y - radius, x + radius, y + radius)], fill=color)

    for y in range(400):
        box(blend((38, 92, 168), (250, 190, 130), y / 400), 0, y, 960, y + 1)
    disc((255, 236, 170), 690, 250, 52)
    shape((92, 88, 140), (0, 330), (170, 150), (300, 290), (430, 120), (640, 400), (0, 400))
    shape((245, 240, 250), (170, 150), (205, 188), (180, 200), (160, 190), (135, 188))
    shape((245, 240, 250), (430, 120), (478, 184), (445, 200), (425, 182), (385, 174))
    shape((70, 110, 120), (480, 400), (700, 290), (960, 380), (960, 400))
    for y in range(400, 640):
        box(blend((235, 170, 130), (24, 70, 110), ((y - 400) / 240) ** 0.6), 0, y, 960, y + 1)
    for step, y in enumerate(range(412, 560, 14)):
        box((255, 225, 170), 630 + step * 4 + step % 3 * 9, y, 750 - step * 4 + step % 2 * 14, y + 4)
    shape((58, 120, 62), (0, 520), (260, 470), (520, 540), (700, 640), (0, 640))
    box((200, 60, 50), 110, 430, 270, 530)
    shape((90, 50, 45), (92, 432), (190, 350), (288, 432))
    box((70, 40, 35), 170, 470, 210, 530)
    for x in (124, 226):
        box((255, 230, 140), x, 452, x + 30, 482)
    for x, y, radius in ((400, 470, 46), (365, 495, 34), (436, 498, 36)):
        disc((36, 92, 50), x, y, radius)
    box((92, 62, 40), 392, 500, 410, 560)
    shape((250, 250, 250), (600, 470), (760, 470), (730, 500), (630, 500))
    shape((240, 90, 60), (676, 350), (676, 460), (600, 460))
    shape((255, 250, 240), (684, 370), (684, 460), (745, 460))
    return picture.resize((960, 640), Image.LANCZOS)


def sheet(tiles, columns, size):
    """Return one picture with all tiles, given as (name, picture), each with its name below. Smaller ones are centered."""
    gap, line = 16, 36
    width, height = size
    rows = -(-len(tiles) // columns)
    result = Image.new("RGB", (columns * (width + gap) - gap, rows * (height + line + gap) - gap), BACKGROUND)
    draw = ImageDraw.Draw(result)
    for place, (name, picture) in enumerate(tiles):
        left, top = place % columns * (width + gap), place // columns * (height + line + gap)
        small = picture.convert("RGB")
        small.thumbnail(size, Image.LANCZOS)
        result.paste(small, (left + (width - small.width) // 2, top + (height - small.height) // 2))
        draw.text((left + width / 2, top + height + line / 2), name, TEXT, ImageFont.load_default(22), anchor="mm")
    return result


def effects(folder, sample):
    """Return a sheet with every picture effect at the usual strength."""
    tiles = [("the original", Image.open(sample))]
    for name in EFFECTS:
        run("images/image_effects.py", name, sample, "-o", folder / f"{name}.png")
        tiles.append((name, Image.open(folder / f"{name}.png")))
    return sheet(tiles, 4, (320, 214))


def shapes(folder, sample):
    """Return a sheet with what resize_video.py does when a video gets another shape."""
    clip = folder / "clip.mp4"
    ffmpeg("-loop", 1, "-i", sample, "-t", 1, "-vf", "crop=960:540", "-pix_fmt", "yuv420p", clip)
    tiles = []
    for name in FITS:
        run("video/resize_video.py", clip, "--shape", "9:16", "--height", 540, "--fit", name, "-o", folder / f"{name}.mp4")
        ffmpeg("-i", folder / f"{name}.mp4", "-frames:v", 1, folder / f"{name}.png")
        tiles.append((name, Image.open(folder / f"{name}.png")))
    return sheet(tiles, 4, (304, 540))


def carving(folder, sample):
    """Return a sheet that compares carve_images.py with squeezing and cropping."""
    run("images/carve_images.py", sample, "--width", 640, "-o", folder / "carved.png")
    original = Image.open(sample)
    return sheet([("the original", original), ("carved", Image.open(folder / "carved.png")),
                  ("squeezed", original.resize((640, 640), Image.LANCZOS)), ("cropped", original.crop((160, 0, 800, 640)))],
                 2, (450, 300))


def melody(path):
    """Save eight seconds of a made-up tune as a stereo WAV file: plucked notes, a bass and a drum."""
    rate, seconds, chance = 22050, 8, random.Random(7)
    notes = [(step / 4, chance.choice((262, 294, 330, 392, 440, 523, 587)), chance.uniform(-1, 1)) for step in range(seconds * 4)]
    frames = array.array("h")
    for place in range(rate * seconds):
        time = place / rate
        beat = time % 0.5
        middle = 0.1 * math.sin(2 * math.pi * 98 * time) + 0.5 * math.exp(-30 * beat) * chance.uniform(-1, 1)
        left = right = middle
        for start, pitch, side in notes[max(0, int(time * 4) - 2):int(time * 4) + 1]:
            age = time - start
            tone = 0.45 * math.exp(-6 * age) * sum(math.sin(2 * math.pi * pitch * part * age) / part for part in range(1, 9))
            left += tone * (1 - side) / 2
            right += tone * (1 + side) / 2
        fade = min(1, time / 2, (seconds - time) / 2)
        frames.extend(int(32000 * fade * max(-1, min(1, value))) for value in (left, right))
    if sys.byteorder == "big":
        frames.byteswap()
    with wave.open(str(path), "wb") as file:
        file.setparams((2, 2, rate, 0, "NONE", ""))
        file.writeframes(frames.tobytes())


def sound(folder, _sample):
    """Return a sheet with every style of draw_audio.py, for a made-up tune."""
    tune = folder / "tune.wav"
    melody(tune)
    tiles = []
    for name in STYLES:
        still = name in ("waveform", "spectrogram")
        made = folder / f"{name}{'.png' if still else '.mp4'}"
        run("audio/draw_audio.py", name, tune, "--color", "orange", "--width", 640, "--height", 360, "-o", made)
        if not still:
            ffmpeg("-ss", 4.1, "-i", made, "-frames:v", 1, folder / f"{name}.png")
        tiles.append((name, Image.open(folder / f"{name}.png")))
    return sheet(tiles, 3, (420, 236))


SHEETS = {"effects.jpg": effects, "shapes.jpg": shapes, "carving.jpg": carving, "sound.png": sound}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "docs" / "pictures",
                        help="folder for the pictures (default: docs/pictures)")
    args = parser.parse_args()
    if tuple(map(int, __version__.split(".")[:2])) < (10, 1):  # older ones can't write with a font of their own
        parser.error(f"this needs Pillow 10.1 or newer, and here is {__version__}")
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        sample = Path(folder, "landscape.png")
        landscape().save(sample)
        for name, make in SHEETS.items():
            work = Path(folder, make.__name__)  # a folder for each, because two of them make a file called "bars"
            work.mkdir()
            result = make(work, sample)
            options = {"quality": 82, "optimize": True} if name.endswith(".jpg") else {}
            if make is effects:
                options["comment"] = " ".join(EFFECTS)  # so that a test can tell what is in the picture
            result.save(args.output / name, **options)
            print(f"{args.output / name} ({result.width}x{result.height})")


if __name__ == "__main__":
    main()
