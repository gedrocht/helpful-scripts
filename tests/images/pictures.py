"""What the tests for the image scripts share: small photos made byte by byte, so most need no other software."""
import struct
import zlib

try:
    import PIL
except ImportError:
    PIL = None


def exif(orientation=1, taken="2021:03:04 12:00:00", place=True, order="<"):
    """Build an Exif block like a phone's, with a camera name and optionally a date and a position."""
    main = [(0x0110, 2, b"PhoneCam 9000\0"), (0x0112, 3, orientation)]
    camera = [(0x9003, 2, taken.encode() + b"\0")] if taken else [(0xA001, 3, 1)]
    tables = [(0x8769, camera)]
    if place:
        tables.append((0x8825, [(2, 5, struct.pack(order + "6I", 48, 1, 51, 1, 30, 1))]))
    main += [(tag, 4, None) for tag, _ in tables]
    result = bytearray((b"II*\0" if order == "<" else b"MM\0*") + struct.pack(order + "I", 8))

    def add(entries):
        start = len(result)
        result.extend(bytes(2 + 12 * len(entries) + 4))
        struct.pack_into(order + "H", result, start, len(entries))
        for index, (tag, kind, value) in enumerate(entries):
            place = start + 2 + index * 12
            length = len(value) // (8 if kind == 5 else 1) if isinstance(value, bytes) else 1
            struct.pack_into(order + "HHI", result, place, tag, kind, length)
            if isinstance(value, bytes):
                struct.pack_into(order + "I", result, place + 8, len(result))
                result.extend(value + b"\0" * (len(value) % 2))
            elif value is not None:
                struct.pack_into(order + ("H" if kind == 3 else "I"), result, place + 8, value)
        return start

    start = add(main)
    for tag, entries in tables:
        index = [entry[0] for entry in main].index(tag)
        struct.pack_into(order + "I", result, start + 2 + index * 12 + 8, add(entries))
    return bytes(result)


def part(marker, body):
    """Build one part of a JPEG."""
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body


# The skeleton of a JPEG. Its picture data has an FF 00 and a restart marker, which must not be taken for the end.
PICTURE = part(0xDB, b"\0" * 65) + part(0xC0, b"\x08\0\x01\0\x01\x01\x01\x11\0") + part(0xDA, b"\x01\x01\0\0?\0") + \
    b"ab\xff\0cd\xff\xd0ef"


def jpeg(*parts, after=b""):
    """Build a JPEG with extra parts in front of the picture, and data after its end."""
    return b"\xff\xd8" + b"".join(parts) + PICTURE + b"\xff\xd9" + after


def chunk(name, body):
    """Build one chunk of a PNG."""
    return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))


def png(*chunks, after=b""):
    """Build a red PNG of one pixel, with extra chunks."""
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + b"".join(chunks)
            + chunk(b"IDAT", zlib.compress(b"\0\xff\0\0")) + chunk(b"IEND", b"") + after)


def webp(*chunks):
    """Build the skeleton of a WebP from (name, body) pairs."""
    body = b"".join(name + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2) for name, data in chunks)
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body
