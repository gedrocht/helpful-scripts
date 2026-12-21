#!/usr/bin/env python3
"""Remove hidden details from photos, such as where they were taken. The picture itself stays exactly the same."""
import argparse
import struct
import zlib

from image_common import (CAMERA_IFD, DATE_DIGITIZED, DATE_TAKEN, GPS_IFD, ORIENTATION, PNG_START, DamagedImage,
                          find_exif, jpeg_parts, picture_type, png_parts, read_tags, webp_parts)
from video_common import VideoError, add_file_arguments, choose_output, run_each, safe_output

# Only parts known to be needed for the picture are kept, so that nothing unknown slips through.
JPEG_KEEP = {*range(0xC0, 0xD0), *range(0xDA, 0xE0)}
PNG_KEEP = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT", b"pHYs", b"bKGD", b"hIST",
            b"sPLT", b"cICP", b"mDCV", b"cLLI", b"acTL", b"fcTL", b"fdAT"}
WEBP_KEEP = {b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ANIM", b"ANMF", b"ICCP"}
ONLY_ORIENTATION = 26  # bytes in an Exif block with nothing but the orientation
WEBP_HAS_EXIF, WEBP_HAS_XMP = 0x08, 0x04

# What to call the details in an Exif block: (table, tag, name). Table None is the main one.
DETAILS = [(None, 0x010F, "camera"), (None, 0x0110, "camera"), (None, 0x0131, "software"), (None, 0x013B, "author"),
           (None, 0x8298, "copyright"), (None, 0x010E, "description"), (None, 0x9C9C, "description"),
           (CAMERA_IFD, DATE_TAKEN, "date taken"), (CAMERA_IFD, DATE_DIGITIZED, "date taken"),
           (CAMERA_IFD, 0xA430, "owner name"), (CAMERA_IFD, 0xA431, "serial number"),
           (CAMERA_IFD, 0xA435, "serial number"), (CAMERA_IFD, 0x9286, "comment")]


def describe(exif):
    """Return names for the kinds of details in an Exif block. The orientation doesn't count, as it is kept."""
    main = read_tags(exif)
    tables = {None: main, CAMERA_IFD: read_tags(exif, main[CAMERA_IFD]) if CAMERA_IFD in main else {}}
    found = []
    # The table can be there without a position in it. Tags 2 and 4 are the latitude and longitude.
    if GPS_IFD in main and {2, 4} & set(read_tags(exif, main[GPS_IFD])):
        found.append("location")
    found += [name for table, tag, name in DETAILS if tables[table].get(tag)]
    if not found and set(main) - {ORIENTATION}:
        found.append("camera details")
    elif not found and exif and (not main or len(exif) > ONLY_ORIENTATION):
        found.append("other details")  # such as a small preview, which can show what was cropped away
    return found


def orientation_block(exif):
    """Return an Exif block with only the orientation, or None if the photo needs no turning.

    Phones save photos sideways and note how to turn them, so without this many would show on their side.
    """
    turn = read_tags(exif).get(ORIENTATION, 1)
    if turn not in range(2, 9):
        return None
    return b"MM\0*" + struct.pack(">IHHHIHHI", 8, 1, ORIENTATION, 3, 1, turn, 0, 0)


def clean_jpeg(data):
    """Return the JPEG without hidden details, and the names of what was removed."""
    exif = find_exif(data)
    found = describe(exif)
    kept, first = [], []
    end = 0
    for marker, start, end in jpeg_parts(data):
        body = data[start + 4:end]
        if marker == 0xE0 and body[:5] == b"JFIF\0":
            # Keep the header, but not the small preview it can hold.
            first = [b"\xff\xe0\0\x10" + body[:12] + b"\0\0"]
        elif marker == 0xE2 and body[:12] == b"ICC_PROFILE\0" or marker == 0xEE and body[:5] == b"Adobe":
            kept.append(data[start:end])  # both are needed for the right colors
        elif marker in JPEG_KEEP or marker == 0xD9:
            kept.append(data[start:end])
        else:
            if body[:28] == b"http://ns.adobe.com/xap/1.0/":
                found += ["editing details"] + (["location"] if b"GPSL" in body else [])
            elif marker == 0xED:
                found.append("captions")
            elif marker == 0xFE:
                found.append("comment")
            elif marker != 0xE1 or body[:6] != b"Exif\0\0" or body[6:] != exif:
                found.append("other data")  # describe() saw only the first Exif block
    if data[end:].strip(b"\0"):
        found.append("data after the picture")  # such as the video in a motion photo
    turn = orientation_block(exif)
    if turn:
        block = b"Exif\0\0" + turn
        first.append(b"\xff\xe1" + struct.pack(">H", len(block) + 2) + block)
    return b"\xff\xd8" + b"".join(first + kept), found


def clean_png(data):
    """Return the PNG without hidden details, and the names of what was removed."""
    exif = find_exif(data)
    found = describe(exif)
    result = [PNG_START]
    end = 0
    for name, start, end in png_parts(data):
        if name in PNG_KEEP:
            result.append(data[start:end])
        elif name in (b"tEXt", b"zTXt", b"iTXt"):
            found.append("text")
        elif name == b"tIME":
            found.append("date changed")
        elif name != b"eXIf" or data[start + 8:end - 4] != exif:
            found.append("other data")
        turn = orientation_block(exif)
        if name == b"IHDR" and turn:
            block = b"eXIf" + turn
            result.append(struct.pack(">I", len(turn)) + block + struct.pack(">I", zlib.crc32(block)))
    if data[end:].strip(b"\0"):
        found.append("data after the picture")
    return b"".join(result), found


def clean_webp(data):
    """Return the WebP without hidden details, and the names of what was removed."""
    exif = find_exif(data)
    found = describe(exif)
    turn = orientation_block(exif)
    result = b""
    for name, start, end in webp_parts(data):
        if name in WEBP_KEEP:
            part = bytearray(data[start:end])
            if name == b"VP8X":
                # The header lists what the file contains.
                part[8] &= ~(WEBP_HAS_EXIF | WEBP_HAS_XMP)
                part[8] |= WEBP_HAS_EXIF if turn else 0
            result += part + b"\0" * (len(part) % 2)
        elif name == b"XMP ":
            found += ["editing details"] + (["location"] if b"GPSL" in data[start:end] else [])
        elif name != b"EXIF" or not data[start:end].endswith(exif):
            found.append("other data")
    if data[8 + struct.unpack("<I", data[4:8])[0]:].strip(b"\0"):
        found.append("data after the picture")
    if turn:
        result += b"EXIF" + struct.pack("<I", len(turn)) + turn
    return b"RIFF" + struct.pack("<I", len(result) + 4) + b"WEBP" + result, found


# The first of each is used in messages.
ENDINGS = {"jpeg": (".jpg", ".jpeg", ".jpe", ".jfif"), "png": (".png",), "webp": (".webp",)}


def clean(path, args):
    """Save a copy of one photo without hidden details, or only list them with --check."""
    if not path.is_file():
        raise VideoError(f"file not found: {path}")
    data = path.read_bytes()
    kind = picture_type(data)
    cleaner = {"jpeg": clean_jpeg, "png": clean_png, "webp": clean_webp}.get(kind)
    if not cleaner:
        raise VideoError("this is not a JPEG, PNG or WebP picture")
    try:
        result, found = cleaner(data)
    except (DamagedImage, struct.error) as error:
        raise VideoError(str(error)) from None
    details = ", ".join(dict.fromkeys(found))
    if args.check:
        print(f"{path}: {details or 'nothing hidden'}")
        return
    target = choose_output(path, args.output, "-clean", path.suffix)
    # This script can't convert. A wrong ending that the original already has is left as it is.
    if target.suffix.lower() not in (*ENDINGS[kind], path.suffix.lower()):
        raise VideoError(f"the output name must end in {ENDINGS[kind][0]}, like the original's type")
    with safe_output(target, args.inputs, args.overwrite) as partial:
        partial.write_bytes(result)
    print(f"{target}: {'removed ' + details if details else 'nothing hidden to remove'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--check", action="store_true", help="only list what is hidden in each photo")
    args = parser.parse_args()
    # Checking is also the way to see that a result is clean, so don't skip any then.
    run_each(args, clean, label=None if args.check else "-clean")


if __name__ == "__main__":
    main()
