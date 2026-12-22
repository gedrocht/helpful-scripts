"""Shared helpers for the image scripts. Not meant to be run by itself.

Reads the parts that JPEG, PNG and WebP files are made of, and the details that cameras store in photos (Exif).
"""
import struct
import sys
import zlib
from pathlib import Path

# The image scripts save files the same way as the video ones: never over the original, and only when complete.
# sort_photos.py moves files the same way as the file ones.
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / folder) for folder in ("video", "files")]

# Exif tag numbers
ORIENTATION, CAMERA_IFD, GPS_IFD = 0x0112, 0x8769, 0x8825
DATE_TAKEN, DATE_DIGITIZED = 0x9003, 0x9004

PNG_START = b"\x89PNG\r\n\x1a\n"
TIFF_STARTS = (b"II*\0", b"MM\0*")
SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}  # bytes for one value of each Exif type


class DamagedImage(ValueError):
    """The file isn't built the way its type should be."""


def jpeg_parts(data):
    """Yield (marker, start, end) for each part of a JPEG, up to its end marker.

    Picture data belongs to the part before it. Anything after the end marker isn't part of the picture.
    """
    position = 2
    while True:
        start = position
        if data[position:position + 1] != b"\xff":
            raise DamagedImage("this JPEG is damaged")
        while data[position:position + 1] == b"\xff":  # extra FF bytes are allowed as padding
            position += 1
        marker = data[position:position + 1]
        position += 1
        if marker == b"\xd9":
            yield marker[0], start, position
            return
        if len(data) < position + 2:
            raise DamagedImage("this JPEG is cut off")
        position += max(2, struct.unpack(">H", data[position:position + 2])[0])
        if marker == b"\xda":
            # Compressed picture data runs to the next marker. FF 00 and the restart markers D0 to D7 are inside it.
            while True:
                position = data.find(b"\xff", position)
                if position < 0 or position + 1 >= len(data):
                    raise DamagedImage("this JPEG is cut off")
                following = data[position + 1]
                if following == 0xFF:
                    position += 1
                elif following == 0 or 0xD0 <= following <= 0xD7:
                    position += 2
                else:
                    break
        if position > len(data):
            raise DamagedImage("this JPEG is cut off")
        yield marker[0], start, position


def png_parts(data):
    """Yield (name, start, end) for each chunk of a PNG, up to IEND."""
    position = len(PNG_START)
    while True:
        if len(data) < position + 12:
            raise DamagedImage("this PNG is cut off")
        length, name = struct.unpack(">I4s", data[position:position + 8])
        end = position + 12 + length
        if end > len(data):
            raise DamagedImage("this PNG is cut off")
        yield name, position, end
        if name == b"IEND":
            return
        position = end


def webp_parts(data):
    """Yield (name, start, end) for each chunk of a WebP."""
    position = 12
    total = min(len(data), 8 + struct.unpack("<I", data[4:8])[0])
    while position + 8 <= total:
        name, length = struct.unpack("<4sI", data[position:position + 8])
        end = position + 8 + length
        if end > len(data):
            raise DamagedImage("this WebP is cut off")
        yield name, position, end
        position = end + length % 2  # chunks start at even positions


def picture_type(data):
    """Return "jpeg", "png", "webp" or None, judged by the contents and not by the file name."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == PNG_START:
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def find_exif(data):
    """Return the Exif block, starting with its byte order mark, or None. Works on bytes and on mmap."""
    kind = picture_type(data)
    if kind == "jpeg":
        for marker, start, end in jpeg_parts(data):
            if marker == 0xDA:
                return None
            if marker == 0xE1 and data[start + 4:start + 10] == b"Exif\0\0":
                return data[start + 10:end]
    elif kind == "png":
        for name, start, end in png_parts(data):
            if name == b"eXIf":
                return data[start + 8:end - 4]
    elif kind == "webp":
        for name, start, end in webp_parts(data):
            if name == b"EXIF":
                block = data[start + 8:end]
                return block[6:] if block[:6] == b"Exif\0\0" else block
    elif data[:4] in TIFF_STARTS:
        return data[:]  # TIFF, and raw photos built on it
    else:
        # iPhone photos (HEIC) are too complex to take apart here, but this start of the block is distinctive.
        for start in TIFF_STARTS:
            position = data.find(b"Exif\0\0" + start)
            if position >= 0:
                return data[position + 6:position + 6 + (1 << 16)]
    return None


def upright(path):
    """Return the ffmpeg filter that turns a photo the right way up, with a comma after it, or nothing.

    path is a copy. It no longer says that it has to be turned afterwards, because newer versions of ffmpeg would do that
    too, and ffmpeg 9 even passes it on to the result.
    """
    turns = {2: "hflip", 3: "hflip,vflip", 4: "vflip", 5: "transpose=0", 6: "transpose=1", 7: "transpose=3",
             8: "transpose=2"}
    data = Path(path).read_bytes()
    try:
        turn = turns.get(read_tags(find_exif(data)).get(ORIENTATION))
    except DamagedImage:
        turn = None  # ffmpeg decides whether it can be shown
    if not turn:
        return ""
    Path(path).write_bytes(without_turn(data))
    return f"{turn},"


def read_tags(exif, offset=None):
    """Return {tag: value} from an Exif block. Text comes back as str and numbers as int, others as bytes.

    offset is where a nested table starts, such as the value of CAMERA_IFD. Broken entries are left out.
    """
    if not exif or exif[:4] not in TIFF_STARTS or not (offset is None or isinstance(offset, int)):
        return {}
    order = "<" if exif[:2] == b"II" else ">"
    tags = {}
    try:
        if offset is None:
            offset = struct.unpack(order + "I", exif[4:8])[0]
        count = struct.unpack(order + "H", exif[offset:offset + 2])[0]
        for index in range(count):
            entry = exif[offset + 2 + index * 12:offset + 14 + index * 12]
            tag, kind, length = struct.unpack(order + "HHI", entry[:8])
            size = SIZES.get(kind, 1) * length
            place = 8 if size <= 4 else None
            if place is None:
                place = struct.unpack(order + "I", entry[8:])[0]
                raw = exif[place:place + size]
            else:
                raw = entry[8:8 + size]
            if len(raw) < size:
                continue
            if kind == 2:
                tags[tag] = raw.split(b"\0")[0].decode("utf-8", "replace").strip()
            elif kind in (3, 4) and length:
                tags[tag] = struct.unpack(order + ("H" if kind == 3 else "I"), raw[:SIZES[kind]])[0]
            else:
                tags[tag] = raw
    except struct.error:
        pass  # keep what was readable
    return tags


def without_turn(data):
    """Return the bytes of a photo, changed so that it no longer says that it has to be turned."""
    exif = find_exif(data)
    if ORIENTATION not in read_tags(exif):
        return data
    order = "<" if exif[:2] == b"II" else ">"
    entry = struct.unpack(order + "I", exif[4:8])[0] + 2
    while struct.unpack(order + "H", exif[entry:entry + 2])[0] != ORIENTATION:
        entry += 12
    upright = struct.pack(order + "HIHH", 3, 1, 1, 0)
    changed = data.replace(exif, exif[:entry + 2] + upright + exif[entry + 12:], 1)
    if picture_type(data) == "png":
        for name, start, end in png_parts(changed):
            if name == b"eXIf":
                checksum = struct.pack(">I", zlib.crc32(changed[start + 4:end - 4]))
                return changed[:end - 4] + checksum + changed[end:]
    return changed
