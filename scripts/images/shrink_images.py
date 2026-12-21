#!/usr/bin/env python3
"""Make pictures smaller for the web or email, and convert between JPEG, PNG and WebP."""
import argparse
import warnings

import image_common  # noqa: F401  (makes the shared helpers importable)
from video_common import VideoError, add_file_arguments, choose_output, number, run_each, safe_output

FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def load(path):
    """Open a picture, turned the way it should be seen. Raise VideoError if that isn't possible."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise VideoError("Pillow is not installed. On Ubuntu: sudo apt install python3-pil") from None
    # Pillow warns above 89 megapixels and refuses above 179. Panoramas can be in between.
    warnings.simplefilter("ignore", Image.DecompressionBombWarning)
    try:
        picture = Image.open(path)
        # Phones save some photos with a second picture inside (MPO). The first one is the photo.
        if picture.format != "MPO" and getattr(picture, "n_frames", 1) > 1:
            raise VideoError("animated pictures are not supported")
        profile = picture.info.get("icc_profile")
        kind = picture.format
        picture.load()
        picture = ImageOps.exif_transpose(picture)
    except Image.DecompressionBombError:
        raise VideoError("this picture is too large to open safely") from None
    except (SyntaxError, ValueError, OSError) as error:  # Pillow uses all of these for damaged files
        if not path.is_file():
            raise VideoError(f"file not found: {path}") from None
        raise VideoError(f"can't read this picture ({error})") from None
    return picture, kind, profile


def prepare(picture, longest, kind):
    """Return the picture at its new size, with colors that the output type can hold."""
    from PIL import Image
    if picture.mode.startswith(("I", "F")):
        raise VideoError("16-bit grayscale pictures are not supported")
    clear = picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info
    scale = min(1, longest / max(picture.size)) if longest else 1
    if clear:
        picture = picture.convert("RGBA")
    elif picture.mode in ("P", "1") and (scale < 1 or kind != "PNG"):
        picture = picture.convert("RGB")  # a limited palette can't be resized smoothly
    elif picture.mode not in ("RGB", "L", "P", "1") and not (picture.mode == "CMYK" and kind == "JPEG"):
        picture = picture.convert("RGB")
    if scale < 1:
        size = [max(1, round(side * scale)) for side in picture.size]
        if clear:
            # Mix colors by how visible they are, or edges get a fringe in the color of what is see-through.
            picture = picture.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
        else:
            picture = picture.resize(size, Image.LANCZOS)
    if clear and kind == "JPEG":
        background = Image.new("RGB", picture.size, "white")  # JPEG has no transparency
        background.paste(picture, mask=picture.getchannel("A"))
        picture = background
    return picture


def kilobytes(path):
    """File size as text, in KB or MB."""
    size = path.stat().st_size
    return f"{size / 1e6:.1f} MB" if size >= 1e6 else f"{max(1, round(size / 1e3))} KB"


def shrink(path, args):
    """Save a smaller copy of one picture."""
    picture, original, profile = load(path)
    extension = "." + args.format if args.format else path.suffix
    if extension.lower() not in FORMATS:
        extension = ".jpg"
    target = choose_output(path, args.output, "-small", extension)
    kind = FORMATS.get(target.suffix.lower())
    if not kind:
        raise VideoError(f"can't write {target.suffix} files; use .jpg, .png or .webp")
    before = picture.size
    old_mode = picture.mode
    picture = prepare(picture, args.max_size, kind)
    options = {"JPEG": {"quality": args.quality, "optimize": True, "progressive": True},
               "WEBP": {"quality": args.quality, "method": 6}, "PNG": {"optimize": True}}[kind]
    # The profile describes the colors, and a CMYK or gray one doesn't fit after converting to RGB.
    if profile and (picture.mode == old_mode or old_mode in ("RGB", "RGBA", "P") and picture.mode in ("RGB", "RGBA")):
        options["icc_profile"] = profile
    # Pillow would copy a PNG's or JPEG's leftovers, such as comments, from here.
    picture.info = {key: value for key, value in picture.info.items() if key == "transparency"}
    with safe_output(target, args.inputs, args.overwrite) as partial:
        try:
            picture.save(str(partial), kind, **options)
        except (ValueError, OSError) as error:  # such as a WebP above 16383 pixels, or a full disk
            raise VideoError(f"can't save this picture as {kind} ({error})") from None
        same_kind = kind == ("JPEG" if original == "MPO" else original)
        if same_kind and picture.size == before and partial.stat().st_size >= path.stat().st_size:
            raise VideoError("already small; nothing saved. Try a lower --quality or --max-size")
    width, height = picture.size
    print(f"{target} ({width}x{height}, {kilobytes(target)}, was {kilobytes(path)})", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--max-size", type=number(0, 65500, int), default=2000, metavar="PIXELS",
                        help="longest side; smaller pictures keep their size, and 0 keeps all sizes (default: 2000)")
    parser.add_argument("--quality", type=number(1, 95, int), default=82,
                        help="for JPEG and WebP; lower is smaller (default: 82)")
    parser.add_argument("--format", choices=["jpg", "png", "webp"], help="convert to this type (default: keep)")
    run_each(parser.parse_args(), shrink, label="-small")


if __name__ == "__main__":
    main()
