"""Shared helpers for the image scripts that need Pillow. Not meant to be run by itself."""
import image_common  # noqa: F401  (makes the shared helpers importable)
from shrink_images import FORMATS, load
from video_common import VideoError, choose_output, safe_output


def open_picture(path):
    """Return a picture the right way up, as RGB or, if parts are see-through, as RGBA. Raise VideoError if it can't."""
    picture, _, profile = load(path)
    if picture.mode.startswith(("I", "F")):
        raise VideoError("16-bit grayscale pictures are not supported")
    clear = picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info
    # The profile describes the colors, and one for CMYK or gray doesn't fit after converting to RGB.
    fits = picture.mode in ("RGB", "RGBA", "P")
    picture = picture.convert("RGBA" if clear else "RGB")
    picture.info = {"icc_profile": profile} if profile and fits else {}
    return picture


def on_background(picture, color="white"):
    """Return the picture as RGB, with a color behind what is see-through."""
    from PIL import Image
    if picture.mode != "RGBA":
        return picture.convert("RGB")
    background = Image.new("RGB", picture.size, color)
    background.paste(picture, mask=picture.getchannel("A"))
    return background


def save_picture(picture, source, label, args, sources):
    """Save a picture beside its source or where -o says, and print its name. The type follows the name."""
    kind = source.suffix if source.suffix.lower() in FORMATS else ".jpg"
    target = choose_output(source, args.output, label, kind)
    kind = FORMATS.get(target.suffix.lower())
    if not kind:
        raise VideoError(f"can't write {target.suffix} files; use .jpg, .png or .webp")
    if kind == "WEBP" and max(picture.size) > 16383:
        raise VideoError("a WebP can be at most 16383 pixels wide and high; use .jpg or .png")
    options = {"JPEG": {"quality": 92, "subsampling": 0}, "WEBP": {"quality": 90}, "PNG": {}}[kind]
    if picture.info.get("icc_profile"):
        options["icc_profile"] = picture.info["icc_profile"]
    if kind == "JPEG":
        picture = on_background(picture)
    with safe_output(target, sources, args.overwrite) as partial:
        try:
            picture.save(str(partial), kind, **options)
        except (ValueError, OSError) as error:  # such as a full disk
            raise VideoError(f"can't save this picture as {kind} ({error})") from None
    print(f"{target} ({picture.width}x{picture.height})", flush=True)
