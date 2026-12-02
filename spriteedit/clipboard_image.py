"""Windows 系统剪贴板图像读写（PNG + CF_DIB）。

用于让不同 SpriteEdit 实例之间也能复制粘贴帧：写入时同时提供 PNG
（保留 alpha）与 CF_DIB（兼容只认位图的程序），读取时优先 PNG。
"""

from __future__ import annotations

import ctypes
import io
import struct
import time
from ctypes import wintypes

from PIL import Image, ImageGrab

CF_DIB = 8
GMEM_MOVEABLE = 0x0002

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

_user32.OpenClipboard.argtypes = [wintypes.HWND]
_user32.OpenClipboard.restype = wintypes.BOOL
_user32.CloseClipboard.restype = wintypes.BOOL
_user32.EmptyClipboard.restype = wintypes.BOOL
_user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
_user32.SetClipboardData.restype = wintypes.HANDLE
_user32.GetClipboardData.argtypes = [wintypes.UINT]
_user32.GetClipboardData.restype = wintypes.HANDLE
_user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
_user32.RegisterClipboardFormatW.restype = wintypes.UINT

_kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
_kernel32.GlobalAlloc.restype = wintypes.HANDLE
_kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
_kernel32.GlobalLock.restype = ctypes.c_void_p
_kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
_kernel32.GlobalUnlock.restype = wintypes.BOOL
_kernel32.GlobalFree.argtypes = [wintypes.HANDLE]
_kernel32.GlobalFree.restype = wintypes.HANDLE
_kernel32.GlobalSize.argtypes = [wintypes.HANDLE]
_kernel32.GlobalSize.restype = ctypes.c_size_t


def _open_clipboard(retries: int = 10) -> bool:
    for _ in range(retries):
        if _user32.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def write_image(image: Image.Image) -> bool:
    """把图像写入系统剪贴板，成功返回 True。"""
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    width, height = image.size
    if width <= 0 or height <= 0:
        return False

    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    png = buffer.getvalue()

    # CF_DIB：40 字节 BITMAPINFOHEADER + 自底向上的 BGRA
    pixels = image.transpose(Image.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA")
    header = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 32, 0,
                         len(pixels), 0, 0, 0, 0)
    dib = header + pixels

    png_format = _user32.RegisterClipboardFormatW("PNG")
    payloads = [(png_format, png), (CF_DIB, dib)]

    if not _open_clipboard():
        return False
    try:
        _user32.EmptyClipboard()
        ok = False
        for fmt, data in payloads:
            if not fmt:
                continue
            handle = _kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not handle:
                continue
            pointer = _kernel32.GlobalLock(handle)
            if not pointer:
                _kernel32.GlobalFree(handle)
                continue
            ctypes.memmove(pointer, data, len(data))
            _kernel32.GlobalUnlock(handle)
            if _user32.SetClipboardData(fmt, handle):
                ok = True
            else:
                _kernel32.GlobalFree(handle)
        return ok
    finally:
        _user32.CloseClipboard()


def read_image() -> Image.Image | None:
    """读取系统剪贴板中的图像；没有图像时返回 None。"""
    png_format = _user32.RegisterClipboardFormatW("PNG")
    if _open_clipboard():
        try:
            handle = (_user32.GetClipboardData(png_format)
                      if png_format else None)
            if handle:
                size = _kernel32.GlobalSize(handle)
                pointer = _kernel32.GlobalLock(handle)
                if pointer and size:
                    data = ctypes.string_at(pointer, size)
                    _kernel32.GlobalUnlock(handle)
                    try:
                        return Image.open(io.BytesIO(data)).convert("RGBA")
                    except Exception:
                        pass
        finally:
            _user32.CloseClipboard()

    try:
        grabbed = ImageGrab.grabclipboard()
    except Exception:
        return None
    if isinstance(grabbed, Image.Image):
        return grabbed.convert("RGBA")
    return None
