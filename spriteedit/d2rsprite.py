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

DXT5/BC3 编解码优先使用 numpy 向量化实现（比逐块纯 Python 快一个数量级），
numpy 仅在真正读写 v61 文件时才导入，不影响常规启动速度。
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
    frame_width_hint: int = 0

    @property
    def frame_width(self) -> int:
        if self.frame_width_hint > 0:
            return self.frame_width_hint
        return max(1, self.total_width // max(1, self.frame_count))


def _u16(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<H", buf, offset)[0]


def _i32(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<i", buf, offset)[0]


def _u32(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<I", buf, offset)[0]


def _numpy():
    """延迟导入 numpy：仅 DXT5 编解码需要，避免拖慢常规启动。"""
    global _NP
    if _NP is None:
        try:
            import numpy
        except ImportError as exc:  # pragma: no cover - 打包环境始终包含 numpy
            raise SpriteError("numpy is required for DXT5 sprites.") from exc
        _NP = numpy
    return _NP


_NP = None


def decode_dxt5(data: bytes, width: int, height: int) -> bytes:
    """Decode a BC3/DXT5 image into top-down RGBA bytes (vectorized)."""
    if width <= 0 or height <= 0:
        return b""
    np = _numpy()

    blocks_w = (width + 3) // 4
    blocks_h = (height + 3) // 4
    need = blocks_w * blocks_h * 16
    if len(data) < need:
        data = data + b"\x00" * (need - len(data))
    blocks = np.frombuffer(data[:need], dtype=np.uint8).reshape(-1, 16)

    out = np.zeros((height, width, 4), dtype=np.uint8)
    # 分块处理，避免超大条带一次性展开占用过多内存
    rows_per_chunk = max(1, 4_000_000 // max(1, blocks_w * 16))
    # RGB565 各通道的 5/6 位扩展到 8 位查表
    lut5 = np.array([(v << 3) | (v >> 2) for v in range(32)], dtype=np.int16)
    lut6 = np.array([(v << 2) | (v >> 4) for v in range(64)], dtype=np.int16)

    for row_start in range(0, blocks_h, rows_per_chunk):
        row_end = min(blocks_h, row_start + rows_per_chunk)
        blk = blocks[row_start * blocks_w:row_end * blocks_w]
        count = blk.shape[0]
        if count == 0:
            continue

        a0 = blk[:, 0].astype(np.int16)
        a1 = blk[:, 1].astype(np.int16)
        mode = a0 > a1
        # 按解码器的整数插值公式构造 8 档 alpha，a0 == a1 时同样落在 a0 上
        alphas = np.empty((count, 8), dtype=np.int16)
        alphas[:, 0] = a0
        alphas[:, 1] = a1
        alphas[:, 2] = np.where(mode, (6 * a0 + a1) // 7, (4 * a0 + a1) // 5)
        alphas[:, 3] = np.where(mode, (5 * a0 + 2 * a1) // 7, (3 * a0 + 2 * a1) // 5)
        alphas[:, 4] = np.where(mode, (4 * a0 + 3 * a1) // 7, (2 * a0 + 3 * a1) // 5)
        alphas[:, 5] = np.where(mode, (3 * a0 + 4 * a1) // 7, (a0 + 4 * a1) // 5)
        alphas[:, 6] = np.where(mode, (2 * a0 + 5 * a1) // 7, np.zeros_like(a0))
        alphas[:, 7] = np.where(mode, (a0 + 6 * a1) // 7, np.full_like(a0, 255))

        low = (blk[:, 2].astype(np.uint32)
               | (blk[:, 3].astype(np.uint32) << 8)
               | (blk[:, 4].astype(np.uint32) << 16))
        high = (blk[:, 5].astype(np.uint32)
                | (blk[:, 6].astype(np.uint32) << 8)
                | (blk[:, 7].astype(np.uint32) << 16))
        alpha_index = np.empty((count, 16), dtype=np.uint8)
        for shift in range(8):
            alpha_index[:, shift] = low & 7
            alpha_index[:, shift + 8] = high & 7
            low >>= 3
            high >>= 3
        alpha = alphas[np.arange(count)[:, None], alpha_index]

        c0 = blk[:, 8].astype(np.uint32) | (blk[:, 9].astype(np.uint32) << 8)
        c1 = blk[:, 10].astype(np.uint32) | (blk[:, 11].astype(np.uint32) << 8)
        r0 = lut5[(c0 >> 11) & 31]
        g0 = lut6[(c0 >> 5) & 63]
        b0 = lut5[c0 & 31]
        r1 = lut5[(c1 >> 11) & 31]
        g1 = lut6[(c1 >> 5) & 63]
        b1 = lut5[c1 & 31]
        color_mode = c0 > c1

        palette = np.empty((count, 4, 3), dtype=np.int16)
        palette[:, 0, 0] = r0
        palette[:, 0, 1] = g0
        palette[:, 0, 2] = b0
        palette[:, 1, 0] = r1
        palette[:, 1, 1] = g1
        palette[:, 1, 2] = b1
        palette[:, 2, 0] = np.where(color_mode, (2 * r0 + r1) // 3, (r0 + r1) // 2)
        palette[:, 2, 1] = np.where(color_mode, (2 * g0 + g1) // 3, (g0 + g1) // 2)
        palette[:, 2, 2] = np.where(color_mode, (2 * b0 + b1) // 3, (b0 + b1) // 2)
        palette[:, 3, 0] = np.where(color_mode, (r0 + 2 * r1) // 3, np.zeros_like(r0))
        palette[:, 3, 1] = np.where(color_mode, (g0 + 2 * g1) // 3, np.zeros_like(g0))
        palette[:, 3, 2] = np.where(color_mode, (b0 + 2 * b1) // 3, np.zeros_like(b0))

        bits = (blk[:, 12].astype(np.uint32)
                | (blk[:, 13].astype(np.uint32) << 8)
                | (blk[:, 14].astype(np.uint32) << 16)
                | (blk[:, 15].astype(np.uint32) << 24))
        color_index = np.empty((count, 16), dtype=np.uint8)
        for shift in range(16):
            color_index[:, shift] = bits & 3
            bits >>= 2
        colors = palette[np.arange(count)[:, None], color_index]

        rgba = np.empty((count, 16, 4), dtype=np.uint8)
        rgba[:, :, :3] = colors
        rgba[:, :, 3] = alpha

        chunk_h = row_end - row_start
        grid = rgba.reshape(chunk_h, blocks_w, 4, 4, 4).transpose(0, 2, 1, 3, 4)
        grid = grid.reshape(chunk_h * 4, blocks_w * 4, 4)

        y0 = row_start * 4
        rows = min(chunk_h * 4, height - y0)
        cols = min(blocks_w * 4, width)
        out[y0:y0 + rows, :cols] = grid[:rows, :cols]

    return out.tobytes()


def encode_bc3(image: Image.Image) -> bytes:
    """Encode an RGBA image as BC3/DXT5 blocks (vectorized, block-wise greedy).

    采用常见的基础编码策略：alpha 取块内最大/最小值作为端点，颜色取亮度
    最高/最低像素作为端点，再逐像素匹配最近颜色。压缩质量足以满足游戏内
    显示与再次编辑。
    """
    np = _numpy()
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    width, height = image.size
    if width <= 0 or height <= 0:
        return b""

    blocks_w = (width + 3) // 4
    blocks_h = (height + 3) // 4
    array = np.asarray(image, dtype=np.uint8)
    if width % 4 or height % 4:
        padded = np.zeros((blocks_h * 4, blocks_w * 4, 4), dtype=np.uint8)
        padded[:height, :width] = array
        array = padded

    blocks = array.reshape(blocks_h, 4, blocks_w, 4, 4).transpose(0, 2, 1, 3, 4)
    blocks = blocks.reshape(-1, 16, 4)
    total = blocks.shape[0]
    result = np.empty((total, 16), dtype=np.uint8)

    pixel_shifts = np.arange(16, dtype=np.uint64) * 3
    color_shifts = np.arange(16, dtype=np.uint64) * 2
    block_step = 4096

    for start in range(0, total, block_step):
        blk = blocks[start:start + block_step]
        count = blk.shape[0]

        alpha_values = blk[:, :, 3].astype(np.int32)
        a0 = alpha_values.max(axis=1)
        a1 = alpha_values.min(axis=1)
        alpha_max = np.stack([
            a0, a1,
            (6 * a0 + a1) // 7,
            (5 * a0 + 2 * a1) // 7,
            (4 * a0 + 3 * a1) // 7,
            (3 * a0 + 4 * a1) // 7,
            (2 * a0 + 5 * a1) // 7,
            (a0 + 6 * a1) // 7,
        ], axis=1)
        alpha_min = np.stack([
            a0, a1,
            (4 * a0 + a1) // 5,
            (3 * a0 + 2 * a1) // 5,
            (2 * a0 + 3 * a1) // 5,
            (a0 + 4 * a1) // 5,
            np.zeros_like(a0),
            np.full_like(a0, 255),
        ], axis=1)
        alphas = np.where((a0 > a1)[:, None], alpha_max, alpha_min)
        alpha_index = np.abs(
            alpha_values[:, :, None] - alphas[:, None, :]).argmin(axis=2)
        alpha_bits = (alpha_index.astype(np.uint64) << pixel_shifts).sum(axis=1)

        rgb = blk[:, :, :3].astype(np.int32)
        luma = 299 * rgb[:, :, 0] + 587 * rgb[:, :, 1] + 114 * rgb[:, :, 2]
        rows = np.arange(count)
        high = rgb[rows, luma.argmax(axis=1)]
        low = rgb[rows, luma.argmin(axis=1)]
        c0 = ((high[:, 0] >> 3) << 11) | ((high[:, 1] >> 2) << 5) | (high[:, 2] >> 3)
        c1 = ((low[:, 0] >> 3) << 11) | ((low[:, 1] >> 2) << 5) | (low[:, 2] >> 3)
        c0 = c0.astype(np.int32)
        c1 = c1.astype(np.int32)

        r0 = (c0 >> 8) & 0xF8
        g0 = (c0 >> 3) & 0xFC
        b0 = (c0 << 3) & 0xF8
        r0 |= r0 >> 5
        g0 |= g0 >> 6
        b0 |= b0 >> 5
        r1 = (c1 >> 8) & 0xF8
        g1 = (c1 >> 3) & 0xFC
        b1 = (c1 << 3) & 0xF8
        r1 |= r1 >> 5
        g1 |= g1 >> 6
        b1 |= b1 >> 5

        palette4 = np.stack([
            np.stack([r0, g0, b0], axis=1),
            np.stack([r1, g1, b1], axis=1),
            np.stack([(2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3], axis=1),
            np.stack([(r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3], axis=1),
        ], axis=1)
        palette3 = np.stack([
            np.stack([r0, g0, b0], axis=1),
            np.stack([r1, g1, b1], axis=1),
            np.stack([(r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2], axis=1),
            np.zeros((count, 3), dtype=np.int32),
        ], axis=1)
        palette = np.where((c0 > c1)[:, None, None], palette4, palette3)
        diff = rgb[:, :, None, :] - palette[:, None, :, :]
        color_index = (diff * diff).sum(axis=3).argmin(axis=2)
        color_bits = ((color_index.astype(np.uint64) << color_shifts).sum(axis=1)
                      & np.uint64(0xFFFFFFFF))

        out = result[start:start + count]
        out[:, 0] = a0.astype(np.uint8)
        out[:, 1] = a1.astype(np.uint8)
        out[:, 2:8] = alpha_bits.astype("<u8").view(np.uint8).reshape(count, 8)[:, :6]
        out[:, 8] = (c0 & 0xFF).astype(np.uint8)
        out[:, 9] = ((c0 >> 8) & 0xFF).astype(np.uint8)
        out[:, 10] = (c1 & 0xFF).astype(np.uint8)
        out[:, 11] = ((c1 >> 8) & 0xFF).astype(np.uint8)
        out[:, 12:16] = color_bits.astype("<u4").view(np.uint8).reshape(count, 4)

    return result.tobytes()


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

    # 帧宽以头部 0x06 字段为准；总宽不整除帧数时允许尾部 padding，
    # 但两者都无法自洽则说明文件已损坏，直接拒绝以免帧边界错位。
    header_frame_width = _u16(data, 6)
    if total_width % frame_count == 0:
        frame_width = total_width // frame_count
    elif 0 < header_frame_width and header_frame_width * frame_count <= total_width:
        frame_width = header_frame_width
    else:
        raise SpriteError(
            "Sprite frame count does not divide total width.")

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

    return image, SpriteInfo(version, total_width, height, frame_count,
                             frame_width)


def build_sprite_bytes(image: Image.Image, frame_count: int = 1,
                       version: int = VERSION_RGBA, progress=None) -> bytes:
    """Serialize an image (horizontal strip) to sprite bytes.

    version 为 31 时写入原始 RGBA，61 时写入 BC3/DXT5 压缩数据。
    progress 为可选回调，接收 0..1 的浮点进度。
    """
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    frame_count = max(1, int(frame_count))
    frame_width = max(1, image.width // frame_count)
    if progress:
        progress(0.05)

    if version == VERSION_DXT5:
        payload = encode_bc3(image)
    else:
        payload = image.tobytes()
    if progress:
        progress(0.8)

    header = bytearray(HEADER_SIZE)
    header[0:4] = MAGIC
    struct.pack_into("<H", header, 4, version)
    struct.pack_into("<H", header, 6, min(frame_width, 0xFFFF))
    struct.pack_into("<i", header, 8, image.width)
    struct.pack_into("<i", header, 12, image.height)
    struct.pack_into("<I", header, 0x14, frame_count)

    return bytes(header) + payload


def write_sprite(path, image: Image.Image, frame_count: int = 1,
                 version: int = VERSION_RGBA, progress=None) -> None:
    data = build_sprite_bytes(
        image, frame_count, version,
        None if progress is None else lambda f: progress(0.05 + 0.8 * f),
    )
    Path(path).write_bytes(data)
    if progress:
        progress(1.0)


def make_lowend(image: Image.Image) -> Image.Image:
    """Half resolution version written next to every saved sprite."""
    width = max(1, image.width // 2)
    height = max(1, image.height // 2)
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    return image.resize((width, height), Image.BICUBIC)


def write_sprite_with_lowend(path, image: Image.Image, frame_count: int = 1,
                             version: int = VERSION_RGBA, progress=None):
    """Write foo.sprite plus foo.lowend.sprite; returns both paths.

    若目标本身就是 .lowend.sprite，只写入该文件，不再生成
    .lowend.lowend.sprite，返回 (path, None)。
    """
    path = Path(path)
    if path.suffix.lower() != ".sprite":
        path = path.with_suffix(".sprite")

    def sub(lo, hi):
        if progress is None:
            return None
        return lambda f: progress(lo + (hi - lo) * f)

    if path.name.lower().endswith(".lowend.sprite"):
        write_sprite(path, image, frame_count, version, progress)
        return path, None
    write_sprite(path, image, frame_count, version, sub(0.0, 0.6))
    lowend = path.with_name(path.stem + ".lowend" + path.suffix)
    low = make_lowend(image)
    if progress:
        progress(0.68)
    write_sprite(lowend, low, frame_count, version, sub(0.7, 1.0))
    return path, lowend
