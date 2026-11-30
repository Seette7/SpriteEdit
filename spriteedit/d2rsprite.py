"""D2R sprite (.sprite) reader / writer.

Format reverse-engineered from D2RModding-SpriteEdit 2.0 (eezstreet):

    offset  size  field
    0x00    4     signature "SpA1"
    0x04    2     version   (31 = raw RGBA, 61 = DXT5/BC3)
    0x06    2     frame width
    0x08    4     total width  (frame width * frame count, horizontal strip)
    0x0C    4     height
    0x10    4     reserved (zero)
    0x14    4     frame count
    0x18    16    reserved (zero)
    0x28    ...   pixel data

Version 31 stores RGBA rows top-down, 4 bytes per pixel.
Version 61 stores a DXT5 compressed image starting at 0x28.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

from PIL import Image

MAGIC = b"SpA1"
HEADER_SIZE = 0x28
VERSION_RGBA = 31
VERSION_DXT5 = 61


class SpriteError(Exception):
    """Raised when a sprite file cannot be parsed."""


@dataclass(frozen=True)
class SpriteInfo:
    version: int
    total_width: int
    height: int
    frame_count: int

    @property
    def frame_width(self) -> int:
        return max(1, self.total_width // max(1, self.frame_count))


def _u16(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<H", buf, offset)[0]


def _i32(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<i", buf, offset)[0]


def _u32(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<I", buf, offset)[0]


def _rgb565(value: int) -> Tuple[int, int, int]:
    r = (value & 0xF800) >> 8
    g = (value & 0x07E0) >> 3
    b = (value & 0x001F) << 3
    r |= r >> 5
    g |= g >> 6
    b |= b >> 5
    return r, g, b


def decode_dxt5(data: bytes, width: int, height: int) -> bytes:
    """Decode a BC3/DXT5 image into top-down RGBA bytes."""
    if width <= 0 or height <= 0:
        return b""

    out = bytearray(width * height * 4)
    blocks_w = (width + 3) // 4
    blocks_h = (height + 3) // 4
    pos = 0
    length = len(data)

    for by in range(blocks_h):
        for bx in range(blocks_w):
            block = data[pos:pos + 16]
            pos += 16
            if len(block) < 16:
                block += b"\x00" * (16 - len(block))

            a0, a1 = block[0], block[1]
            if a0 > a1:
                alphas = (
                    a0, a1,
                    (6 * a0 + a1) // 7,
                    (5 * a0 + 2 * a1) // 7,
                    (4 * a0 + 3 * a1) // 7,
                    (3 * a0 + 4 * a1) // 7,
                    (2 * a0 + 5 * a1) // 7,
                    (a0 + 6 * a1) // 7,
                )
            else:
                alphas = (
                    a0, a1,
                    (4 * a0 + a1) // 5,
                    (3 * a0 + 2 * a1) // 5,
                    (2 * a0 + 3 * a1) // 5,
                    (a0 + 4 * a1) // 5,
                    0,
                    255,
                )

            alpha_bits = int.from_bytes(block[2:8], "little")

            c0 = _u16(block, 8)
            c1 = _u16(block, 10)
            r0, g0, b0 = _rgb565(c0)
            r1, g1, b1 = _rgb565(c1)
            if c0 > c1:
                colors = (
                    (r0, g0, b0),
                    (r1, g1, b1),
                    ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3),
                    ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3),
                )
            else:
                colors = (
                    (r0, g0, b0),
                    (r1, g1, b1),
                    ((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2),
                    (0, 0, 0),
                )

            color_bits = int.from_bytes(block[12:16], "little")

            rgba = bytearray(4 * 16)
            for i in range(16):
                r, g, b = colors[(color_bits >> (2 * i)) & 3]
                a = alphas[(alpha_bits >> (3 * i)) & 7]
                o = i * 4
                rgba[o] = r
                rgba[o + 1] = g
                rgba[o + 2] = b
                rgba[o + 3] = a

            x_start = bx * 4
            y_start = by * 4
            row_bytes = min(4, width - x_start) * 4
            for row in range(4):
                y = y_start + row
                if y >= height:
                    break
                src = row * 16
                dst = (y * width + x_start) * 4
                out[dst:dst + row_bytes] = rgba[src:src + row_bytes]

    if pos > length:  # truncated file, remaining blocks stay transparent black
        pass
    return bytes(out)


def read_sprite(path) -> Tuple[Image.Image, SpriteInfo]:
    """Load a .sprite file and return (RGBA strip image, info)."""
    data = Path(path).read_bytes()
    # 部分第三方工具写出的签名大小写不规范（"SPa1"），数据布局完全一致，一并接受。
    if len(data) < HEADER_SIZE or data[:4] not in (MAGIC, b"SPa1"):
        raise SpriteError("Not a Diablo II Resurrected sprite file.")

    version = _u16(data, 4)
    total_width = _i32(data, 8)
    height = _i32(data, 12)
    frame_count = _u32(data, 0x14) or 1

    if total_width <= 0 or height <= 0:
        raise SpriteError("Sprite has invalid dimensions.")

    if version == VERSION_RGBA:
        need = total_width * height * 4
        raw = data[HEADER_SIZE:HEADER_SIZE + need]
        if len(raw) < need:
            raw += b"\x00" * (need - len(raw))
        image = Image.frombytes("RGBA", (total_width, height), raw)
    elif version == VERSION_DXT5:
        raw = decode_dxt5(data[HEADER_SIZE:], total_width, height)
        image = Image.frombytes("RGBA", (total_width, height), raw)
    else:
        raise SpriteError(
            "Unsupported sprite version {0}. Only 31 (RGBA) and 61 (DXT5) "
            "are supported.".format(version)
        )

    return image, SpriteInfo(version, total_width, height, frame_count)


def build_sprite_bytes(image: Image.Image, frame_count: int = 1) -> bytes:
    """Serialize an image (horizontal strip) to version-31 sprite bytes."""
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    frame_count = max(1, int(frame_count))
    frame_width = max(1, image.width // frame_count)

    header = bytearray(HEADER_SIZE)
    header[0:4] = MAGIC
    struct.pack_into("<H", header, 4, VERSION_RGBA)
    struct.pack_into("<H", header, 6, min(frame_width, 0xFFFF))
    struct.pack_into("<i", header, 8, image.width)
    struct.pack_into("<i", header, 12, image.height)
    struct.pack_into("<I", header, 0x14, frame_count)

    return bytes(header) + image.tobytes()


def write_sprite(path, image: Image.Image, frame_count: int = 1) -> None:
    Path(path).write_bytes(build_sprite_bytes(image, frame_count))


def make_lowend(image: Image.Image) -> Image.Image:
    """Half resolution version written next to every saved sprite."""
    width = max(1, image.width // 2)
    height = max(1, image.height // 2)
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    return image.resize((width, height), Image.BICUBIC)


def write_sprite_with_lowend(path, image: Image.Image, frame_count: int = 1):
    """Write foo.sprite plus foo.lowend.sprite; returns both paths."""
    path = Path(path)
    if path.suffix.lower() != ".sprite":
        path = path.with_suffix(".sprite")
    write_sprite(path, image, frame_count)
    lowend = path.with_name(path.stem + ".lowend" + path.suffix)
    write_sprite(lowend, make_lowend(image), frame_count)
    return path, lowend
