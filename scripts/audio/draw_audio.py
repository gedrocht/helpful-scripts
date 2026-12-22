#!/usr/bin/env python3
"""Turn sound into something to look at: a picture of its waveform, or a video that moves with it."""
import argparse
import sys
import tempfile
from pathlib import Path

import audio_common  # noqa: F401  (makes the video helpers importable)

# Photos say in hidden details which way up they are.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "images"))

from image_common import upright
from video_common import (Media, VideoError, add_file_arguments, audio_codec, check_length, choose_output, even, ffmpeg, h264,
                          number, plain_copy, report, require_type, run_each, safe_output)

COLORS = {"white": "0xFFFFFF", "black": "0x000000", "blue": "0x4DA3FF", "green": "0x5BE37D", "orange": "0xFF9A3D",
          "pink": "0xFF6FB5", "red": "0xFF5252"}
STYLES = {
    "waveform": "The whole recording as one wave",
    "spectrogram": "The pitches over time, in colors",
    "wave": "A line that moves with the sound, as a video",
    "bars": "Bars for low to high pitches, as a video",
    "circle": "A figure that shows left and right, as a video",
}
PICTURES = ("waveform", "spectrogram")
FPS = 30
MOST_SAMPLES = 2e8  # ffmpeg holds all of them in memory for a picture, and fails above about 5e8


def drawing(style, width, height):
    """Return the filters that draw the sound [a] in white on black."""
    if style == "waveform":
        return f"[a]aformat=channel_layouts=mono,showwavespic=s={width}x{height}:colors=white"
    if style == "wave":
        # The lines are faint where few of them lie on each other, so they are made brighter.
        return (f"[a]aformat=channel_layouts=mono,showwaves=s={width}x{height}:mode=cline:rate={FPS}:colors=white:scale=sqrt,"
                "format=gray,lutyuv=y='clip(val*8,0,255)'")
    if style == "bars":
        # Drawn small and enlarged without smoothing, which makes clean bars out of single columns.
        columns = 48
        return (f"[a]aformat=channel_layouts=stereo,showcqt=s={columns}x{even(height / 4)}:fps={FPS}:axis=0:sono_h=0"
                ":bar_g=2:bar_v=12:cscheme=1|1|1|1|1|1,format=gray,lutyuv=y='clip(val*3,0,255)',"
                f"scale={width}:{height}:flags=neighbor,"
                f"drawgrid=w={width / columns:.4f}:h={height * 2}:t={max(2, round(width / columns / 4))}:c=black")
    side = even(min(width, height))
    return (f"[a]aformat=channel_layouts=stereo,avectorscope=s={side}x{side}:rate={FPS}:zoom=1.5:draw=line:scale=sqrt"
            f":rc=255:gc=255:bc=255:rf=20:gf=20:bf=20,format=gray,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2")


def for_picture(media):
    """Return the filters that make a very long recording small enough for a picture of it, or nothing."""
    seconds = media.length(media.audio[:1]) or 0
    rate = int(media.audio[0].get("sample_rate", 48000))
    if seconds * rate * media.audio[0].get("channels", 2) <= MOST_SAMPLES:
        return ""
    # In bigger pieces, because each of them takes about 1 kB more than its samples.
    return f"aformat=channel_layouts=mono,aresample={min(rate, max(1000, int(MOST_SAMPLES / seconds)))},asetnsamples=n=8192:p=0,"


def draw(path, args):
    """Save a picture or a video of the sound of one file."""
    media = Media(path)
    media.need_audio()
    width, height = even(args.width), even(args.height)
    still = args.style in PICTURES
    kinds = (".png", ".jpg", ".jpeg") if still else (".mp4", ".mov", ".mkv")
    target = choose_output(path, args.output, f"-{args.style}", kinds[0])
    require_type(target, *kinds)
    if args.background and args.style == "spectrogram":
        raise VideoError("a spectrogram fills the whole picture, so it can't have a --background")
    sources = [*args.inputs, *([args.background] if args.background else [])]
    with tempfile.TemporaryDirectory() as folder:
        if args.background:
            copy = plain_copy(args.background, folder)
            if not Media(copy).video:
                raise VideoError(f"{args.background} isn't a picture")
            # Made into a PNG of the right size first, because ffmpeg can't repeat every type, such as GIF.
            fitted = Path(folder, "back.png")
            ffmpeg("-i", copy, "-vf", f"{upright(copy)}scale={width}:{height}:force_original_aspect_ratio=increase,"
                   f"crop={width}:{height},setsar=1", "-frames:v", 1, "-pix_fmt", "rgb24", fitted)
            inputs = [*([] if still else ["-loop", 1, "-framerate", FPS]), "-i", fitted]
            back = "[1:v]null[back]"
        else:
            shade = COLORS["white" if args.color == "black" else "black"]
            inputs, back = [], f"color={shade}:s={width}x{height}:r={FPS}[back]"
        if args.style == "spectrogram":
            graph = f"[0:a:0]{for_picture(media)}showspectrumpic=s={width}x{height}:legend=0:scale=log,"
        else:
            # The drawing decides where the color shows, so any color works on any background. The color is painted over a
            # copy of the drawing and not made by the color filter, because that never ends, and alphamerge waits for it.
            # Black is 16 in most video, and has to become 0 here.
            red, green, blue = (int(COLORS[args.color][place:place + 2], 16) for place in (2, 4, 6))
            graph = (f"{back};[0:a:0]{f'{for_picture(media)}anull[a]' if still else 'asplit[a][sound]'};{drawing(args.style, width, height)},"
                     f"format=gray,lutyuv=y='clip((val-18)*1.15,0,255)',setsar=1,split[mask][copy];"
                     f"[copy]format=rgba,lutrgb=r={red}:g={green}:b={blue}[paint];"
                     "[paint][mask]alphamerge[lines];[back][lines]overlay=shortest=1:format=auto,")
        with safe_output(target, sources, args.overwrite) as partial:
            if still:
                ffmpeg("-i", media.source, *inputs, "-filter_complex", f"{graph}format=rgb24[v]", "-map", "[v]", "-frames:v", 1,
                       "-q:v", 2, partial)
            else:
                codec, bitrate = audio_codec(target.suffix, 2)
                ffmpeg("-i", media.source, *inputs, "-filter_complex", f"{graph}format=yuv420p[v]", "-map", "[v]", "-map", "[sound]",
                       *h264(), "-c:a", codec, "-b:a", bitrate, "-ac", 2, "-movflags", "+faststart", partial)
    report(target, f", {width}x{height}")
    if not still:
        check_length(target, media.length(media.audio[:1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="styles:\n" + "\n".join(f"  {name:11} {what}" for name, what in STYLES.items()))
    action = parser.add_argument("style", choices=list(STYLES), metavar="style", help="what to draw")
    action.meanings = STYLES  # the web app shows them beside the names
    add_file_arguments(parser)
    parser.add_argument("--color", choices=list(COLORS), default="blue", help="of the lines (default: blue)")
    parser.add_argument("--background", type=Path, metavar="FILE", help="a picture to draw on, such as a cover")
    parser.add_argument("--width", type=number(64, 4096, int), default=1280, metavar="PIXELS", help="default: 1280")
    parser.add_argument("--height", type=number(64, 4096, int), default=720, metavar="PIXELS", help="default: 720")
    run_each(parser.parse_args(), draw, label="-(?:" + "|".join(STYLES) + ")")


if __name__ == "__main__":
    main()
