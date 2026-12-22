#!/usr/bin/env python3
"""Make a video from pictures, with music if you like."""
import argparse
import sys
import tempfile
from pathlib import Path

# Photos say in hidden details which way up they are.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "images"))

from image_common import ORIENTATION, DamagedImage, find_exif, read_tags, without_turn
from video_common import (Media, VideoError, add_output_arguments, audio_codec, check_length, choose_output, ffmpeg,
                          h264, note, number, plain_copy, report, require_type, run, safe_output)

SIZES = {"720p": (1280, 720), "1080p": (1920, 1080), "4k": (3840, 2160)}
TURNS = {2: "hflip", 3: "hflip,vflip", 4: "vflip", 5: "transpose=0", 6: "transpose=1", 7: "transpose=3", 8: "transpose=2"}
FPS = 30


def upright(path):
    """Return the filter that turns a photo the right way up, with a comma after it, or nothing.

    path is a copy. It no longer says that it has to be turned afterwards, because newer versions of ffmpeg would do that
    too, and ffmpeg 9 even passes it on to the video.
    """
    data = path.read_bytes()
    try:
        turn = TURNS.get(read_tags(find_exif(data)).get(ORIENTATION))
    except DamagedImage:
        turn = None  # ffmpeg decides whether it can be shown
    if not turn:
        return ""
    path.write_bytes(without_turn(data))
    return f"{turn},"


def slide(path, target, args, folder, width, height):
    """Write one picture as a short video."""
    copy = plain_copy(path, folder)
    frames = round(args.seconds * FPS)
    size = f"{width}:{height}"
    graph = (f"[0:v]{upright(copy)}format=yuv444p,split[back][front];"
             f"[back]scale={size}:force_original_aspect_ratio=increase,crop={size},gblur=sigma={width / 50:.1f},"
             f"eq=brightness=-0.15[soft];[front]scale={size}:force_original_aspect_ratio=decrease[whole];"
             "[soft][whole]overlay=(W-w)/2:(H-h)/2,setsar=1,")
    if args.zoom:
        # Enlarged first, because zoompan moves by whole pixels, which would tremble.
        graph += (f"scale={width * 2}:{height * 2},zoompan=z='1+0.12*on/{frames}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':"
                  f"d={frames}:s={width}x{height}:fps={FPS}")
    else:
        graph += f"loop={frames - 1}:1:0,setpts=N/{FPS}/TB,fps={FPS}"
    if args.fade:
        length = min(args.fade, args.seconds / 2)
        graph += f",fade=t=in:st=0:d={length:.3f},fade=t=out:st={args.seconds - length:.3f}:d={length:.3f}"
    ffmpeg("-i", copy, "-filter_complex", f"{graph},format=yuv420p[v]", "-map", "[v]", "-frames:v", frames,
           "-r", FPS, "-video_track_timescale", 15360, *h264(), target)


def make(args):
    """Turn all the pictures into one video."""
    target = choose_output(args.inputs[0], args.output, "-slideshow", ".mp4")
    require_type(target, ".mp4", ".mov")
    width, height = SIZES[args.size]
    if args.tall:
        width, height = height, width
    music = Media(args.music) if args.music else None
    if music:
        music.need_audio()
    total = round(args.seconds * FPS) / FPS * len(args.inputs)
    with tempfile.TemporaryDirectory() as folder:
        names = []
        # All of them first, so that a wrong one at the end doesn't cost the time for the others.
        for path in args.inputs:
            try:
                if not Media(plain_copy(path, folder)).video:
                    raise VideoError("this isn't a picture")
            except VideoError as error:
                raise VideoError(f"{path}: {error}") from None
        for index, path in enumerate(args.inputs, 1):
            note(f"Picture {index} of {len(args.inputs)}...")
            names.append(f"{index}.mp4")
            try:
                slide(path, Path(folder, names[-1]), args, folder, width, height)
            except VideoError as error:
                raise VideoError(f"{path}: {error}") from None
        # Plain names, so nothing in them has to be escaped.
        listed = Path(folder, "list.txt")
        listed.write_text("".join(f"file {name}\n" for name in names))
        options = ["-map", "0:v", "-c:v", "copy"]
        inputs = ["-f", "concat", "-i", listed]
        if music:
            inputs += ["-stream_loop", -1, "-i", music.source]
            codec, bitrate = audio_codec(".mp4", 2)
            fade = min(3, total / 2)
            options += ["-map", "1:a:0", "-af", f"atrim=duration={total:.3f},afade=t=out:st={total - fade:.3f}:d={fade:.3f}",
                        "-c:a", codec, "-b:a", bitrate, "-ac", 2]
        with safe_output(target, [*args.inputs, *([args.music] if music else [])], args.overwrite) as partial:
            ffmpeg(*inputs, *options, "-movflags", "+faststart", partial)
    report(target, f", {len(args.inputs)} picture(s), {total:.0f} s")
    check_length(target, total)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, metavar="picture", help="pictures, in the order they are shown")
    add_output_arguments(parser)
    parser.add_argument("--seconds", type=number(0.5, 600), default=4, help="how long each picture stays (default: 4)")
    parser.add_argument("--fade", type=number(0, 10), default=0.5, metavar="SECONDS",
                        help="how long a picture takes to appear and to go; 0 turns it off (default: 0.5)")
    parser.add_argument("--zoom", action="store_true", help="move slowly into each picture")
    parser.add_argument("--music", type=Path, metavar="FILE", help="an audio file, repeated until the end")
    parser.add_argument("--size", choices=list(SIZES), default="1080p", help="default: 1080p")
    parser.add_argument("--tall", action="store_true", help="make it taller than wide, for phones")
    args = parser.parse_args()
    run(lambda: make(args))


if __name__ == "__main__":
    main()
