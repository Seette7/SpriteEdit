"""Fluent-styled Windows desktop UI for the D2R sprite editor."""

from __future__ import annotations

import ctypes
import json
import os
import queue
import sys
import tempfile
import threading
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, font as tkfont, ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

import d2rsprite as sp
import i18n

APP_NAME = "SpriteEdit"
APP_TITLE = "SpriteEdit — Sprite Editor"
APP_VERSION = "2.0-py"


class TrLabel(tk.Label):
    """按当前语言自动翻译 text 的标签（含后续 configure 更新）。"""

    def __init__(self, master=None, cnf=None, **kw):
        kw = dict(cnf or {}, **kw)
        if isinstance(kw.get("text"), str):
            kw["text"] = i18n.t(kw["text"])
        super().__init__(master, **kw)

    def configure(self, cnf=None, **kw):
        if isinstance(kw.get("text"), str):
            kw["text"] = i18n.t(kw["text"])
        return super().configure(cnf, **kw)

    config = configure


class TrMenu(tk.Menu):
    """按当前语言翻译菜单项标签。"""

    @staticmethod
    def _tr(kw):
        if isinstance(kw.get("label"), str):
            kw["label"] = i18n.t(kw["label"])
        return kw

    def add_command(self, cnf=None, **kw):
        return super().add_command(cnf or {}, **self._tr(kw))

    def add_cascade(self, cnf=None, **kw):
        return super().add_cascade(cnf or {}, **self._tr(kw))

# 撤销栈上限：每步保存整张位图快照，限制步数避免大图占用过多内存
MAX_UNDO = 30

# 最近文件列表上限
RECENT_LIMIT = 8

# 字号令牌（pt）：按钮正文与提示/状态文案
UI_BODY_PT = 10
UI_HINT_PT = 10
UI_BOLD = False

# ---- 主题令牌：C 暗夜琥珀（默认）/ B 雾白浅色 --------------------------------
THEMES = {
    "amber": {
        "BG": "#111114",
        "SURFACE": "#17171A",
        "SURFACE_HOVER": "#1F1F24",
        "SURFACE_ALT": "#1D1D22",
        "BORDER": "#2A2A30",
        "STROKE": "#26262B",
        "TEXT": "#F5F5F7",
        "TEXT_SECONDARY": "#A8A8B2",
        "TEXT_TERTIARY": "#8C8C96",
        "ACCENT": "#FFA028",
        "ACCENT_HOVER": "#FFB455",
        "ACCENT_PRESS": "#E88E14",
        "ACCENT_TEXT": "#1A1206",
        "PREVIEW_BG": "#0A0A0C",
        "SIDEBAR_BG": "#121215",
        "CHECK_A": (13, 13, 15),
        "CHECK_B": (18, 18, 20),
        "DANGER": "#FF7A8A",
        "SUCCESS": "#6CCB5F",
        "MENU_BG": "#141417",
        "MENU_FG": "#D6D6D8",
        "MENU_HOVER": "#26262B",
        "MENU_BORDER": "#2A2A30",
        "MENU_HINT": "#7C7C82",
        "MENU_DISABLED": "#5C5C62",
        "MENU_DISABLED_HINT": "#4E4E54",
        "STRIP_BG": "#141417",
        "STRIP_BORDER": "#26262B",
        "STRIP_HOVER": "#1F1F24",
        "STRIP_ADD": "#1A1A1E",
        "STRIP_ADD_BORDER": "#3A3A42",
        "STRIP_LINE": "#26262B",
        "STRIP_PLUS": "#E2E2E6",
        "STATUS_BG": "#0D0D10",
        "EMPTY_ICON": "#3A3A42",
        "EMPTY_TITLE": "#F0F0F2",
        "EMPTY_HINT": "#B8B8C2",
        "ROW_SELECTED": "#33240F",
        "ROW_HOVER": "#1A1A1F",
        "LOCK_ACTIVE": "#33230F",
        "LOCK_HOVER": "#402C12",
        "LOCK_PRESS": "#2A1D0B",
        "FOCUS_RING": "#FFFFFF",
        "SIDEBAR_FG": "#E8E8EA",
        "SIDEBAR_HINT": "#9A9AA4",
        "SLIDER_TRACK": "#2E2E34",
        "SLIDER_TRACK_OFF": "#24242A",
        "SLIDER_ACCENT_OFF": "#6E5636",
        "DIR_ICON": "#C98F3F",
        "DIR_ICON_SEL": "#E8B45C",
        "FILE_ICON": "#8A8A94",
        "FILE_ICON_SEL": "#C0C0C8",
        "NAV_FILL": "#1D1D22",
        "NAV_BORDER": "#2A2A30",
        "NAV_HOVER": "#26262B",
        "NAV_HOVER_BORDER": "#3A3A42",
        "NAV_PRESS": "#141419",
        "NAV_PRESS_BORDER": "#2A2A30",
        "NAV_ICON": "#F2F2F2",
        "TROUGH": "#1A1A1F",
        "SB_TROUGH": "#141419",
        "SB_ARROW": "#8A8A92",
        "SB_PRESS": "#33333A",
        "ENTRY_DISABLED_BG": "#1F1F24",
        "ENTRY_DISABLED_FG": "#6E6E76",
        "BTN_BORDER_HOVER": "#3A3A42",
        "BTN_DISABLED_FILL": "#141417",
        "BTN_DISABLED_BORDER": "#26262B",
        "BTN_DISABLED_FG": "#6E6E76",
        "ACCENT_DISABLED_FILL": "#33240F",
        "ACCENT_DISABLED_BORDER": "#3F2C12",
        "ACCENT_DISABLED_FG": "#6E5636",
        "SUBTLE_HOVER": "#1F1F24",
        "SUBTLE_PRESS": "#18181C",
        "SUBTLE_FG": "#EDEDEF",
        "SUBTLE_DISABLED_FG": "#6E6E76",
        "SCROLL_THUMB": "#3F3F3F",
        "SCROLL_THUMB_HOVER": "#5C5C5C",
        "SCROLL_THUMB_PRESS": "#6E6E6E",
        "PILL_FG": "#E8E8EA",
        "PILL_HOVER_BG": "#1F1F24",
        "PILL_HOVER_FG": "#FFFFFF",
        "PILL_PRESS_BG": "#18181C",
        "PILL_DISABLED_FG": "#5F5F5F",
    },
    "light": {
        "BG": "#F3F3F3",
        "SURFACE": "#FFFFFF",
        "SURFACE_HOVER": "#F0F0F0",
        "SURFACE_ALT": "#FFFFFF",
        "BORDER": "#D7D7D7",
        "STROKE": "#E5E5E5",
        "TEXT": "#1A1A1A",
        "TEXT_SECONDARY": "#5F5F5F",
        "TEXT_TERTIARY": "#6E6E6E",
        "ACCENT": "#0F6CBD",
        "ACCENT_HOVER": "#1175D4",
        "ACCENT_PRESS": "#0C5AA0",
        "ACCENT_TEXT": "#FFFFFF",
        "PREVIEW_BG": "#FBFBFB",
        "SIDEBAR_BG": "#F7F7F7",
        "CHECK_A": (250, 250, 250),
        "CHECK_B": (240, 240, 240),
        "DANGER": "#C42B1C",
        "SUCCESS": "#0F7B0F",
        "MENU_BG": "#FFFFFF",
        "MENU_FG": "#1A1A1A",
        "MENU_HOVER": "#EDEDED",
        "MENU_BORDER": "#E5E5E5",
        "MENU_HINT": "#6A6A6A",
        "MENU_DISABLED": "#A8A8A8",
        "MENU_DISABLED_HINT": "#B8B8B8",
        "STRIP_BG": "#F7F7F7",
        "STRIP_BORDER": "#E5E5E5",
        "STRIP_HOVER": "#EFEFEF",
        "STRIP_ADD": "#FFFFFF",
        "STRIP_ADD_BORDER": "#C9C9C9",
        "STRIP_LINE": "#E3E3E3",
        "STRIP_PLUS": "#4A4A4A",
        "STATUS_BG": "#F3F3F3",
        "EMPTY_ICON": "#C4C4C4",
        "EMPTY_TITLE": "#1A1A1A",
        "EMPTY_HINT": "#5F5F5F",
        "ROW_SELECTED": "#E5F1FB",
        "ROW_HOVER": "#EFEFEF",
        "LOCK_ACTIVE": "#DCEBF9",
        "LOCK_HOVER": "#CFE4F7",
        "LOCK_PRESS": "#C4DDF4",
        "FOCUS_RING": "#0F6CBD",
        "SIDEBAR_FG": "#1F1F1F",
        "SIDEBAR_HINT": "#6E6E6E",
        "SLIDER_TRACK": "#D0D0D0",
        "SLIDER_TRACK_OFF": "#E0E0E0",
        "SLIDER_ACCENT_OFF": "#A8C6E4",
        "DIR_ICON": "#B08A2E",
        "DIR_ICON_SEL": "#8A6D00",
        "FILE_ICON": "#8A8A8A",
        "FILE_ICON_SEL": "#5F5F5F",
        "NAV_FILL": "#FFFFFF",
        "NAV_BORDER": "#D7D7D7",
        "NAV_HOVER": "#F2F2F2",
        "NAV_HOVER_BORDER": "#C8C8C8",
        "NAV_PRESS": "#E8E8E8",
        "NAV_PRESS_BORDER": "#D7D7D7",
        "NAV_ICON": "#1A1A1A",
        "TROUGH": "#E0E0E0",
        "SB_TROUGH": "#EDEDED",
        "SB_ARROW": "#6A6A6A",
        "SB_PRESS": "#C8C8C8",
        "ENTRY_DISABLED_BG": "#F0F0F0",
        "ENTRY_DISABLED_FG": "#9A9A9A",
        "BTN_BORDER_HOVER": "#BDBDBD",
        "BTN_DISABLED_FILL": "#F0F0F0",
        "BTN_DISABLED_BORDER": "#E3E3E3",
        "BTN_DISABLED_FG": "#9A9A9A",
        "ACCENT_DISABLED_FILL": "#DCE9F5",
        "ACCENT_DISABLED_BORDER": "#C9DCEE",
        "ACCENT_DISABLED_FG": "#8AA8C4",
        "SUBTLE_HOVER": "#EDEDED",
        "SUBTLE_PRESS": "#E5E5E5",
        "SUBTLE_FG": "#1F1F1F",
        "SUBTLE_DISABLED_FG": "#9A9A9A",
        "SCROLL_THUMB": "#C8C8C8",
        "SCROLL_THUMB_HOVER": "#9A9A9A",
        "SCROLL_THUMB_PRESS": "#7A7A7A",
        "PILL_FG": "#1F1F1F",
        "PILL_HOVER_BG": "#EDEDED",
        "PILL_HOVER_FG": "#1A1A1A",
        "PILL_PRESS_BG": "#E5E5E5",
        "PILL_DISABLED_FG": "#9A9A9A",
    },
}
THEME_LABELS = {"amber": "暗夜琥珀", "light": "雾白浅色"}
THEME_NAME = "amber"

# 主题令牌在当前模块中的镜像（供绘制方法在运行时读取）
_T = THEMES[THEME_NAME]
BG = _T["BG"]
SURFACE = _T["SURFACE"]
SURFACE_HOVER = _T["SURFACE_HOVER"]
SURFACE_ALT = _T["SURFACE_ALT"]
BORDER = _T["BORDER"]
STROKE = _T["STROKE"]
TEXT = _T["TEXT"]
TEXT_SECONDARY = _T["TEXT_SECONDARY"]
TEXT_TERTIARY = _T["TEXT_TERTIARY"]
ACCENT = _T["ACCENT"]
ACCENT_HOVER = _T["ACCENT_HOVER"]
ACCENT_PRESS = _T["ACCENT_PRESS"]
ACCENT_TEXT = _T["ACCENT_TEXT"]
PREVIEW_BG = _T["PREVIEW_BG"]
SIDEBAR_BG = _T["SIDEBAR_BG"]
CHECK_A = _T["CHECK_A"]
CHECK_B = _T["CHECK_B"]
DANGER = _T["DANGER"]
SUCCESS = _T["SUCCESS"]
MENU_BG = _T["MENU_BG"]
MENU_FG = _T["MENU_FG"]
MENU_HOVER = _T["MENU_HOVER"]
MENU_BORDER = _T["MENU_BORDER"]
MENU_HINT = _T["MENU_HINT"]
MENU_DISABLED = _T["MENU_DISABLED"]
MENU_DISABLED_HINT = _T["MENU_DISABLED_HINT"]
STRIP_BG = _T["STRIP_BG"]
STRIP_BORDER = _T["STRIP_BORDER"]
STRIP_HOVER = _T["STRIP_HOVER"]
STRIP_ADD = _T["STRIP_ADD"]
STRIP_ADD_BORDER = _T["STRIP_ADD_BORDER"]
STRIP_LINE = _T["STRIP_LINE"]
STRIP_PLUS = _T["STRIP_PLUS"]
STATUS_BG = _T["STATUS_BG"]
EMPTY_ICON = _T["EMPTY_ICON"]
EMPTY_TITLE = _T["EMPTY_TITLE"]
EMPTY_HINT = _T["EMPTY_HINT"]
ROW_SELECTED = _T["ROW_SELECTED"]
ROW_HOVER = _T["ROW_HOVER"]
LOCK_ACTIVE = _T["LOCK_ACTIVE"]
LOCK_HOVER = _T["LOCK_HOVER"]
LOCK_PRESS = _T["LOCK_PRESS"]
FOCUS_RING = _T["FOCUS_RING"]
SIDEBAR_FG = _T["SIDEBAR_FG"]
SIDEBAR_HINT = _T["SIDEBAR_HINT"]
SLIDER_TRACK = _T["SLIDER_TRACK"]
SLIDER_TRACK_OFF = _T["SLIDER_TRACK_OFF"]
SLIDER_ACCENT_OFF = _T["SLIDER_ACCENT_OFF"]
DIR_ICON = _T["DIR_ICON"]
DIR_ICON_SEL = _T["DIR_ICON_SEL"]
FILE_ICON = _T["FILE_ICON"]
FILE_ICON_SEL = _T["FILE_ICON_SEL"]
NAV_FILL = _T["NAV_FILL"]
NAV_BORDER = _T["NAV_BORDER"]
NAV_HOVER = _T["NAV_HOVER"]
NAV_HOVER_BORDER = _T["NAV_HOVER_BORDER"]
NAV_PRESS = _T["NAV_PRESS"]
NAV_PRESS_BORDER = _T["NAV_PRESS_BORDER"]
NAV_ICON = _T["NAV_ICON"]
TROUGH = _T["TROUGH"]
SB_TROUGH = _T["SB_TROUGH"]
SB_ARROW = _T["SB_ARROW"]
SB_PRESS = _T["SB_PRESS"]
ENTRY_DISABLED_BG = _T["ENTRY_DISABLED_BG"]
ENTRY_DISABLED_FG = _T["ENTRY_DISABLED_FG"]
BTN_BORDER_HOVER = _T["BTN_BORDER_HOVER"]
BTN_DISABLED_FILL = _T["BTN_DISABLED_FILL"]
BTN_DISABLED_BORDER = _T["BTN_DISABLED_BORDER"]
BTN_DISABLED_FG = _T["BTN_DISABLED_FG"]
ACCENT_DISABLED_FILL = _T["ACCENT_DISABLED_FILL"]
ACCENT_DISABLED_BORDER = _T["ACCENT_DISABLED_BORDER"]
ACCENT_DISABLED_FG = _T["ACCENT_DISABLED_FG"]
SUBTLE_HOVER = _T["SUBTLE_HOVER"]
SUBTLE_PRESS = _T["SUBTLE_PRESS"]
SUBTLE_FG = _T["SUBTLE_FG"]
SUBTLE_DISABLED_FG = _T["SUBTLE_DISABLED_FG"]
SCROLL_THUMB = _T["SCROLL_THUMB"]
SCROLL_THUMB_HOVER = _T["SCROLL_THUMB_HOVER"]
SCROLL_THUMB_PRESS = _T["SCROLL_THUMB_PRESS"]
PILL_FG = _T["PILL_FG"]
PILL_HOVER_BG = _T["PILL_HOVER_BG"]
PILL_HOVER_FG = _T["PILL_HOVER_FG"]
PILL_PRESS_BG = _T["PILL_PRESS_BG"]
PILL_DISABLED_FG = _T["PILL_DISABLED_FG"]


def _button_palette() -> dict:
    """按当前主题生成 FluentButton 的三套配色。"""
    return {
        "secondary": dict(
            fill=SURFACE_ALT, hover=SURFACE_HOVER, press=SURFACE,
            border=BORDER, border_hover=BTN_BORDER_HOVER,
            fg=TEXT, disabled_fill=BTN_DISABLED_FILL,
            disabled_border=BTN_DISABLED_BORDER, disabled_fg=BTN_DISABLED_FG,
        ),
        "accent": dict(
            fill=ACCENT, hover=ACCENT_HOVER, press=ACCENT_PRESS,
            border=ACCENT, border_hover=ACCENT_HOVER,
            fg=ACCENT_TEXT, disabled_fill=ACCENT_DISABLED_FILL,
            disabled_border=ACCENT_DISABLED_BORDER,
            disabled_fg=ACCENT_DISABLED_FG,
        ),
        "subtle": dict(
            fill="", hover=SUBTLE_HOVER, press=SUBTLE_PRESS,
            border="", border_hover="",
            fg=SUBTLE_FG, disabled_fill="", disabled_border="",
            disabled_fg=SUBTLE_DISABLED_FG,
        ),
    }


def apply_theme(name: str) -> str:
    """切换全局主题令牌；调用方负责重绘或重建界面。"""
    global THEME_NAME
    if name not in THEMES:
        name = "amber"
    THEME_NAME = name
    globals().update(THEMES[name])
    palette = _button_palette()
    try:
        FluentButton._PALETTE = palette  # type: ignore[name-defined]
    except NameError:
        pass
    return name

IMAGE_TYPES = [
    ("图像文件", "*.png;*.bmp;*.gif;*.jpg;*.jpeg;*.tif;*.tiff"),
    ("PNG", "*.png"),
    ("BMP", "*.bmp"),
    ("GIF", "*.gif"),
    ("JPEG", "*.jpg;*.jpeg"),
    ("TIFF", "*.tif;*.tiff"),
    ("所有文件", "*.*"),
]
SPRITE_TYPES = [("精灵文件", "*.sprite"), ("所有文件", "*.*")]


def _tr_types(types):
    """文件对话框的类型名随当前语言翻译。"""
    return [(i18n.t(name), pattern) for name, pattern in types]
EXPORT_TYPES = [
    ("PNG", "*.png"),
    ("BMP", "*.bmp"),
    ("GIF", "*.gif"),
    ("JPEG", "*.jpg"),
    ("TIFF", "*.tif"),
]
IMAGE_EXTENSIONS = {".png", ".bmp", ".gif", ".jpg", ".jpeg", ".tif", ".tiff"}


def _is_supported_file(name: str) -> bool:
    extension = os.path.splitext(name)[1].lower()
    return extension == ".sprite" or extension in IMAGE_EXTENSIONS


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _pick_font(root: tk.Misc, candidates) -> str:
    families = set(tkfont.families(root))
    for name in candidates:
        if name in families:
            return name
    return "Segoe UI"


# 各语言优先使用的系统字体，保证本地字形完整
_LANG_FONTS = {
    "zh": ["Microsoft YaHei UI", "微软雅黑"],
    "zh-TW": ["Microsoft JhengHei UI", "Microsoft JhengHei"],
    "ja": ["Yu Gothic UI", "Meiryo UI", "MS UI Gothic"],
    "ko": ["Malgun Gothic"],
}


def _apply_window_style(window: tk.Misc, *, dark_title: bool = False) -> None:
    """应用 DWM 窗口样式：圆角与 Win11 深色标题栏，失败时静默忽略。"""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
        user32.GetAncestor.restype = ctypes.c_void_p
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        hwnd = user32.GetAncestor(window.winfo_id(), 2)
        if not hwnd:
            return
        round_pref = ctypes.c_int(2)  # DWMWCP_ROUND
        dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 33,
                                     ctypes.byref(round_pref),
                                     ctypes.sizeof(round_pref))
        build = sys.getwindowsversion().build
        if build >= 22000:
            enabled = ctypes.c_int(1 if dark_title else 0)
            dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 20,
                                         ctypes.byref(enabled),
                                         ctypes.sizeof(enabled))
    except Exception:
        pass


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
                radius: float, **kwargs):
    """在 Canvas 上绘制圆角矩形（平滑多边形近似）。"""
    r = max(0.0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1,
        x2, y1, x2, y1 + r, x2, y1 + r, x2, y2 - r,
        x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
        x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r,
        x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=16, **kwargs)


_ARROW_CACHE: dict = {}


def _arrow_photo(fill: str, fg: str, width: int = 7, height: int = 4):
    """生成 Windows 经典样式的实心下三角位图（与底色预混合）。

    逐行按中心对称填充并保留硬边：宽度为奇数，每一行比上一行窄 2px，
    末行只剩尖端 1px，放大后是整齐的阶梯而非模糊边缘。
    """
    key = (fill, fg, width, height)
    photo = _ARROW_CACHE.get(key)
    if photo is not None:
        return photo
    width = max(3, width | 1)
    height = max(2, height)
    image = Image.new("RGB", (width, height), fill or BG)
    draw = ImageDraw.Draw(image)
    cx = (width - 1) // 2
    for y in range(height):
        half = round(cx * (height - 1 - y) / (height - 1))
        draw.line([(cx - half, y), (cx + half, y)], fill=fg)
    photo = ImageTk.PhotoImage(image)
    _ARROW_CACHE[key] = photo
    return photo


def _ellipsize(text: str, font: tkfont.Font, width: int) -> str:
    if width <= 0:
        return ""
    if font.measure(text) <= width:
        return text
    if font.measure("…") > width:
        return ""
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if font.measure(text[:mid] + "…") <= width:
            low = mid
        else:
            high = mid - 1
    return text[:low] + "…"



def _path_parts(path: str) -> list[str]:
    """把目录拆成面包屑片段：D:\\a\\b -> ['D:', 'a', 'b']。"""
    parts = Path(path).parts
    if not parts:
        return []
    first = parts[0]
    if len(first) == 3 and first[1] == ":" and first[2] in "\\/":
        first = first[:2]
    else:
        first = first.rstrip("\\/")
    return [first, *parts[1:]] if first else list(parts[1:])


def _fit_breadcrumb(parts: list[str], font, limit: int, file_at_end: bool = False) -> str:
    """反斜杠路径：目录以 \\ 结尾；有打开文件时以文件名结尾，超长时保留文件名。"""
    separator = "\\"
    full = separator.join(parts) + ("" if file_at_end else separator)
    if font.measure(full) <= limit:
        return full
    if file_at_end and len(parts) > 1:
        name = parts[-1]
        head = [parts[0]]
        for part in parts[1:-1]:
            candidate = [*head, part]
            if font.measure(separator.join(candidate) + separator + "…" + separator + name) > limit:
                break
            head = candidate
        text = separator.join(head) + separator + "…" + separator + name
        if font.measure(text) <= limit:
            return text
        prefix = parts[0] + separator + "…" + separator
        while name and font.measure(prefix + name + "…") > limit:
            name = name[:-1]
        return prefix + name + "…"
    head = [parts[0]]
    for part in parts[1:]:
        candidate = [*head, part]
        if font.measure(separator.join(candidate) + separator + "…") > limit:
            break
        head = candidate
    text = separator.join(head) + separator + "…"
    if font.measure(text) <= limit:
        return text
    first = parts[0]
    while first and font.measure(first + "…") > limit:
        first = first[:-1]
    return first + "…"


def _make_checkerboard(width: int, height: int, tile: int = 12) -> Image.Image:
    row_even = bytearray()
    row_odd = bytearray()
    for x in range(width):
        first = CHECK_A if (x // tile) % 2 == 0 else CHECK_B
        second = CHECK_B if first == CHECK_A else CHECK_A
        row_even += bytes(first)
        row_odd += bytes(second)
    row_even = bytes(row_even)
    row_odd = bytes(row_odd)
    data = bytearray()
    for y in range(height):
        data += row_even if (y // tile) % 2 == 0 else row_odd
    return Image.frombytes("RGB", (width, height), bytes(data))


def _apply_hsv(image: Image.Image, hue: float, saturation: float, value: float) -> Image.Image:
    """hue in [-0.5, 0.5], saturation in [0, 2], value in [-1, 1]."""
    base = image if image.mode == "RGBA" else image.convert("RGBA")
    hsv = base.convert("RGB").convert("HSV")
    h, s, v = hsv.split()
    dh = int(round(hue * 256))
    h = h.point([(i + dh) & 0xFF for i in range(256)])
    s = s.point([min(255, max(0, int(i * saturation))) for i in range(256)])
    dv = int(round(value * 255))
    v = v.point([min(255, max(0, i + dv)) for i in range(256)])
    out = Image.merge("HSV", (h, s, v)).convert("RGB")
    out.putalpha(base.getchannel("A"))
    return out


def _save_image(image: Image.Image, path: str) -> None:
    ext = Path(path).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        image.convert("RGB").save(path, quality=95)
    elif ext == ".gif":
        image.convert("RGBA").save(path)
    elif ext == ".bmp":
        image.convert("RGBA").save(path)
    else:
        image.save(path)


class FlatSlider(tk.Canvas):
    """Fluent-style slider: accent filled track with a round thumb."""

    def __init__(self, master, variable, from_=0.0, to=100.0, command=None,
                 width=160, height=24, bg=None):
        bg = BG if bg is None else bg
        super().__init__(master, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0)
        self.variable = variable
        self.from_ = float(from_)
        self.to = float(to)
        self.command = command
        self.enabled = True
        self._dragging = False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.variable.trace_add("write", lambda *a: self._draw())
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self._draw()

    def _value(self) -> float:
        try:
            return float(self.variable.get())
        except (tk.TclError, ValueError):
            return self.from_

    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width() or int(self["width"])
        height = self.winfo_height() or int(self["height"])
        if width <= 2:
            return
        cy = height / 2
        pad = 9
        x0, x1 = pad, width - pad
        span = self.to - self.from_ or 1.0
        ratio = _clamp((self._value() - self.from_) / span, 0.0, 1.0)
        xh = x0 + (x1 - x0) * ratio
        track = SLIDER_TRACK if self.enabled else SLIDER_TRACK_OFF
        accent = ACCENT if self.enabled else SLIDER_ACCENT_OFF
        self.create_line(x0, cy, x1, cy, fill=track, width=4, capstyle="round")
        if xh > x0 + 0.5:
            self.create_line(x0, cy, xh, cy, fill=accent, width=4, capstyle="round")
        self.create_oval(xh - 8, cy - 8, xh + 8, cy + 8, fill=accent, outline="")
        self.create_oval(xh - 3, cy - 3, xh + 3, cy + 3, fill=self.cget("bg"), outline="")

    def _on_press(self, event) -> None:
        if not self.enabled:
            return
        self._dragging = True
        self._set_from_x(event.x)

    def _on_drag(self, event) -> None:
        if self._dragging and self.enabled:
            self._set_from_x(event.x)

    def _on_release(self, event) -> None:
        self._dragging = False

    def _set_from_x(self, x: int) -> None:
        width = self.winfo_width() or int(self["width"])
        pad = 9
        ratio = _clamp((x - pad) / max(1, width - 2 * pad), 0.0, 1.0)
        value = self.from_ + (self.to - self.from_) * ratio
        self.variable.set(value)
        if self.command is not None:
            self.command(value)


class PillButton(tk.Canvas):
    """无边框的 Win11 轻量按钮：悬停/按下时显示圆角底色。"""

    def __init__(self, master, text: str, command=None, *, icon=None, icon_font=None,
                 font=None, bg=None, fg=None, hover_bg=None,
                 hover_fg=None, press_bg=None, disabled_fg=None,
                 pad_x=10, gap=7, height=28, radius=4, stretch=False,
                 anchor="center"):
        bg = SIDEBAR_BG if bg is None else bg
        fg = PILL_FG if fg is None else fg
        hover_bg = PILL_HOVER_BG if hover_bg is None else hover_bg
        hover_fg = PILL_HOVER_FG if hover_fg is None else hover_fg
        press_bg = PILL_PRESS_BG if press_bg is None else press_bg
        disabled_fg = PILL_DISABLED_FG if disabled_fg is None else disabled_fg
        self._font = tkfont.Font(font=font or ("Segoe UI", 10))
        self._icon_font = tkfont.Font(font=icon_font) if icon_font else None
        self.text = i18n.t(text)
        self.icon = icon if icon and self._icon_font else None
        self.command = command
        self.fg = fg
        self.hover_bg = hover_bg
        self.hover_fg = hover_fg
        self.press_bg = press_bg
        self.disabled_fg = disabled_fg
        self.pad_x = pad_x
        self.gap = gap
        self.radius = radius
        self.stretch = stretch
        self.align = anchor
        self._enabled = True
        self._hover = False
        self._pressed = False
        text_w = self._font.measure(self.text)
        icon_w = self._icon_font.measure(self.icon) + gap if self.icon else 0
        width = 1 if stretch else pad_x * 2 + icon_w + text_w
        super().__init__(master, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, takefocus=False,
                         cursor="hand2")
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def _on_enter(self, _event) -> None:
        if self._enabled:
            self._hover = True
            self._draw()

    def _on_leave(self, _event) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, _event) -> None:
        if self._enabled:
            self._pressed = True
            self._draw()

    def _on_release(self, event) -> None:
        pressed = self._pressed
        self._pressed = False
        if pressed and self._enabled:
            inside = (0 <= event.x <= self.winfo_width()
                      and 0 <= event.y <= self.winfo_height())
            if inside and self.command is not None:
                self.command()
        try:
            if self.winfo_exists():
                self._draw()
        except tk.TclError:
            pass

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        if not enabled:
            self._hover = False
            self._pressed = False
        self._draw()

    def is_enabled(self) -> bool:
        return self._enabled

    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width() or int(self["width"])
        height = int(self["height"])
        if width <= 2:
            return
        if self._enabled and self._pressed:
            _round_rect(self, 1, 1, width - 1, height - 1, self.radius,
                        fill=self.press_bg, outline="")
        elif self._enabled and self._hover:
            _round_rect(self, 1, 1, width - 1, height - 1, self.radius,
                        fill=self.hover_bg, outline="")
        color = self.fg
        if not self._enabled:
            color = self.disabled_fg
        elif self._hover:
            color = self.hover_fg
        cy = height / 2
        icon_w = self._icon_font.measure(self.icon) + self.gap if self.icon else 0
        if self.align == "w":
            x = self.pad_x
        else:
            x = (width - self._font.measure(self.text) - icon_w) / 2
        if self.icon:
            self.create_text(x, cy, text=self.icon, anchor="w", fill=color,
                             font=self._icon_font)
            x += icon_w
        self.create_text(x, cy, text=self.text, anchor="w", fill=color,
                         font=self._font)


class FluentButton(tk.Canvas):
    """Windows 11 Fluent 风格按钮：自绘圆角、描边与完整交互状态。

    variant:
        secondary - 常规按钮（浅色填充 + 细描边）
        accent    - 主操作按钮（强调色填充）
        subtle    - 工具栏/画布上的轻量按钮（无填充，仅悬停时出现底色）
    """

    _PALETTE = _button_palette()

    ARROW_GAP = 6   # 文字与箭头的间距
    TRI_W = 7       # 箭头宽度（奇数，尖端落在中心像素）
    TRI_H = 4       # 箭头高度
    ARROW_ZONE = 22  # 右侧箭头点击区宽度

    def __init__(self, master, text: str = "", command=None, *, icon=None,
                 icon_font=None, font=None, variant="secondary", height=32,
                 radius=4, pad_x=12, gap=8, min_width=0, bg=None,
                 anchor="center", stretch=False, takefocus=True,
                 dropdown=None):
        self._font = tkfont.Font(font=font or ("Segoe UI", 10))
        self._icon_font = tkfont.Font(font=icon_font) if icon_font else None
        self.text = i18n.t(text)
        self.icon = icon if icon and self._icon_font else None
        self.command = command
        self.dropdown = dropdown
        self._press_dropdown = False
        self.variant = variant if variant in self._PALETTE else "secondary"
        self._style = self._PALETTE[self.variant]
        self.radius = radius
        self.pad_x = pad_x
        self.gap = gap
        self.min_width = min_width
        self.anchor = anchor
        self.stretch = stretch
        self._enabled = True
        self._active = False
        self._hover = False
        self._pressed = False
        self._focused = False
        self._suppress_focus_ring = False
        if bg is None:
            try:
                bg = master.cget("bg")
            except tk.TclError:
                bg = BG
        self._bg = bg
        try:
            # tk scaling 为每磅像素数，96 DPI 时为 4/3；换算成相对 100% 的缩放
            self._scale = float(master.tk.call("tk", "scaling")) * 0.75
        except tk.TclError:
            self._scale = 1.0
        width = 1 if stretch else self._natural_width()
        super().__init__(master, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=1 if takefocus else 0)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<KeyPress-space>", self._on_key)
        self.bind("<KeyPress-Return>", self._on_key)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    # -- 尺寸 ---------------------------------------------------------------
    def _icon_box(self) -> int:
        """图标占位宽度：仅在有文字时才计图标与文字的间距。"""
        if not self.icon:
            return 0
        return self._icon_font.measure(self.icon) + (self.gap if self.text else 0)

    def _arrow_slot(self) -> int:
        """下箭头占位宽度（随 DPI 缩放，保持奇数以便尖端居中）。"""
        return max(3, round(self.TRI_W * self._scale)) | 1

    def _natural_width(self) -> int:
        width = self.pad_x * 2 + self._icon_box() + self._font.measure(self.text)
        if self.dropdown is not None:
            width += round(self.ARROW_GAP * self._scale) + self._arrow_slot()
        return max(self.min_width, width)

    def _split_x(self, width: int) -> int:
        """拆分按钮右侧箭头点击区的左边界。"""
        if self.dropdown is None:
            return width
        return width - round(self.ARROW_ZONE * self._scale)

    def set_text(self, text: str) -> None:
        text = i18n.t(text)
        if text != self.text:
            self.text = text
            if not self.stretch:
                self.configure(width=self._natural_width())
            self._draw()

    # -- 状态 ---------------------------------------------------------------
    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        if not enabled:
            self._hover = False
            self._pressed = False
        self._draw()

    def is_enabled(self) -> bool:
        return self._enabled

    def set_icon(self, icon: str) -> None:
        if icon != self.icon:
            self.icon = icon
            if not self.stretch:
                self.configure(width=self._natural_width())
            self._draw()

    def set_active(self, active: bool) -> None:
        """切换按钮的激活态（用于锁定/解锁等开关按钮）。"""
        if active != self._active:
            self._active = active
            self._draw()

    def _on_enter(self, _event) -> None:
        if self._enabled:
            self._hover = True
            self._draw()

    def _on_leave(self, _event) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, event) -> None:
        if not self._enabled:
            return
        self._pressed = True
        self._press_dropdown = event.x >= self._split_x(self.winfo_width())
        # 鼠标点击聚焦不绘制白色焦点框，避免外框观感与相邻按钮不一致；
        # 键盘 Tab 聚焦时仍显示焦点框。
        self._suppress_focus_ring = True
        self.focus_set()
        self._focused = False
        self._draw()

    def _on_release(self, event) -> None:
        pressed = self._pressed
        arrow = self._press_dropdown
        self._pressed = False
        self._press_dropdown = False
        if pressed and self._enabled:
            inside = (0 <= event.x <= self.winfo_width()
                      and 0 <= event.y <= self.winfo_height())
            in_arrow = event.x >= self._split_x(self.winfo_width())
            if inside and in_arrow == arrow:
                if arrow and self.dropdown is not None:
                    self.dropdown()
                elif not arrow and self.command is not None:
                    self.command()
        try:
            if self.winfo_exists():
                self._draw()
        except tk.TclError:
            pass

    def _on_key(self, _event):
        if self._enabled and self.command is not None:
            self.command()
        return "break"

    def _on_focus_in(self, _event) -> None:
        self._focused = True
        if self._suppress_focus_ring:
            self._suppress_focus_ring = False
            self._focused = False
        self._draw()

    def _on_focus_out(self, _event) -> None:
        self._focused = False
        self._suppress_focus_ring = False
        self._draw()

    # -- 绘制 ---------------------------------------------------------------
    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width() or int(self["width"])
        height = int(self["height"])
        if width <= 2:
            return
        style = self._style
        if not self._enabled:
            fill = style["disabled_fill"]
            border = style["disabled_border"]
            fg = style["disabled_fg"]
        elif self._pressed:
            fill = style["press"]
            border = style["border_hover"] if self._hover else style["border"]
            fg = style["fg"]
        elif self._hover:
            fill = style["hover"]
            border = style["border_hover"]
            fg = style["fg"]
        else:
            fill = style["fill"]
            border = style["border"]
            fg = style["fg"]
        if self._active and self._enabled:
            fill = LOCK_ACTIVE
            border = ""
            fg = ACCENT
            if self._hover:
                fill = LOCK_HOVER
            if self._pressed:
                fill = LOCK_PRESS
        if fill or border:
            _round_rect(self, 1, 1, width - 1, height - 1, self.radius,
                        fill=fill or "", outline=border or "", width=1)
        if self._focused and self._enabled:
            inset = 2
            _round_rect(self, inset, inset, width - inset, height - inset,
                        max(2, self.radius - 1), fill="", outline=FOCUS_RING, width=1)
        cy = height / 2
        icon_w = self._icon_box()
        tri_w = self._arrow_slot() if self.dropdown is not None else 0
        tri_h = round(self.TRI_H * self._scale) if self.dropdown is not None else 0
        gap = round(self.ARROW_GAP * self._scale) if self.dropdown is not None else 0
        total = icon_w + (self._font.measure(self.text) if self.text else 0) + gap + tri_w
        x = self.pad_x if self.anchor == "w" else (width - total) / 2
        if self.icon:
            self.create_text(x, cy, text=self.icon, anchor="w", fill=fg,
                             font=self._icon_font)
            x += icon_w
        if self.text:
            text_id = self.create_text(x, cy, text=self.text, anchor="w", fill=fg,
                                       font=self._font)
            x += self._font.measure(self.text)
        if self.dropdown is not None:
            # 实心像素三角：与参考图一致，DPI 变化时整体缩放但保持硬边阶梯
            tx = round(x + gap)
            center_y = round(cy)
            if self.text:
                _, top_y, _, bottom_y = self.bbox(text_id)
                center_y = round((top_y + bottom_y) / 2) + 1
            photo = _arrow_photo(fill or self._bg, fg, tri_w, tri_h)
            self.create_image(tx + tri_w // 2, center_y, image=photo)


class FluentScrollbar(tk.Canvas):
    """Win11 风格细滚动条：无箭头、按需显示、支持拖拽。"""

    WIDTH = 8

    def __init__(self, master, command, *, bg=None):
        bg = SIDEBAR_BG if bg is None else bg
        super().__init__(master, width=self.WIDTH, bg=bg,
                         highlightthickness=0, bd=0, takefocus=False)
        self.command = command
        self._first = 0.0
        self._last = 1.0
        self._hover = False
        self._pressed = False
        self._drag_offset = 0.0
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<MouseWheel>", self._on_wheel)
        self._draw()

    def set(self, first, last) -> None:
        self._first = float(first)
        self._last = float(last)
        self._draw()

    def _visible(self) -> bool:
        return self._last - self._first < 0.999

    def _geometry(self):
        height = self.winfo_height() or int(self["height"])
        track = max(1.0, height - 4.0)
        span = _clamp(self._last - self._first, 0.0, 1.0)
        thumb = min(track, max(24.0, track * span))
        top = 2.0 + _clamp(self._first, 0.0, 1.0) * track
        top = min(top, 2.0 + track - thumb)
        return track, thumb, max(2.0, top)

    def _draw(self) -> None:
        self.delete("all")
        if not self._visible():
            return
        _track, thumb, top = self._geometry()
        width = 6 if (self._hover or self._pressed) else 5
        if self._pressed:
            color = SCROLL_THUMB_PRESS
        elif self._hover:
            color = SCROLL_THUMB_HOVER
        else:
            color = SCROLL_THUMB
        x0 = (self.WIDTH - width) / 2
        _round_rect(self, x0, top, x0 + width, top + thumb, width / 2,
                    fill=color, outline="")

    def _on_enter(self, _event) -> None:
        self._hover = True
        self._draw()

    def _on_leave(self, _event) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _ratio_at(self, y: float) -> float:
        track, thumb, _top = self._geometry()
        usable = max(1.0, track - thumb)
        return _clamp((y - 2.0 - self._drag_offset) / usable, 0.0, 1.0)

    def _on_press(self, event) -> None:
        if not self._visible():
            return
        _track, thumb, top = self._geometry()
        if top <= event.y <= top + thumb:
            self._drag_offset = event.y - top
        else:
            self._drag_offset = thumb / 2
            self._scroll_to(self._ratio_at(event.y))
        self._pressed = True
        self._draw()

    def _on_drag(self, event) -> None:
        if self._pressed and self._visible():
            self._scroll_to(self._ratio_at(event.y))

    def _on_release(self, _event) -> None:
        self._pressed = False
        self._draw()

    def _scroll_to(self, ratio: float) -> None:
        span = max(0.001, self._last - self._first)
        self.command("moveto", str(_clamp(ratio, 0.0, 1.0) * (1.0 - span)))

    def _on_wheel(self, event) -> None:
        self.command("scroll", -1 if event.delta > 0 else 1, "units")


class MenuPopup(tk.Toplevel):
    """浅色下拉菜单：自绘以支持在菜单栏之间悬停切换。"""

    ROW_H = 28
    PAD_X = 14
    SEP_H = 9

    def __init__(self, app, menu: tk.Menu):
        super().__init__(app.root)
        self.withdraw()
        self.overrideredirect(True)
        self.configure(bg=MENU_BORDER)
        self.app = app
        self.menu = menu
        self._font = tkfont.Font(root=app.root, font=(app.menu_font, 11))

        body = tk.Frame(self, bg=MENU_BG)
        body.pack(fill="both", expand=True, padx=1, pady=1)

        self._submenu: MenuPopup | None = None
        self._submenu_index: int | None = None

        entries: list = []
        last = menu.index("end")
        for index in range((last + 1) if last is not None else 0):
            kind = menu.type(index)
            if kind == "separator":
                entries.append(None)
            else:
                entries.append((
                    menu.entrycget(index, "label"),
                    menu.entrycget(index, "accelerator"),
                    menu.entrycget(index, "state"),
                    index,
                    kind,
                ))

        labels = [entry[0] for entry in entries if entry]
        accs = [entry[1] for entry in entries if entry and entry[1]]
        label_w = max((self._font.measure(text) for text in labels), default=0)
        acc_w = max((self._font.measure(text) for text in accs), default=0)
        self._width = self.PAD_X * 2 + label_w + (24 + acc_w if acc_w else 0)
        self._height = 2 + sum(self.SEP_H if entry is None else self.ROW_H
                               for entry in entries)

        for entry in entries:
            if entry is None:
                holder = tk.Frame(body, bg=MENU_BG, height=self.SEP_H)
                holder.pack(fill="x")
                holder.pack_propagate(False)
                tk.Frame(holder, bg=MENU_BORDER, height=1).place(
                    x=self.PAD_X, y=self.SEP_H // 2,
                    relwidth=1.0, width=-(self.PAD_X * 2), height=1)
                continue
            text, accelerator, state, index, kind = entry
            enabled = state != "disabled"
            has_sub = kind == "cascade"
            if has_sub:
                text += "  ›"
            row = tk.Frame(body, bg=MENU_BG, height=self.ROW_H)
            row.pack(fill="x")
            row.pack_propagate(False)
            label = TrLabel(
                row, text=text, bg=MENU_BG,
                fg=MENU_FG if enabled else MENU_DISABLED,
                font=(self.app.menu_font, 11), anchor="w",
            )
            label.place(x=self.PAD_X, rely=0.45, anchor="w")
            widgets = [row, label]
            if accelerator:
                acc = TrLabel(
                    row, text=accelerator, bg=MENU_BG,
                    fg=MENU_HINT if enabled else MENU_DISABLED_HINT,
                    font=(self.app.menu_font, 11), anchor="e",
                )
                acc.place(relx=1.0, x=-self.PAD_X, rely=0.45, anchor="e")
                widgets.append(acc)
            for widget in widgets:
                widget.bind("<Enter>",
                            lambda e, ws=widgets, i=index, r=row, s=has_sub:
                            self._on_row_enter(ws, i, r, s))
                widget.bind("<Leave>", lambda e, ws=widgets: self._highlight(ws, False))
                if enabled:
                    if has_sub:
                        widget.bind("<ButtonRelease-1>",
                                    lambda e, i=index, r=row: self._open_submenu(i, r))
                    else:
                        widget.bind("<ButtonRelease-1>",
                                    lambda e, i=index: self._invoke(i))

    def _on_row_enter(self, widgets, index: int, row: tk.Frame,
                      has_sub: bool) -> None:
        self._highlight(widgets, True)
        if index != self._submenu_index:
            self._close_submenu()
        if has_sub:
            self._open_submenu(index, row)

    def _open_submenu(self, index: int, row: tk.Frame) -> None:
        if self._submenu is not None and self._submenu_index == index:
            return
        self._close_submenu()
        try:
            name = self.menu.entrycget(index, "menu")
            sub_menu = self.menu.nametowidget(name)
        except (tk.TclError, KeyError):
            return
        popup = MenuPopup(self.app, sub_menu)
        popup.show(row.winfo_rootx() + self.winfo_width() - 6,
                   row.winfo_rooty() - 4)
        self._submenu = popup
        self._submenu_index = index

    def _close_submenu(self) -> None:
        popup = self._submenu
        self._submenu = None
        self._submenu_index = None
        if popup is not None:
            try:
                popup.destroy()
            except tk.TclError:
                pass

    def destroy(self) -> None:
        self._close_submenu()
        super().destroy()

    def _highlight(self, widgets, on: bool) -> None:
        color = MENU_HOVER if on else MENU_BG
        for widget in widgets:
            try:
                widget.configure(bg=color)
            except tk.TclError:
                pass

    def _invoke(self, index: int) -> None:
        app = self.app
        app._close_menubar_menu()
        app.root.after(10, lambda: self.menu.invoke(index))

    def show(self, x: int, y: int) -> None:
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(4, min(x, screen_w - self._width - 4))
        y = max(4, min(y, screen_h - self._height - 4))
        self.geometry(f"{self._width}x{self._height}+{x}+{y}")
        self.deiconify()
        self.lift()


class FrameStrip(tk.Frame):
    """画布上方的横向帧缩略图条。"""

    HEIGHT = 80
    THUMB = 56
    GAP = 12
    HEADER_W = 108
    PAD_X = 6
    PAD_TOP = 4
    NUM_H = 12
    NUM_GAP = 2

    def __init__(self, master, app):
        super().__init__(master, bg=STRIP_BG, height=self.HEIGHT)
        self.pack_propagate(False)
        self.app = app
        self._images: dict[int, ImageTk.PhotoImage] = {}
        self._checker = None
        self._signature = None
        self._hover = None
        self._offset = 0
        self._drag_source = None
        self._drag_start = None
        self._drag_target = None
        self._dragging = False
        self._pressed_add = False
        self._context_menu = None

        self.border = tk.Frame(self, bg=STRIP_BORDER, height=1)
        self.border.pack(side="bottom", fill="x")
        self.header = tk.Canvas(self, width=self.HEADER_W, bg=STRIP_BG,
                                highlightthickness=0, bd=0)
        self.header.pack(side="left", fill="y")
        self.view = tk.Canvas(self, bg=STRIP_BG, highlightthickness=0, bd=0,
                              cursor="hand2")
        self.view.pack(side="left", fill="both", expand=True)
        self.view.bind("<Configure>", self._on_view_configure)
        self.view.bind("<Motion>", self._on_motion)
        self.view.bind("<Leave>", self._on_leave)
        self.view.bind("<ButtonPress-1>", self._on_press)
        self.view.bind("<B1-Motion>", self._on_drag)
        self.view.bind("<ButtonRelease-1>", self._on_release)
        self.view.bind("<Button-3>", self._on_context)
        self.view.bind("<MouseWheel>", self._on_wheel)
        self.view.bind("<Shift-MouseWheel>", self._on_wheel)

    def _pitch(self):
        return self.THUMB + self.GAP

    def _thumb_y(self):
        return self.PAD_TOP + self.NUM_H + self.NUM_GAP

    def _content_width(self):
        count = max(0, self.app.frame_count)
        return self.PAD_X + count * self._pitch() + self.THUMB + 8

    def _gutter(self, viewport):
        return 18 if self._content_width() > viewport else 0

    def _max_offset(self, viewport):
        return max(0, self._content_width() - max(1, viewport - self._gutter(viewport)))

    def refresh(self, force=False):
        image = self.app.image
        if image is None:
            self._images = {}
            self._signature = None
            self.header.delete("all")
            self.view.delete("all")
            return
        signature = (id(image), image.size, self.app.frame_count)
        if force or signature != self._signature:
            self._signature = signature
            # 图像对象变化时丢弃旧缩略图，之后仅按可见区域按需重建
            self._images = {}
        self._ensure_visible()
        self._redraw()

    def _thumb(self, index):
        """按需生成帧缩略图并缓存，避免一次性处理整个条带。"""
        photo = self._images.get(index)
        if photo is not None:
            return photo
        image = self.app.image
        if image is None:
            return None
        fw, fh = self.app._frame_size()
        if fw <= 0 or fh <= 0 or index >= self.app.frame_count:
            return None
        if self._checker is None:
            self._checker = _make_checkerboard(self.THUMB, self.THUMB, 7)
        frame = image.crop((index * fw, 0, (index + 1) * fw, fh))
        scale = min(self.THUMB / fw, self.THUMB / fh)
        width = max(1, int(round(fw * scale)))
        height = max(1, int(round(fh * scale)))
        resample = Image.NEAREST if scale >= 1 else Image.LANCZOS
        scaled = frame.resize((width, height), resample)
        tile = self._checker.copy()
        tile.paste(scaled, ((self.THUMB - width) // 2,
                            (self.THUMB - height) // 2), scaled)
        photo = ImageTk.PhotoImage(tile)
        self._images[index] = photo
        return photo

    def set_current(self, index):
        self._ensure_visible()
        self._redraw()

    def _viewport(self):
        return max(1, self.view.winfo_width())

    def _ensure_visible(self):
        if self.app.image is None:
            return
        viewport = self._viewport()
        gutter = self._gutter(viewport)
        max_offset = self._max_offset(viewport)
        index = min(self.app.current_frame, max(0, self.app.frame_count - 1))
        item_w = self.THUMB
        if index >= self.app.frame_count - 1:
            self._offset = max_offset
            return
        x = self.PAD_X + index * self._pitch()
        if x < self._offset:
            self._offset = x
        elif x + item_w > self._offset + viewport - gutter:
            self._offset = x + item_w - (viewport - gutter)
        self._offset = max(0, min(self._offset, max_offset))

    def _on_view_configure(self, _event):
        self._ensure_visible()
        self._redraw()

    def _redraw(self):
        self.view.delete("all")
        self.header.delete("all")
        if self.app.image is None:
            return
        count = max(1, self.app.frame_count)
        current = min(self.app.current_frame, count - 1)
        body_h = self.HEIGHT - 1
        center_y = body_h // 2
        self.header.create_text(17, center_y, text=i18n.t("帧"), anchor="w",
                                fill=TEXT, font=(self.app.ui_font, 10))
        frame_text = f"{current + 1} / {count}"
        if len(self.app.selected_frames) > 1:
            frame_text += i18n.t(" 选{0}").format(len(self.app.selected_frames))
        self.header.create_text(42, center_y + 1, text=frame_text,
                                anchor="w", fill=TEXT_TERTIARY,
                                font=(self.app.ui_font, 9))

        viewport = self._viewport()
        gutter = self._gutter(viewport)
        frame_count = self.app.frame_count
        for index in range(frame_count):
            x = self.PAD_X + index * self._pitch() - self._offset
            if x > viewport - gutter:
                break
            if x + self.THUMB < 0:
                continue
            self._draw_item(index, x, index == current,
                            index in self.app.selected_frames, body_h)
        add_x = self.PAD_X + frame_count * self._pitch() - self._offset
        if add_x <= viewport - gutter:
            self._draw_add(add_x, body_h)
        if self._dragging and self._drag_target is not None:
            drop_x = self.PAD_X + self._drag_target * self._pitch() - self._offset
            drop_x = max(0, min(drop_x, viewport - gutter))
            self.view.create_line(drop_x, 3, drop_x, body_h - 3,
                                  fill=ACCENT, width=2)
        if gutter and self._offset < self._max_offset(viewport):
            self.view.create_rectangle(viewport - gutter, 0, viewport, body_h,
                                       fill=STRIP_BG, outline="")
            self.view.create_text(viewport - gutter // 2, center_y,
                                  text="\uE76C" if self.app.has_icon_font else ">",
                                  fill=TEXT_TERTIARY,
                                  font=(self.app.icon_font if self.app.has_icon_font
                                        else self.app.ui_font, 10))

    def _draw_item(self, index, x, current, selected, body_h):
        y = self._thumb_y()
        if self._hover == ("frame", index) and not self._dragging:
            _round_rect(self.view, x - 5, 1, x + self.THUMB + 5,
                        y + self.THUMB + 4, 4,
                        fill=STRIP_HOVER, outline=BORDER)
        if self._dragging and index == self._drag_source:
            _round_rect(self.view, x - 3, 1, x + self.THUMB + 3,
                        y + self.THUMB + 3, 4, fill="",
                        outline=ACCENT, dash=(4, 3))
        self.view.create_text(x + self.THUMB // 2,
                              self.PAD_TOP + self.NUM_H // 2,
                              text=str(index + 1), anchor="center",
                              fill=ACCENT if selected else TEXT_TERTIARY,
                              font=(self.app.ui_font, 9,
                                    "bold" if current else "normal"))
        photo = self._thumb(index)
        if photo is not None:
            self.view.create_image(x, y, anchor="nw", image=photo)
        if current:
            outline, width = ACCENT, 2
        elif selected:
            outline, width = ACCENT, 1
        else:
            outline, width = BORDER, 1
        self.view.create_rectangle(x, y, x + self.THUMB - 1,
                                   y + self.THUMB - 1,
                                   outline=outline, width=width)

    def _draw_add(self, x, body_h):
        y = self._thumb_y()
        hover = self._hover == ("add", 0) or self._pressed_add
        self.view.create_text(x + self.THUMB // 2,
                              self.PAD_TOP + self.NUM_H // 2,
                              text=i18n.t("导入"), anchor="center",
                              fill=ACCENT if hover else TEXT_TERTIARY,
                              font=(self.app.ui_font, 8))
        _round_rect(self.view, x, y, x + self.THUMB - 1, y + self.THUMB - 1, 4,
                    fill=STRIP_HOVER if hover else STRIP_ADD,
                    outline=ACCENT if hover else STRIP_ADD_BORDER)
        cx, cy = x + self.THUMB // 2, y + self.THUMB // 2
        color = ACCENT if hover else STRIP_PLUS
        self.view.create_line(cx - 10, cy, cx + 10, cy, fill=color, width=2)
        self.view.create_line(cx, cy - 10, cx, cy + 10, fill=color, width=2)

    def _hit(self, x, y):
        if not (0 <= y <= self._thumb_y() + self.THUMB):
            return None
        content_x = x + self._offset - self.PAD_X
        pitch = self._pitch()
        index = int(content_x // pitch)
        if 0 <= index < self.app.frame_count:
            local = content_x - index * pitch
            if 0 <= local <= self.THUMB:
                return ("frame", index)
        add_x = self.app.frame_count * pitch
        if add_x <= content_x <= add_x + self.THUMB:
            return ("add", 0)
        return None

    def _drop_target(self, x):
        content_x = x + self._offset - self.PAD_X
        target = int((content_x + self._pitch() / 2) // self._pitch())
        return max(0, min(target, self.app.frame_count))

    def _context_target(self, x, y):
        if not (0 <= y <= self._thumb_y() + self.THUMB):
            return None
        content_x = x + self._offset - self.PAD_X
        pitch = self._pitch()
        count = self.app.frame_count
        index = int(content_x // pitch)
        if 0 <= index < count:
            local = content_x - index * pitch
            if local <= self.THUMB:
                return ("frame", index)
            if local < pitch:
                return ("insert", index + 1)
        return None

    def _build_context_menu(self, target):
        menu = self.app._menu(self)
        kind, index = target
        if kind == "frame":
            # 缩略图：只提供删除与替换
            selected = self.app.selected_frames
            multi = len(selected) > 1 and index in selected
            targets = sorted(selected) if multi else [index]
            menu.add_command(
                label=f"删除选中的 {len(targets)} 帧" if multi else "删除帧",
                state="disabled" if self.app.frame_count - len(targets) < 1 else "normal",
                command=(lambda t=targets: self.app.delete_frames(t)) if multi
                else (lambda i=index: self.app.delete_frame(i)),
            )
            menu.add_command(
                label="替换帧",
                command=lambda i=index: self.app.import_frame_into(i),
            )
        else:
            # 缩略图之间的空隙：在当前位置插入
            menu.add_command(
                label="空白帧",
                command=lambda i=index: self.app.insert_blank_frame(i),
            )
            menu.add_command(
                label="导入帧",
                command=lambda i=index: self.app.insert_imported_frame(i),
            )
        return menu

    def _on_context(self, event):
        target = self._context_target(event.x, event.y)
        if target is None:
            return "break"
        if target[0] == "frame":
            self.app.focus_frame(target[1])
        # 菜单必须在用户点击菜单项之后才销毁：Windows 上 tk_popup 可能在返回后
        # 原生菜单仍然显示，立刻 destroy 会让菜单项的 Tcl 命令失效，点击无反应。
        if self._context_menu is not None:
            try:
                self._context_menu.destroy()
            except tk.TclError:
                pass
            self._context_menu = None
        menu = self._build_context_menu(target)
        self._context_menu = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def _on_motion(self, event):
        if self._drag_source is not None or self._pressed_add:
            return
        hover = self._hit(event.x, event.y)
        if hover != self._hover:
            self._hover = hover
            self._redraw()

    def _on_leave(self, _event):
        if self._dragging:
            return
        if self._hover is not None:
            self._hover = None
            self._redraw()

    def _on_press(self, event):
        hit = self._hit(event.x, event.y)
        self._pressed_add = hit == ("add", 0)
        self._drag_source = None
        self._drag_start = None
        self._drag_target = None
        self._dragging = False
        if hit is not None and hit[0] == "frame":
            self._drag_source = hit[1]
            self._drag_start = (event.x, event.y)
            self._hover = hit
        elif self._pressed_add:
            self._hover = ("add", 0)
        self._redraw()

    def _on_drag(self, event):
        if self._pressed_add or self._drag_source is None:
            return
        if not self._dragging:
            start_x, start_y = self._drag_start
            if abs(event.x - start_x) < 5 and abs(event.y - start_y) < 5:
                return
            self._dragging = True
            self.view.configure(cursor="fleur")
        viewport = self._viewport()
        max_offset = self._max_offset(viewport)
        if event.x < 18 and self._offset > 0:
            self._offset = max(0, self._offset - self._pitch())
        elif event.x > viewport - 24 and self._offset < max_offset:
            self._offset = min(max_offset, self._offset + self._pitch())
        self._drag_target = self._drop_target(event.x)
        self._hover = None
        self._redraw()

    def _on_release(self, event):
        hit = self._hit(event.x, event.y)
        source = self._drag_source
        dragging = self._dragging
        target = self._drag_target
        self._pressed_add = False
        self._drag_source = None
        self._drag_start = None
        self._drag_target = None
        self._dragging = False
        self.view.configure(cursor="hand2")
        if dragging and source is not None and target is not None:
            self._hover = None
            self._redraw()
            self.app.move_frame(source, target)
            return
        if hit is not None and hit[0] == "add":
            self._hover = None
            self._redraw()
            self.app.import_frame_at_end()
            return
        self._hover = None
        if hit is not None and hit[0] == "frame":
            if event.state & 0x0004:          # Ctrl：切换单帧选择
                self.app.toggle_frame_selection(hit[1])
            elif event.state & 0x0001:        # Shift：连续选择
                self.app.extend_frame_selection(hit[1])
            else:
                self.app.select_frame(hit[1])
        self._redraw()

    def _on_wheel(self, event):
        if self._dragging:
            return "break"
        if self.app.image is None:
            return "break"
        viewport = self._viewport()
        max_offset = self._max_offset(viewport)
        if max_offset <= 0:
            return "break"
        step = self._pitch()
        self._offset = max(0, min(self._offset + (step if event.delta < 0 else -step),
                                  max_offset))
        self._redraw()
        return "break"


class CircleNavButton(tk.Canvas):
    """画布两侧的 Win11 风格圆形翻页按钮（灰度抗锯齿箭头图标）。"""

    SIZE = 42

    def __init__(self, master, direction: int, command, *, bg=None,
                 icon_font=None, font_family="Segoe UI"):
        bg = PREVIEW_BG if bg is None else bg
        super().__init__(master, width=self.SIZE, height=self.SIZE, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=False)
        self.direction = direction
        self.command = command
        self.icon_font = icon_font
        self.font_family = font_family
        self._photo: ImageTk.PhotoImage | None = None
        self._photo_ready = False
        self._hover = False
        self._pressed = False
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._draw()

    def _on_enter(self, _event) -> None:
        self._hover = True
        self._draw()

    def _on_leave(self, _event) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, _event) -> None:
        self._pressed = True
        self._draw()

    def _on_release(self, event) -> None:
        pressed = self._pressed
        self._pressed = False
        inside = 0 <= event.x <= self.SIZE and 0 <= event.y <= self.SIZE
        if pressed and inside:
            self.command()
        self._draw()

    def _chevron_photo(self) -> ImageTk.PhotoImage | None:
        """用 PIL 渲染箭头字形，得到无彩边的灰度抗锯齿图像。"""
        if self._photo_ready:
            return self._photo
        self._photo_ready = True
        font_path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                                 "Fonts", "segmdl2.ttf")
        try:
            from PIL import ImageColor, ImageDraw, ImageFont

            glyph = "\uE76B" if self.direction < 0 else "\uE76C"
            font = ImageFont.truetype(font_path, 19)
            left, top, right, bottom = font.getbbox(glyph)
            image = Image.new("RGBA", (right - left + 4, bottom - top + 4), (0, 0, 0, 0))
            r, g, b = ImageColor.getrgb(NAV_ICON)
            ImageDraw.Draw(image).text((2 - left, 2 - top), glyph, font=font,
                                       fill=(r, g, b, 255))
            self._photo = ImageTk.PhotoImage(image)
        except Exception:
            self._photo = None
        return self._photo

    def _draw(self) -> None:
        self.delete("all")
        size = self.SIZE
        fill = NAV_FILL
        outline = NAV_BORDER
        if self._hover:
            fill = NAV_HOVER
            outline = NAV_HOVER_BORDER
        if self._pressed:
            fill = NAV_PRESS
            outline = NAV_PRESS_BORDER
        self.create_oval(1, 1, size - 1, size - 1, fill=fill, outline=outline, width=1)
        photo = self._chevron_photo()
        if photo is not None:
            self.create_image(size / 2, size / 2, image=photo)
        elif self.icon_font:
            char = "\uE76B" if self.direction < 0 else "\uE76C"
            self.create_text(size / 2, size / 2, text=char, fill=NAV_ICON,
                             font=self.icon_font)
        else:
            self.create_text(size / 2, size / 2, fill=NAV_ICON,
                             text="‹" if self.direction < 0 else "›",
                             font=(self.font_family, 18, "bold"))


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self._language_pref = _load_language_pref()
        self._choose_fonts()

        self.image: Image.Image | None = None
        self.info: sp.SpriteInfo | None = None
        self.frame_count = 1
        self.current_frame = 0
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.path: str | None = None
        self.dirty = False
        self.last_dir = os.getcwd()
        self.folder: str | None = None
        self._folder_entries: list[tuple[str, bool, str]] = []

        self._photo: ImageTk.PhotoImage | None = None
        self._render_job: str | None = None
        self._status_job: str | None = None
        self._hsv_editor: "HsvEditor | None" = None
        self._pan_origin = (0.0, 0.0)
        self._pan_origin_pan = (0.0, 0.0)
        self._panning = False
        self.canvas_locked = False
        self._zoom_sync = False
        self._checker_cache: tuple[tuple[int, int], Image.Image] | None = None
        self._drop_queue: queue.Queue = queue.Queue()
        self._undo_stack: list[tuple] = []
        self._frame_clip: list[Image.Image] | None = None
        self._save_busy = False
        self.selected_frames: set[int] = set()
        self._frame_anchor = 0

        self._build_window()
        self._build_styles()
        self._build_menu()
        self._build_toolbar()
        self._build_canvas()
        self._build_statusbar()
        self._bind_keys()
        self._update_enabled_state()
        self._render()
        self.root.report_callback_exception = self._report_callback_exception
        self.root.after(100, self._poll_drop_queue)
        self.root.after(200, self._install_drop_handler)

    def _apply_tk_options(self) -> None:
        self.root.option_add("*TCombobox*Listbox.background", SURFACE_ALT)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", ACCENT_TEXT)
        self.root.option_add("*TCombobox*Listbox.font", (self.ui_font, 10))

    # ------------------------------------------------------------------ build
    def _build_window(self) -> None:
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(1180, max(760, screen_w - 120))
        height = min(780, max(480, screen_h - 140))
        self.root.geometry(f"{width}x{height}+{max(0, (screen_w - width) // 2)}+{max(0, (screen_h - height) // 2)}")
        self.root.minsize(900, 500)
        self._apply_tk_options()
        icon = self._asset_path("icon.ico")
        if icon:
            try:
                self.root.iconbitmap(default=icon)
            except Exception:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(30, lambda: _apply_window_style(
            self.root, dark_title=THEME_NAME == "amber"))

    def _asset_path(self, name: str) -> str | None:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(base, name)
        return candidate if os.path.exists(candidate) else None

    def _build_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            ".",
            background=BG,
            foreground=TEXT,
            fieldbackground=SURFACE,
            bordercolor=BORDER,
            darkcolor=SURFACE,
            lightcolor=SURFACE,
            troughcolor=TROUGH,
            focuscolor=ACCENT,
            selectbackground=ACCENT,
            selectforeground=ACCENT_TEXT,
            font=(self.ui_font, 10),
        )
        style.configure(
            "TEntry",
            fieldbackground=SURFACE_ALT,
            foreground=TEXT,
            insertcolor=TEXT,
            padding=(8, 6),
            borderwidth=1,
            relief="flat",
            bordercolor=BORDER,
            lightcolor=SURFACE_ALT,
            darkcolor=SURFACE_ALT,
        )
        style.map(
            "TEntry",
            bordercolor=[("focus", ACCENT)],
            lightcolor=[("focus", ACCENT)],
            darkcolor=[("focus", ACCENT)],
            fieldbackground=[("disabled", ENTRY_DISABLED_BG)],
            foreground=[("disabled", ENTRY_DISABLED_FG)],
        )
        style.configure(
            "TSpinbox",
            fieldbackground=SURFACE_ALT,
            background=SURFACE_ALT,
            foreground=TEXT,
            arrowcolor=TEXT,
            bordercolor=BORDER,
            padding=4,
            borderwidth=0,
        )
        style.map(
            "TSpinbox",
            fieldbackground=[("focus", SURFACE_HOVER)],
            arrowcolor=[("active", ACCENT)],
        )
        style.configure(
            "TCombobox",
            fieldbackground=SURFACE_ALT,
            background=SURFACE_ALT,
            foreground=TEXT,
            arrowcolor=TEXT,
            bordercolor=BORDER,
            padding=4,
            borderwidth=0,
            arrowsize=13,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", SURFACE_ALT), ("disabled", SURFACE)],
            selectbackground=[("readonly", SURFACE_ALT)],
            selectforeground=[("readonly", TEXT)],
            foreground=[("disabled", ENTRY_DISABLED_FG)],
            background=[("active", SURFACE_HOVER)],
        )
        style.configure("Horizontal.TScale", background=BG, troughcolor=TROUGH, borderwidth=0)
        style.configure(
            "Vertical.TScrollbar",
            background=SURFACE_ALT,
            troughcolor=SB_TROUGH,
            bordercolor=SB_TROUGH,
            darkcolor=SURFACE_ALT,
            lightcolor=SURFACE_ALT,
            arrowcolor=SB_ARROW,
            gripcount=0,
            arrowsize=12,
        )
        style.map(
            "Vertical.TScrollbar",
            background=[("active", SURFACE_HOVER), ("pressed", SB_PRESS)],
            arrowcolor=[("active", ACCENT)],
        )
        style.configure("TSeparator", background=BORDER)

    def _choose_fonts(self) -> None:
        """按当前界面语言选择字体；启动与切换语言重建时都会调用。"""
        lang_fonts = _LANG_FONTS.get(self._language_pref, [])
        self.ui_font = _pick_font(self.root, lang_fonts + ["Microsoft YaHei UI", "微软雅黑",
                                                           "Segoe UI Variable Text", "Segoe UI"])
        self.display_font = _pick_font(self.root, lang_fonts + ["Microsoft YaHei UI", "微软雅黑",
                                                                "Segoe UI Variable Display", "Segoe UI"])
        self.icon_font = _pick_font(self.root, ["Segoe MDL2 Assets", "Segoe Fluent Icons"])
        self.has_icon_font = self.icon_font in ("Segoe MDL2 Assets", "Segoe Fluent Icons")
        # 菜单栏与下拉菜单使用当前语言的字体，避免回退字形在高 DPI 下发虚
        self.menu_font = _pick_font(self.root, lang_fonts + ["Microsoft YaHei UI", "Microsoft YaHei",
                                                             "Segoe UI"])

    def _refresh_recent_menu(self) -> None:
        menu = getattr(self, "recent_menu", None)
        if menu is None:
            return
        menu.delete(0, "end")
        paths = _load_recent()
        if not paths:
            menu.add_command(label="—", state="disabled")
            return
        for path in paths:
            menu.add_command(label=self._recent_label(path),
                             command=lambda p=path: self._open_recent(p))
        menu.add_separator()
        menu.add_command(label="清除最近文件", command=self._clear_recent)

    @staticmethod
    def _recent_label(path: str) -> str:
        name = os.path.basename(path)
        folder = os.path.dirname(path)
        return f"{name}    ({folder})" if folder else name

    def _open_recent(self, path: str) -> None:
        if not os.path.isfile(path):
            self.message("文件不存在", path, "error")
            _forget_recent(path)
            self._refresh_recent_menu()
            return
        self.open_sprite(path)

    def _clear_recent(self) -> None:
        _save_settings(recent=[])
        self._refresh_recent_menu()

    def _remember_recent(self, path: str) -> None:
        _remember_recent(path)
        self._refresh_recent_menu()

    def _menu(self, parent: tk.Misc) -> tk.Menu:
        return TrMenu(parent, tearoff=0)

    def _build_menu(self) -> None:
        bar = tk.Frame(self.root, bg=MENU_BG)
        bar.pack(side="top", fill="x")
        self.menubar = bar

        file_menu = self._menu(bar)
        file_menu.add_command(label="新建…", accelerator="Ctrl+N", command=self.new_file)
        file_menu.add_command(label="打开精灵…", accelerator="Ctrl+O", command=self.open_sprite_dialog)
        file_menu.add_command(label="批量导入图像…", command=self.import_frames_batch)
        self.recent_menu = self._menu(bar)
        file_menu.add_cascade(label="最近文件", menu=self.recent_menu)
        self._refresh_recent_menu()
        file_menu.add_command(label="保存", accelerator="Ctrl+S", command=self.save)
        file_menu.add_command(label="另存为…", accelerator="Ctrl+Shift+S", command=self.save_as)
        file_menu.add_command(label="另存为 DXT5…", command=self.save_as_dxt5)
        file_menu.add_separator()
        file_menu.add_command(label="选择目录…", command=self.choose_folder)
        file_menu.add_separator()
        file_menu.add_command(label="关闭文件", accelerator="Ctrl+W", command=self.close_file)
        file_menu.add_command(label="退出", accelerator="Ctrl+Q", command=self.close)
        self.file_menu = file_menu

        transform = self._menu(bar)
        transform.add_command(label="顺时针旋转 90°", command=lambda: self.rotate(270))
        transform.add_command(label="逆时针旋转 90°", command=lambda: self.rotate(90))
        transform.add_command(label="旋转 180°", command=lambda: self.rotate(180))
        transform.add_separator()
        transform.add_command(label="水平翻转", command=lambda: self.flip("h"))
        transform.add_command(label="垂直翻转", command=lambda: self.flip("v"))
        self.transform_menu = transform

        filters = self._menu(bar)
        filters.add_command(label="色相 / 饱和度…", accelerator="Ctrl+U", command=self.open_hsv)
        self.filters_menu = filters

        view = self._menu(bar)
        view.add_command(label="放大", accelerator="Ctrl++", command=lambda: self.zoom_step(1.25))
        view.add_command(label="缩小", accelerator="Ctrl+-", command=lambda: self.zoom_step(0.8))
        view.add_command(label="适应窗口", accelerator="Ctrl+F", command=self.fit_to_window)
        view.add_command(label="重置平移", accelerator="Ctrl+0", command=self.reset_pan)
        view.add_separator()
        view.add_command(label="实际大小 100%", accelerator="Ctrl+1",
                         command=lambda: self.set_zoom(1.0))
        view.add_separator()
        view.add_command(label="切换主题", accelerator="Ctrl+T",
                         command=self.toggle_theme)

        language_menu = self._menu(bar)
        for code, name in i18n.LANGUAGES.items():
            mark = "✓ " if code == self._language_pref else "   "
            language_menu.add_command(label=mark + name,
                                      command=lambda c=code: self.set_language(c))
        self.language_menu = language_menu

        help_menu = self._menu(bar)
        help_menu.add_command(label="关于 SpriteEdit", command=self.show_about)

        self._visible_menu: tk.Menu | None = None
        self._visible_button: tk.Label | None = None
        self._popup_menu: MenuPopup | None = None
        self._menubar_buttons: list[tk.Label] = []
        for label, menu in (
            ("文件", file_menu),
            ("变换", transform),
            ("滤镜", filters),
            ("视图", view),
            ("语言", language_menu),
            ("关于", help_menu),
        ):
            self._menubar_button(bar, label, menu)
        if not getattr(self, "_menu_bind_done", False):
            self.root.bind_all("<Button-1>", self._on_menubar_global_click, add="+")
            self.root.bind("<Escape>", lambda e: self._close_menubar_menu(), add="+")
            self._menu_bind_done = True

        # 菜单组与目录面包屑之间的竖向分隔线
        tk.Frame(bar, bg=MENU_BORDER, width=1).pack(
            side="left", fill="y", padx=(6, 12))

        self.crumb_font = tkfont.Font(font=(self.ui_font, 10))
        self._folder_parts: list[str] = []
        self.folder_crumb = TrLabel(
            bar, text="", bg=MENU_BG, fg=MENU_HINT, font=(self.ui_font, 10),
            anchor="w", justify="left",
        )
        self.folder_crumb.pack(side="left", fill="x", expand=True, padx=(0, 14))
        self.folder_crumb.bind("<Configure>", lambda e: self._update_folder_crumb())

        tk.Frame(self.root, bg=MENU_BORDER, height=1).pack(side="top", fill="x")

    def _menubar_button(self, parent: tk.Misc, text: str, menu: tk.Menu) -> None:
        button = TrLabel(
            parent, text=text, bg=MENU_BG, fg=MENU_FG,
            font=(self.menu_font, 11, "bold"), padx=12, pady=3, bd=0,
        )
        button.pack(side="left")
        self._menubar_buttons.append(button)
        button.bind("<Button-1>",
                    lambda e, w=button, m=menu: self._on_menubar_click(e, w, m))
        button.bind("<Enter>", lambda e, w=button, m=menu: self._on_menubar_enter(w, m))
        button.bind("<Leave>", lambda e, w=button: self._on_menubar_leave(w))

    def _on_menubar_click(self, _event, button: tk.Label, menu: tk.Menu):
        if self._visible_menu is menu:
            self._close_menubar_menu()
        else:
            self._show_menubar_menu(button, menu)
        return "break"

    def _on_menubar_enter(self, button: tk.Label, menu: tk.Menu) -> None:
        if self._visible_menu is None:
            button.configure(bg=MENU_HOVER)
        elif self._visible_menu is not menu:
            # 已有菜单展开时，移动到相邻菜单直接切换
            self._show_menubar_menu(button, menu)

    def _on_menubar_leave(self, button: tk.Label) -> None:
        if button is not self._visible_button:
            button.configure(bg=MENU_BG)

    def _show_menubar_menu(self, button: tk.Label, menu: tk.Menu) -> None:
        if self._visible_menu is menu and self._popup_menu is not None:
            return
        self._close_menubar_menu()
        popup = MenuPopup(self, menu)
        popup.show(button.winfo_rootx(),
                   button.winfo_rooty() + button.winfo_height())
        self._popup_menu = popup
        self._visible_menu = menu
        self._visible_button = button
        button.configure(bg=MENU_HOVER)

    def _close_menubar_menu(self) -> None:
        popup = self._popup_menu
        self._popup_menu = None
        self._visible_menu = None
        if popup is not None:
            try:
                popup.destroy()
            except tk.TclError:
                pass
        if self._visible_button is not None:
            try:
                self._visible_button.configure(bg=MENU_BG)
            except tk.TclError:
                pass
        self._visible_button = None

    def _on_menubar_global_click(self, event) -> None:
        popup = self._popup_menu
        if popup is None:
            return
        try:
            if not popup.winfo_exists():
                self._popup_menu = None
                self._visible_menu = None
                return
            top = event.widget.winfo_toplevel()
        except tk.TclError:
            return
        # 子菜单也是 MenuPopup，点击子菜单内部同样视为“菜单内”
        if isinstance(top, MenuPopup):
            return
        if event.widget in self._menubar_buttons:
            return
        self._close_menubar_menu()

    def _build_toolbar(self) -> None:
        bar = tk.Frame(self.root, bg=BG, height=56)
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)
        self.toolbar = bar

        icon_font = (self.icon_font, 10) if self.has_icon_font else None
        btn_font = ((self.ui_font, UI_BODY_PT, "bold") if UI_BOLD
                    else (self.ui_font, UI_BODY_PT))

        def make_button(parent, text, command, glyph, variant="secondary", **kwargs):
            font = kwargs.pop("font", btn_font)
            return FluentButton(
                parent, text, command,
                icon=glyph if self.has_icon_font else None,
                icon_font=icon_font, font=font, variant=variant, **kwargs,
            )

        # 左侧：文件主命令
        left = tk.Frame(bar, bg=BG)
        left.pack(side="left", padx=(12, 0), pady=12)

        self.new_btn = make_button(left, "新建", self.new_file, "\uE710")
        self.new_btn.pack(side="left")
        self.open_btn = make_button(left, "打开", self.show_open_menu, "\uE8E5",
                                    variant="accent")
        self.open_btn.pack(side="left", padx=(8, 0))
        self.batch_btn = make_button(left, "批量导入", self.import_frames_batch, "\uE8B9")
        self.batch_btn.pack(side="left", padx=(8, 0))

        tk.Frame(left, bg=STROKE, width=1, height=20).pack(side="left", padx=12)

        self.save_btn = make_button(left, "保存", self.save, "\uE74E",
                                    dropdown=self.show_save_menu)
        self.save_btn.pack(side="left")
        self.export_btn = make_button(left, "导出", self.export_image, "\uE8A7",
                                      dropdown=self.show_export_menu)
        self.export_btn.pack(side="left", padx=(8, 0))
        self.close_btn = make_button(left, "关闭", self.close_file, "\uE711")
        self.close_btn.pack(side="left", padx=(8, 0))

        # 右侧：视图控制
        right = tk.Frame(bar, bg=BG)
        right.pack(side="right", padx=(0, 12), pady=12)

        self.theme_btn = FluentButton(
            right, "" if self.has_icon_font else "主题",
            self.toggle_theme,
            icon=("\uE706" if THEME_NAME == "light" else "\uE708")
            if self.has_icon_font else None,
            icon_font=(self.icon_font, 12) if self.has_icon_font else None,
            font=(self.ui_font, UI_HINT_PT), variant="subtle", height=30,
            pad_x=8, min_width=34,
        )
        self.theme_btn.pack(side="left", padx=(0, 6))

        self.lock_btn = FluentButton(
            right, "" if self.has_icon_font else "锁",
            self.toggle_canvas_lock,
            icon="\uE785" if self.has_icon_font else None,
            icon_font=(self.icon_font, 12) if self.has_icon_font else None,
            font=(self.ui_font, UI_HINT_PT), variant="subtle", height=30,
            pad_x=8, min_width=34,
        )
        self.lock_btn.pack(side="left", padx=(0, 10))

        TrLabel(right, text="帧数", bg=BG, fg=TEXT_SECONDARY,
                 font=(self.ui_font, UI_HINT_PT)).pack(side="left")
        self.frames_var = tk.StringVar(value="—")
        self.frames_label = TrLabel(
            right, textvariable=self.frames_var, bg=BG, fg=TEXT,
            width=3, anchor="w", font=(self.ui_font, 10, "bold"),
        )
        self.frames_label.pack(side="left", padx=(6, 0))

        tk.Frame(self.root, bg=BORDER, height=1).pack(side="top", fill="x")

    def _build_canvas(self) -> None:
        content = tk.Frame(self.root, bg=BG)
        content.pack(side="top", fill="both", expand=True)
        self.content = content

        self._build_sidebar(content)
        tk.Frame(content, bg=BORDER, width=1).pack(side="left", fill="y")

        right = tk.Frame(content, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        self.frame_strip = FrameStrip(right, self)
        self.canvas = tk.Canvas(right, bg=PREVIEW_BG, highlightthickness=0, bd=0)
        self.canvas.pack(side="top", fill="both", expand=True)

        self._img_item = self.canvas.create_image(0, 0, anchor="nw", state="hidden")
        self._border_item = self.canvas.create_rectangle(
            0, 0, 0, 0, outline=BORDER, width=1, state="hidden"
        )
        self._empty_icon = self.canvas.create_text(
            0, 0, text="\uE91B" if self.has_icon_font else "",
            fill=EMPTY_ICON,
            font=(self.icon_font if self.has_icon_font else self.display_font, 44),
            state="normal",
        )
        self._empty_title = self.canvas.create_text(
            0, 0, text=i18n.t("打开一个 .sprite 文件开始编辑"),
            fill=EMPTY_TITLE, font=(self.display_font, 15, "bold"), state="normal",
        )
        self._empty_hint = self.canvas.create_text(
            0, 0, text=i18n.t("Ctrl+O 打开　·　双击左侧文件　·　支持拖放"),
            fill=EMPTY_HINT, font=(self.ui_font, UI_HINT_PT), state="normal",
        )

        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<ButtonPress-1>", self._on_pan_start)
        self.canvas.bind("<B1-Motion>", self._on_pan_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_pan_end)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-3>", self._on_canvas_menu)

        self.prev_btn = self._make_frame_nav(-1)
        self.next_btn = self._make_frame_nav(1)

        self.undo_hint = FluentButton(
            self.canvas, "撤销  Ctrl+Z", self.undo,
            icon="\uE7A7" if self.has_icon_font else None,
            icon_font=(self.icon_font, 9) if self.has_icon_font else None,
            font=(self.ui_font, UI_HINT_PT), variant="subtle", height=28, pad_x=10,
            bg=PREVIEW_BG,
        )

        self._build_canvas_overlays()

    def _build_canvas_overlays(self) -> None:
        """画布浮层：左下角缩放控件、右下角重置平移。"""
        self.zoom_box = tk.Canvas(self.canvas, width=184, height=32,
                                  bg=PREVIEW_BG, highlightthickness=0, bd=0)
        self.zoom_box.place(x=12, rely=1.0, y=-12, anchor="sw")
        self.zoom_box.bind("<Configure>", lambda _e: self._paint_zoom_box())

        if self.has_icon_font:
            TrLabel(self.zoom_box, text="\uE71E", bg=SURFACE, fg=TEXT_TERTIARY,
                     font=(self.icon_font, 8)).place(x=10, rely=0.5, anchor="w")
        else:
            TrLabel(self.zoom_box, text="缩放", bg=SURFACE, fg=TEXT_SECONDARY,
                     font=(self.ui_font, UI_HINT_PT)).place(x=10, rely=0.5, anchor="w")

        self.zoom_var = tk.DoubleVar(value=100)
        self.zoom_scale = FlatSlider(
            self.zoom_box, self.zoom_var, from_=10, to=1000,
            command=self._on_zoom_slide, width=84, height=24, bg=SURFACE,
        )
        self.zoom_scale.place(x=32, rely=0.5, anchor="w")
        self.zoom_label = TrLabel(self.zoom_box, text="100%", bg=SURFACE, fg=TEXT,
                                   width=5, anchor="w",
                                   font=(self.ui_font, UI_HINT_PT))
        self.zoom_label.place(x=122, rely=0.5, anchor="w")

        actions = tk.Frame(self.canvas, bg=PREVIEW_BG)
        actions.place(relx=1.0, rely=1.0, x=-12, y=-12, anchor="se")

        self.actual_btn = FluentButton(
            actions, "实际大小", lambda: self.set_zoom(1.0),
            icon="\uE71E" if self.has_icon_font else None,
            icon_font=(self.icon_font, 9) if self.has_icon_font else None,
            font=(self.ui_font, UI_HINT_PT), variant="subtle", height=26, pad_x=10,
            bg=PREVIEW_BG,
        )
        self.actual_btn.pack(side="left", padx=(0, 4))

        self.reset_btn = FluentButton(
            actions, "重置平移", self.reset_pan,
            icon="\uE80F" if self.has_icon_font else None,
            icon_font=(self.icon_font, 9) if self.has_icon_font else None,
            font=(self.ui_font, UI_HINT_PT), variant="subtle", height=26, pad_x=10,
            bg=PREVIEW_BG,
        )
        self.reset_btn.pack(side="left")
        self._paint_zoom_box()

    def _paint_zoom_box(self) -> None:
        canvas = self.zoom_box
        canvas.delete("pill")
        width = canvas.winfo_width() or 184
        height = canvas.winfo_height() or 32
        _round_rect(canvas, 0.5, 0.5, width - 0.5, height - 0.5, 8,
                    fill=SURFACE, outline=BORDER, tags="pill")
        canvas.tag_lower("pill")

    def _make_frame_nav(self, direction: int) -> CircleNavButton:
        return CircleNavButton(
            self.canvas, direction, lambda: self._step_frame(direction),
            icon_font=(self.icon_font, 12) if self.has_icon_font else None,
            font_family=self.ui_font,
        )

    def _update_frame_buttons(self) -> None:
        if self.image is not None and self.frame_count > 1:
            self.prev_btn.place(x=18, rely=0.5, anchor="w")
            self.next_btn.place(relx=1.0, x=-18, rely=0.5, anchor="e")
        else:
            self.prev_btn.place_forget()
            self.next_btn.place_forget()

    def _on_canvas_menu(self, event) -> None:
        if self.image is None:
            return
        menu = self._build_canvas_menu()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _build_canvas_menu(self) -> tk.Menu:
        menu = self._menu(self.root)
        menu.add_command(label="添加空白帧", command=self.add_blank_frame)
        menu.add_command(label="删除当前帧", command=self.delete_current_frame)
        menu.add_separator()
        menu.add_command(label="导出当前帧…", command=self.export_frame)
        menu.add_separator()
        menu.add_command(label="顺时针旋转 90°", command=lambda: self.rotate_frame(270))
        menu.add_command(label="逆时针旋转 90°", command=lambda: self.rotate_frame(90))
        menu.add_command(label="旋转 180°", command=lambda: self.rotate_frame(180))
        menu.add_separator()
        menu.add_command(label="水平翻转（当前帧）", command=lambda: self.flip_frame("h"))
        menu.add_command(label="垂直翻转（当前帧）", command=lambda: self.flip_frame("v"))
        menu.add_separator()
        menu.add_command(label="色相 / 饱和度（当前帧）…",
                         command=lambda: self.open_hsv(frame_only=True))
        return menu

    def _build_sidebar(self, parent: tk.Misc) -> None:
        side = tk.Frame(parent, bg=SIDEBAR_BG, width=252)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.sidebar = side

        header = tk.Frame(side, bg=SIDEBAR_BG)
        header.pack(fill="x", padx=(14, 10), pady=(14, 8))

        icon_font = (self.icon_font, 10) if self.has_icon_font else None
        self.refresh_btn = PillButton(
            header, "刷新", self.refresh_folder,
            icon="\uE72C" if self.has_icon_font else None, icon_font=icon_font,
            font=(self.ui_font, UI_HINT_PT), bg=SIDEBAR_BG, fg=SIDEBAR_FG,
            pad_x=8, height=26, radius=4,
        )
        self.refresh_btn.pack(side="right")
        self.refresh_btn.set_enabled(False)

        self.up_btn = PillButton(
            header, "上一级", self.go_parent,
            icon="\uE74A" if self.has_icon_font else None, icon_font=icon_font,
            font=(self.ui_font, UI_HINT_PT), bg=SIDEBAR_BG, fg=SIDEBAR_FG,
            disabled_fg=SIDEBAR_HINT, pad_x=8, height=26, radius=4,
        )
        self.up_btn.pack(side="right", padx=(0, 4))
        self.up_btn.set_enabled(False)

        # 标题最后打包：空间不足时压缩标题，而不是截断右侧按钮文字
        self.folder_title = TrLabel(header, text="目录", bg=SIDEBAR_BG, fg=TEXT,
                                    font=(self.display_font, 11, "bold"), anchor="w")
        self.folder_title.pack(side="left")

        # 部分语言的按钮文字更长，按实际需求放宽侧栏，避免被裁切
        needed = (self.folder_title.winfo_reqwidth() + self.up_btn.winfo_reqwidth()
                  + self.refresh_btn.winfo_reqwidth() + 14 + 10 + 12)
        if needed > 252:
            side.configure(width=min(needed, 300))

        tk.Frame(side, bg=STROKE, height=1).pack(fill="x", padx=14, pady=(8, 0))

        bottom = tk.Frame(side, bg=SIDEBAR_BG)
        bottom.pack(side="bottom", fill="x", padx=14, pady=(0, 10))
        tk.Frame(bottom, bg=STROKE, height=1).pack(fill="x", pady=(0, 8))
        self.folder_hint = TrLabel(
            bottom, text="双击打开　·　支持拖放", bg=SIDEBAR_BG, fg=SIDEBAR_HINT,
            font=(self.ui_font, UI_HINT_PT), anchor="w",
        )
        self.folder_hint.pack(fill="x")
        # 长文种（日/俄等）提示语较长，按侧栏宽度换行而不是被截断
        bottom.bind("<Configure>",
                    lambda e: self.folder_hint.configure(wraplength=max(60, e.width - 4)))

        list_wrap = tk.Frame(side, bg=SIDEBAR_BG)
        list_wrap.pack(fill="both", expand=True, padx=(6, 2), pady=(6, 0))
        self.folder_list = tk.Canvas(
            list_wrap, bg=SIDEBAR_BG, highlightthickness=0, bd=0, takefocus=True,
        )
        self.list_font = tkfont.Font(font=(self.ui_font, 10))
        self.row_h = max(26, self.list_font.metrics("linespace") + 12)
        self.folder_list.configure(yscrollincrement=self.row_h)
        self.list_scroll = FluentScrollbar(list_wrap, self.folder_list.yview)
        self.folder_list.configure(yscrollcommand=self.list_scroll.set)
        self.list_scroll.pack(side="right", fill="y", padx=(0, 2))
        self.folder_list.pack(side="left", fill="both", expand=True)
        self._folder_sel = -1
        self._folder_hover = -1
        self._list_width = 0
        self.folder_list.bind("<Configure>", self._on_list_configure)
        self.folder_list.bind("<Button-1>", self._on_list_click)
        self.folder_list.bind("<Double-Button-1>", self._on_list_double)
        self.folder_list.bind("<Motion>", self._on_list_motion)
        self.folder_list.bind("<Leave>", self._on_list_leave)
        self.folder_list.bind("<MouseWheel>", self._on_list_wheel)
        self.folder_list.bind("<Return>", self._on_folder_enter)
        self.folder_list.bind("<KP_Enter>", self._on_folder_enter)
        self.folder_list.bind("<BackSpace>", lambda e: self.go_parent())
        self.folder_list.bind("<Alt-Up>", lambda e: self.go_parent())
        self.folder_list.bind("<Up>", lambda e: self._move_selection(-1))
        self.folder_list.bind("<Down>", lambda e: self._move_selection(1))

    # ------------------------------------------------------------------ folder
    def choose_folder(self) -> None:
        folder = filedialog.askdirectory(
            parent=self.root,
            title=i18n.t("选择目录"),
            initialdir=self.folder or self.last_dir,
        )
        if folder:
            self.set_folder(folder)
            self._notice(f"已切换到目录 {os.path.basename(folder) or folder}", ACCENT)

    def set_folder(self, folder: str) -> None:
        self.folder = folder
        self.last_dir = folder
        self.refresh_btn.set_enabled(True)
        self.refresh_folder()

    def refresh_folder(self) -> None:
        self._folder_entries = []
        self._folder_sel = -1
        self._folder_hover = -1
        if not self.folder or not os.path.isdir(self.folder):
            self._folder_parts = []
            self._update_folder_crumb()
            self.folder_hint.configure(text="双击打开　·　支持拖放")
            self._set_up_state(False)
            self._draw_folder_list()
            return

        self._folder_parts = _path_parts(self.folder)
        self._update_folder_crumb()
        parent = str(Path(self.folder).parent)
        self._set_up_state(os.path.abspath(parent) != os.path.abspath(self.folder))

        try:
            entries = sorted(
                os.scandir(self.folder),
                key=lambda item: (not item.is_dir(), item.name.lower()),
            )
        except OSError as exc:
            self.message("无法读取目录", str(exc), "error")
            self._draw_folder_list()
            return

        files = 0
        for entry in entries:
            try:
                is_dir = entry.is_dir()
            except OSError:
                continue
            if is_dir:
                self._folder_entries.append((entry.path, True, entry.name))
            elif _is_supported_file(entry.name):
                self._folder_entries.append((entry.path, False, entry.name))
                files += 1

        self.folder_hint.configure(
            text=i18n.tn("{0} 个文件 · 双击打开", files, files))
        if self.path:
            self._select_in_folder(self.path)
        self._draw_folder_list()

    def go_parent(self) -> None:
        if not self.folder:
            return
        parent = str(Path(self.folder).parent)
        if os.path.abspath(parent) != os.path.abspath(self.folder):
            self.set_folder(parent)

    def _set_up_state(self, enabled: bool) -> None:
        self.up_btn.set_enabled(enabled)

    def _draw_folder_list(self) -> None:
        canvas = self.folder_list
        canvas.delete("all")
        width = self._list_width or canvas.winfo_width() or 230
        rows = self._folder_entries
        canvas.configure(scrollregion=(0, 0, width, max(1, len(rows) * self.row_h)))
        if hasattr(self, "list_scroll"):
            self.list_scroll.set(*canvas.yview())
        if not rows:
            if not self.folder or not os.path.isdir(self.folder):
                canvas.create_text(14, 20, anchor="nw", text=i18n.t("未选择目录"),
                                   width=max(40, width - 28),
                                   fill=TEXT_TERTIARY, font=(self.ui_font, 10))
                canvas.create_text(14, 46, anchor="nw", text=i18n.t("点击「打开」选择文件或文件夹"),
                                   width=max(40, width - 28),
                                   fill=TEXT_TERTIARY, font=(self.ui_font, UI_HINT_PT))
            else:
                canvas.create_text(14, 20, anchor="nw", text=i18n.t("该目录下没有可显示的文件"),
                                   width=max(40, width - 28),
                                   fill=TEXT_TERTIARY, font=(self.ui_font, UI_HINT_PT))
            return
        chevron_font = (self.icon_font, 8) if self.has_icon_font else (self.ui_font, 10)
        for index, (_path, is_dir, name) in enumerate(rows):
            top = index * self.row_h
            mid = top + self.row_h / 2
            if index == self._folder_sel:
                _round_rect(canvas, 3, top + 2, width - 6, top + self.row_h - 2, 4,
                            fill=ROW_SELECTED, outline="")
                canvas.create_rectangle(3, top + 7, 6, top + self.row_h - 7,
                                        fill=ACCENT, outline="")
            elif index == self._folder_hover:
                _round_rect(canvas, 3, top + 2, width - 6, top + self.row_h - 2, 4,
                            fill=ROW_HOVER, outline="")
            selected = index == self._folder_sel
            color = TEXT if selected else (SIDEBAR_FG if is_dir else TEXT_SECONDARY)
            if self.has_icon_font:
                if is_dir:
                    icon = "\uED25"
                elif Path(name).suffix.lower() in IMAGE_EXTENSIONS:
                    icon = "\uE91B"
                else:
                    icon = "\uE7C3"
                icon_color = DIR_ICON_SEL if is_dir else FILE_ICON_SEL
                if not selected:
                    icon_color = DIR_ICON if is_dir else FILE_ICON
                canvas.create_text(15, mid, anchor="w", text=icon, fill=icon_color,
                                   font=(self.icon_font, 11))
                text_x = 38
            else:
                text_x = 14
            label = _ellipsize(name, self.list_font, int(width - text_x - 28))
            canvas.create_text(text_x, mid, anchor="w", text=label, fill=color,
                               font=self.list_font)
            if is_dir:
                canvas.create_text(width - 14, mid, anchor="e",
                                   text="\uE76C" if self.has_icon_font else "›",
                                   fill=FILE_ICON, font=chevron_font)

    def _on_list_configure(self, event) -> None:
        self._list_width = event.width
        self._draw_folder_list()

    def _row_at(self, y: int) -> int:
        rows = len(self._folder_entries)
        if not rows:
            return -1
        index = int(self.folder_list.canvasy(y) // self.row_h)
        return index if 0 <= index < rows else -1

    def _on_list_click(self, event) -> None:
        self.folder_list.focus_set()
        index = self._row_at(event.y)
        if index >= 0 and index != self._folder_sel:
            self._folder_sel = index
            self._draw_folder_list()

    def _on_list_double(self, event) -> None:
        index = self._row_at(event.y)
        if index >= 0:
            self._folder_sel = index
            self._activate_folder_entry(index)

    def _on_list_motion(self, event) -> None:
        index = self._row_at(event.y)
        if index != self._folder_hover:
            self._folder_hover = index
            self._draw_folder_list()

    def _on_list_leave(self, _event) -> None:
        if self._folder_hover != -1:
            self._folder_hover = -1
            self._draw_folder_list()

    def _on_list_wheel(self, event) -> None:
        self.folder_list.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def _move_selection(self, delta: int) -> None:
        count = len(self._folder_entries)
        if not count:
            return
        index = self._folder_sel
        index = 0 if index < 0 else max(0, min(count - 1, index + delta))
        self._folder_sel = index
        self._folder_see(index)
        self._draw_folder_list()

    def _folder_see(self, index: int) -> None:
        rows = len(self._folder_entries)
        if not rows:
            return
        view_h = self.folder_list.winfo_height()
        top = self.folder_list.canvasy(0)
        y = index * self.row_h
        if y < top:
            target = y
        elif y + self.row_h > top + view_h:
            target = y + self.row_h - view_h
        else:
            return
        self.folder_list.yview_moveto(max(0.0, target / (rows * self.row_h)))

    def _select_in_folder(self, path: str) -> None:
        target = os.path.abspath(path)
        for index, (entry_path, is_dir, _name) in enumerate(self._folder_entries):
            if not is_dir and os.path.abspath(entry_path) == target:
                self._folder_sel = index
                self._folder_see(index)
                self._draw_folder_list()
                return

    def _on_folder_enter(self, _event) -> None:
        if 0 <= self._folder_sel < len(self._folder_entries):
            self._activate_folder_entry(self._folder_sel)

    def _activate_folder_entry(self, index: int) -> None:
        if not (0 <= index < len(self._folder_entries)):
            return
        path, is_dir, _name = self._folder_entries[index]
        if is_dir:
            self.set_folder(path)
        else:
            self.open_path(path)

    def _update_folder_crumb(self) -> None:
        if not hasattr(self, "folder_crumb"):
            return
        if self.path:
            parts = [
                *_path_parts(os.path.dirname(os.path.abspath(self.path))),
                os.path.basename(self.path),
            ]
            file_at_end = True
        else:
            parts = list(self._folder_parts)
            file_at_end = False
        if not parts:
            if self.folder_crumb.cget("text"):
                self.folder_crumb.configure(text="")
            return
        available = self.folder_crumb.winfo_width() - 6
        if available < 60:
            available = 360
        text = _fit_breadcrumb(parts, self.crumb_font, available, file_at_end)
        if text != self.folder_crumb.cget("text"):
            self.folder_crumb.configure(text=text)

    def _sync_folder_with(self, path: str) -> None:
        folder = os.path.dirname(os.path.abspath(path))
        if self.folder is None:
            self.set_folder(folder)
        elif os.path.abspath(self.folder) == folder:
            self._select_in_folder(path)

    def open_path(self, path: str) -> None:
        if os.path.isdir(path):
            self.set_folder(path)
            return
        extension = Path(path).suffix.lower()
        if extension == ".sprite":
            self.open_sprite(path)
        elif extension in IMAGE_EXTENSIONS:
            self._load_image_file(path)
        else:
            self.message("不支持的文件", f"无法打开 {os.path.basename(path)}。", "error")

    # ------------------------------------------------------------------ drag & drop
    def _install_drop_handler(self) -> None:
        if sys.platform != "win32":
            return
        try:
            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32
            user32.GetAncestor.restype = ctypes.c_void_p
            user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            shell32.DragAcceptFiles.argtypes = [ctypes.c_void_p, ctypes.c_bool]
            hwnd = user32.GetAncestor(self.root.winfo_id(), 2)
            if not hwnd:
                return
            shell32.DragAcceptFiles(hwnd, True)

            getter = user32.GetWindowLongPtrW
            getter.restype = ctypes.c_void_p
            getter.argtypes = [ctypes.c_void_p, ctypes.c_int]
            setter = user32.SetWindowLongPtrW
            setter.restype = ctypes.c_void_p
            setter.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]

            old_proc = getter(hwnd, -4)
            if not old_proc:
                return

            shell32.DragQueryFileW.restype = ctypes.c_uint
            shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                               ctypes.c_wchar_p, ctypes.c_uint]
            shell32.DragFinish.argtypes = [ctypes.c_void_p]
            user32.CallWindowProcW.restype = ctypes.c_longlong
            user32.CallWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.c_uint, ctypes.c_ulonglong,
                                               ctypes.c_longlong]
            wndproc_type = ctypes.WINFUNCTYPE(
                ctypes.c_longlong, ctypes.c_void_p, ctypes.c_uint,
                ctypes.c_ulonglong, ctypes.c_longlong,
            )

            def window_proc(h, msg, wparam, lparam):
                if msg == 0x0233:  # WM_DROPFILES
                    # 在这里绝对不能调用任何 Tk/Tcl 接口：Tk 主循环此时已释放 GIL，
                    # 直接调用会导致 "PyEval_RestoreThread: GIL released" 闪退。
                    paths = []
                    try:
                        count = shell32.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                        for index in range(count):
                            length = shell32.DragQueryFileW(wparam, index, None, 0)
                            buffer = ctypes.create_unicode_buffer(length + 1)
                            shell32.DragQueryFileW(wparam, index, buffer, length + 1)
                            if buffer.value:
                                paths.append(buffer.value)
                    except Exception:
                        paths = []
                    finally:
                        shell32.DragFinish(wparam)
                    if paths:
                        self._drop_queue.put(paths)
                    return 0
                return user32.CallWindowProcW(old_proc, h, msg, wparam, lparam)

            self._wndproc = wndproc_type(window_proc)
            setter(hwnd, -4, ctypes.cast(self._wndproc, ctypes.c_void_p))
            self._drop_hwnd = hwnd
            self._drop_old_proc = old_proc
            self._drop_setter = setter
            self._drop_error = None
        except Exception as exc:
            self._wndproc = None
            self._drop_error = exc

    def _poll_drop_queue(self) -> None:
        while True:
            try:
                paths = self._drop_queue.get_nowait()
            except queue.Empty:
                break
            try:
                self._handle_dropped_files(paths)
            except Exception as exc:  # noqa: BLE001
                self.message("打开拖入文件失败", str(exc), "error")
        self.root.after(100, self._poll_drop_queue)

    def _report_callback_exception(self, exc_type, exc_value, exc_tb) -> None:
        detail = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        log_path = os.path.join(tempfile.gettempdir(), "SpriteEditPy.log")
        try:
            with open(log_path, "a", encoding="utf-8") as log:
                log.write(detail + "\n")
        except OSError:
            pass
        try:
            self.message("发生错误", f"{exc_value}\n\n详情已写入日志：{log_path}", "error")
        except Exception:  # noqa: BLE001
            pass

    def _remove_drop_handler(self) -> None:
        hwnd = getattr(self, "_drop_hwnd", None)
        setter = getattr(self, "_drop_setter", None)
        old_proc = getattr(self, "_drop_old_proc", None)
        if hwnd and setter and old_proc:
            try:
                setter(hwnd, -4, old_proc)
            except Exception:
                pass
        self._wndproc = None

    def _handle_dropped_files(self, paths) -> None:
        paths = [p for p in paths if os.path.exists(p)]
        if not paths:
            return
        first = paths[0]
        if os.path.isdir(first):
            self.set_folder(first)
            self._notice(f"已切换到目录 {os.path.basename(first) or first}", SUCCESS)
            return
        self.last_dir = os.path.dirname(first)
        self.open_path(first)
        if len(paths) > 1:
            self._notice("一次仅打开第一个拖入的文件", ACCENT)

    def _build_statusbar(self) -> None:
        tk.Frame(self.root, bg=STROKE, height=1).pack(side="bottom", fill="x")
        bar = tk.Frame(self.root, bg=STATUS_BG, height=32)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)
        self.size_label = TrLabel(bar, text="未加载图像", bg=STATUS_BG,
                                   fg=TEXT_SECONDARY, font=(self.ui_font, UI_HINT_PT),
                                   anchor="w")
        self.size_label.pack(side="left", padx=16)
        self.frame_label = TrLabel(bar, text="", bg=STATUS_BG, fg=TEXT_TERTIARY,
                                    font=(self.ui_font, UI_HINT_PT), anchor="w")
        self.frame_label.pack(side="left", padx=(16, 10))
        self.notice_label = TrLabel(bar, text="", bg=STATUS_BG, fg=ACCENT,
                                     font=(self.ui_font, UI_HINT_PT), anchor="e")
        self.notice_label.pack(side="right", padx=16)
        self.path_label = TrLabel(bar, text="", bg=STATUS_BG, fg=TEXT_TERTIARY,
                                   font=(self.ui_font, UI_HINT_PT), anchor="e")
        self.path_label.pack(side="right", padx=8)

    def _bind_keys(self) -> None:
        binds = {
            "<Control-o>": lambda e: self.open_sprite_dialog(),
            "<Control-n>": lambda e: self.new_file(),
            "<Control-s>": lambda e: self.save(),
            "<Control-Shift-S>": lambda e: self.save_as(),
            "<Control-u>": lambda e: self.open_hsv(),
            "<Control-w>": lambda e: self.close_file(),
            "<Control-z>": lambda e: self._if_no_text_focus(self.undo),
            "<Control-c>": lambda e: self._if_no_text_focus(
                lambda: self.copy_frame(self.current_frame)),
            "<Control-v>": lambda e: self._if_no_text_focus(
                lambda: self.paste_frame(
                    max(self.selected_frames | {self.current_frame}) + 1)),
            "<Control-q>": lambda e: self.close(),
            "<Control-plus>": lambda e: self.zoom_step(1.25),
            "<Control-equal>": lambda e: self.zoom_step(1.25),
            "<Control-minus>": lambda e: self.zoom_step(0.8),
            "<Control-t>": lambda e: self.toggle_theme(),
            "<Control-f>": lambda e: self._if_no_text_focus(self.fit_to_window),
            "<Control-0>": lambda e: self._if_no_text_focus(self.reset_pan),
            "<Control-1>": lambda e: self._if_no_text_focus(lambda: self.set_zoom(1.0)),
            "<Left>": lambda e: self._if_no_text_focus(lambda: self._step_frame(-1)),
            "<Right>": lambda e: self._if_no_text_focus(lambda: self._step_frame(1)),
        }
        for sequence, handler in binds.items():
            self.root.bind_all(sequence, handler)
        self.root.bind_all("f", lambda e: self._if_no_text_focus(self.fit_to_window))
        self.root.bind_all("0", lambda e: self._if_no_text_focus(self.reset_pan))

    def _if_no_text_focus(self, action) -> None:
        widget = self.root.focus_get()
        if isinstance(widget, (tk.Entry, ttk.Entry, ttk.Spinbox, ttk.Combobox)):
            return
        action()

    # ------------------------------------------------------------------ state
    def _frame_size(self):
        if self.image is None:
            return 0, 0
        if self.frame_count > 1:
            return max(1, self.image.width // self.frame_count), self.image.height
        return self.image.width, self.image.height

    def _visible_frame(self) -> Image.Image | None:
        if self.image is None:
            return None
        if self.frame_count > 1:
            fw, fh = self._frame_size()
            index = min(self.current_frame, self.frame_count - 1)
            return self.image.crop((index * fw, 0, index * fw + fw, fh))
        return self.image

    def _set_image(self, image: Image.Image, *, info=None, fit: bool = True) -> None:
        self.image = image if image.mode == "RGBA" else image.convert("RGBA")
        if info is not None:
            self.info = info
        self._sync_frame_strip()
        self.root.update_idletasks()
        if fit:
            self.fit_to_window()
        else:
            self._schedule_render()
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_status()

    def _refresh_frame_ui(self) -> None:
        if self.current_frame >= max(1, self.frame_count):
            self.current_frame = 0
        self.frames_var.set(str(self.frame_count) if self.image is not None else "—")
        self._update_frame_buttons()
        self._sync_frame_strip()

    def _sync_frame_strip(self) -> None:
        strip = getattr(self, "frame_strip", None)
        if strip is None:
            return
        if self.image is None:
            strip.pack_forget()
            return
        if not strip.winfo_manager():
            strip.pack(side="top", fill="x", before=self.canvas)
        strip.refresh()

    def _update_status(self) -> None:
        if self.image is None:
            self.size_label.configure(text="未加载图像")
            self.frame_label.configure(text="")
            self.path_label.configure(text="")
            return
        width, height = self.image.size
        fw, fh = self._frame_size()
        if self.frame_count > 1:
            # 部分第三方/游戏导出的条带含边缘填充列，按“帧宽 × 帧数”显示逻辑尺寸
            width = fw * self.frame_count
        size_text = f"{width} × {height}"
        if self.frame_count > 1:
            size_text += f"   单帧 {fw} × {fh}"
        self.size_label.configure(text=size_text)
        if self.frame_count > 1:
            selected = len(self.selected_frames)
            if selected > 1:
                text = i18n.tn("帧 {0} / {1}  已选 {2} 帧", selected,
                               self.current_frame + 1, self.frame_count, selected)
            else:
                text = i18n.t("帧 {0} / {1}").format(self.current_frame + 1,
                                                     self.frame_count)
            self.frame_label.configure(text=text)
        else:
            self.frame_label.configure(text="")
        self.path_label.configure(text=os.path.basename(self.path) if self.path else "")
        self._update_title()

    def _update_title(self) -> None:
        self._update_folder_crumb()
        if self.image is None:
            self.root.title(APP_TITLE)
            return
        name = os.path.basename(self.path) if self.path else "未命名"
        mark = " *" if self.dirty else ""
        self.root.title(f"{APP_NAME} — {name}{mark}")

    def _update_enabled_state(self) -> None:
        has_image = self.image is not None
        for widget in (self.close_btn, self.save_btn, self.export_btn, self.batch_btn):
            widget.set_enabled(has_image)
        for menu in (self.transform_menu, self.filters_menu):
            self._set_menu_state(menu, has_image)
        self.zoom_scale.set_enabled(has_image)
        self.actual_btn.set_enabled(has_image)
        self.reset_btn.set_enabled(has_image)

    def _set_menu_state(self, menu: tk.Menu, enabled: bool) -> None:
        last = menu.index("end")
        if last is None:
            return
        for index in range(last + 1):
            try:
                if enabled:
                    menu.entryconfigure(index, state="normal")
                else:
                    menu.entryconfigure(index, state="disabled")
            except tk.TclError:
                pass

    def _notice(self, text: str, color: str | None = None, timeout: int = 3500) -> None:
        color = ACCENT if color is None else color
        self.notice_label.configure(text=text, fg=color)
        if self._status_job:
            self.root.after_cancel(self._status_job)
        self._status_job = self.root.after(timeout, lambda: self.notice_label.configure(text=""))

    # ------------------------------------------------------------------ render
    def _schedule_render(self, delay: int = 20) -> None:
        if self._render_job:
            self.root.after_cancel(self._render_job)
        self._render_job = self.root.after(delay, self._render)

    def _render(self) -> None:
        self._render_job = None
        self._sync_undo_hint()
        frame = self._visible_frame()
        if frame is None:
            self._show_empty(True)
            return
        self._show_empty(False)

        zoom = self.zoom
        width = max(1, int(round(frame.width * zoom)))
        height = max(1, int(round(frame.height * zoom)))
        limit = 3072
        if width > limit or height > limit:
            shrink = min(limit / width, limit / height)
            width = max(1, int(width * shrink))
            height = max(1, int(height * shrink))
        resample = Image.NEAREST if zoom >= 1.0 else Image.LANCZOS
        scaled = frame.resize((width, height), resample) if (width, height) != frame.size \
            else frame.copy()

        if self._checker_cache and self._checker_cache[0] == (width, height):
            checker = self._checker_cache[1].copy()
        else:
            checker = _make_checkerboard(width, height)
            self._checker_cache = ((width, height), checker.copy())
        checker.paste(scaled, (0, 0), scaled)

        self._photo = ImageTk.PhotoImage(checker)
        self.canvas.itemconfigure(self._img_item, image=self._photo, state="normal")
        self.canvas.itemconfigure(self._border_item, state="normal")
        self._position_image()

    def _show_empty(self, empty: bool) -> None:
        state = "normal" if empty else "hidden"
        self.canvas.itemconfigure(self._empty_icon, state=state)
        self.canvas.itemconfigure(self._empty_title, state=state)
        self.canvas.itemconfigure(self._empty_hint, state=state)
        if empty:
            self.canvas.itemconfigure(self._img_item, state="hidden")
            self.canvas.itemconfigure(self._border_item, state="hidden")
            width = self.canvas.winfo_width()
            height = self.canvas.winfo_height()
            self.canvas.coords(self._empty_icon, width / 2, height / 2 - 54)
            self.canvas.coords(self._empty_title, width / 2, height / 2 - 2)
            self.canvas.coords(self._empty_hint, width / 2, height / 2 + 26)

    def _max_zoom(self) -> float:
        frame = self._visible_frame()
        if frame is None:
            return 8.0
        return max(0.1, min(10.0, 3072.0 / max(frame.width, frame.height)))

    def _image_topleft(self):
        frame = self._visible_frame()
        if frame is None:
            return 0.0, 0.0
        if self._photo is not None:
            width, height = self._photo.width(), self._photo.height()
        else:
            width = frame.width * self.zoom
            height = frame.height * self.zoom
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        return (cw - width) / 2 + self.pan_x, (ch - height) / 2 + self.pan_y

    def _position_image(self) -> None:
        if self._photo is None:
            return
        left, top = self._image_topleft()
        width = self._photo.width()
        height = self._photo.height()
        self.canvas.coords(self._img_item, int(round(left)), int(round(top)))
        self.canvas.coords(
            self._border_item,
            int(round(left)) - 1, int(round(top)) - 1,
            int(round(left)) + width + 1, int(round(top)) + height + 1,
        )
        value = self.zoom * 100
        try:
            current = float(self.zoom_var.get())
        except (tk.TclError, ValueError):
            current = -1
        if abs(current - value) > 0.1:
            self._zoom_sync = True
            self.zoom_var.set(value)
            self._zoom_sync = False
        self.zoom_label.configure(text=f"{int(round(value))}%")

    def _on_canvas_configure(self, event) -> None:
        if self.image is None:
            self._show_empty(True)
        else:
            self._position_image()

    # ------------------------------------------------------------------ zoom/pan
    def _on_zoom_slide(self, value) -> None:
        if self._zoom_sync:
            return
        try:
            self.zoom = _clamp(float(value) / 100.0, 0.1, self._max_zoom())
        except ValueError:
            return
        clamped = self.zoom * 100
        if abs(clamped - float(value)) > 0.5:
            self._zoom_sync = True
            self.zoom_var.set(clamped)
            self._zoom_sync = False
        self.zoom_label.configure(text=f"{int(round(self.zoom * 100))}%")
        self._schedule_render()

    def set_zoom(self, zoom: float) -> None:
        if self.image is None:
            return
        self.zoom = _clamp(zoom, 0.1, self._max_zoom())
        self._schedule_render(0)

    def zoom_step(self, factor: float) -> None:
        if self.image is None:
            return
        cw = self.canvas.winfo_width() / 2
        ch = self.canvas.winfo_height() / 2
        self._zoom_to(self.zoom * factor, cw, ch)

    def _zoom_to(self, new_zoom: float, anchor_x: float, anchor_y: float) -> None:
        if self.image is None:
            return
        new_zoom = _clamp(new_zoom, 0.1, self._max_zoom())
        if abs(new_zoom - self.zoom) < 1e-6:
            return
        frame = self._visible_frame()
        if frame is None:
            return
        left, top = self._image_topleft()
        image_x = (anchor_x - left) / self.zoom
        image_y = (anchor_y - top) / self.zoom
        self.zoom = new_zoom
        width = frame.width * new_zoom
        height = frame.height * new_zoom
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        self.pan_x = anchor_x - image_x * new_zoom - (cw - width) / 2
        self.pan_y = anchor_y - image_y * new_zoom - (ch - height) / 2
        self._schedule_render(0)

    def _on_wheel(self, event) -> None:
        if self.image is None:
            return
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        self.zoom_step(factor)

    def fit_to_window(self) -> None:
        if self.image is None:
            return
        frame = self._visible_frame()
        if frame is None:
            return
        cw = max(200, self.canvas.winfo_width() - 80)
        ch = max(200, self.canvas.winfo_height() - 80)
        scale = min(cw / frame.width, ch / frame.height)
        self.zoom = _clamp(scale, 0.1, self._max_zoom())
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._schedule_render(0)

    def reset_pan(self) -> None:
        if self.image is None:
            return
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._position_image()

    # ------------------------------------------------------------------ 主题
    def toggle_theme(self) -> None:
        self.set_theme("light" if THEME_NAME == "amber" else "amber")

    def set_language(self, code: str) -> None:
        """切换界面语言并立即重建界面（保留当前文档）。"""
        if code == self._language_pref:
            return
        self._language_pref = code
        _save_settings(language=code)
        i18n.set_language(code)
        self._close_menubar_menu()
        shown = i18n.LANGUAGES[i18n.get_language()]
        self.root.after(10, lambda: self._rebuild_ui(
            notice=f"{i18n.t('语言')}: {shown}"))

    def set_theme(self, name: str) -> None:
        if name not in THEMES or name == THEME_NAME:
            return
        self._close_menubar_menu()
        apply_theme(name)
        _save_theme_pref(name)
        self.root.after(10, self._rebuild_ui)

    def _rebuild_ui(self, notice: str | None = None) -> None:
        """切换主题或语言后重建界面，保留当前文档状态。"""
        for attr in ("_render_job", "_status_job"):
            job = getattr(self, attr, None)
            if job:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        self._photo = None
        self._checker_cache = None
        self._visible_menu = None
        self._visible_button = None
        self._popup_menu = None
        self._panning = False
        for child in list(self.root.winfo_children()):
            child.destroy()
        self.root.configure(bg=BG)
        self._choose_fonts()
        self._apply_tk_options()
        self._build_styles()
        self._build_menu()
        self._build_toolbar()
        self._build_canvas()
        self._build_statusbar()
        self._update_enabled_state()
        self._refresh_frame_ui()
        self._update_status()
        self._update_lock_button()
        percent = int(round(self.zoom * 100))
        self.zoom_var.set(percent)
        self.zoom_label.configure(text=f"{percent}%")
        self._render()
        self._notice(notice or i18n.t("已切换为{0}主题").format(
            i18n.t(THEME_LABELS[THEME_NAME])))
        self.root.after(30, lambda: _apply_window_style(
            self.root, dark_title=THEME_NAME == "amber"))

    def _update_lock_button(self) -> None:
        if self.has_icon_font:
            self.lock_btn.set_icon("\uE72E" if self.canvas_locked else "\uE785")
        else:
            self.lock_btn.set_text("已锁" if self.canvas_locked else "锁")
        self.lock_btn.set_active(self.canvas_locked)

    def toggle_canvas_lock(self) -> None:
        """锁定画布后，拖动不会平移图像。"""
        self.canvas_locked = not self.canvas_locked
        if self.canvas_locked:
            self._panning = False
            self.canvas.configure(cursor="")
        self._update_lock_button()
        self._notice("画布已锁定，拖动不会平移" if self.canvas_locked
                     else "画布已解锁，可以拖动平移", ACCENT)

    def _on_pan_start(self, event) -> None:
        if self.image is None or self.canvas_locked:
            return
        self._panning = True
        self._pan_origin = (event.x, event.y)
        self._pan_origin_pan = (self.pan_x, self.pan_y)
        self.canvas.configure(cursor="fleur")

    def _on_pan_move(self, event) -> None:
        if not self._panning or self.canvas_locked:
            return
        self.pan_x = self._pan_origin_pan[0] + (event.x - self._pan_origin[0])
        self.pan_y = self._pan_origin_pan[1] + (event.y - self._pan_origin[1])
        self._position_image()

    def _on_pan_end(self, event) -> None:
        self._panning = False
        self.canvas.configure(cursor="")

    # ------------------------------------------------------------------ frames
    def _step_frame(self, delta: int) -> None:
        if self.image is None or self.frame_count <= 1:
            return
        self.current_frame = (self.current_frame + delta) % self.frame_count
        self.selected_frames = {self.current_frame}
        self._frame_anchor = self.current_frame
        self._refresh_frame_ui()
        self._update_status()
        self._schedule_render(0)

    def select_frame(self, index: int) -> None:
        if self.image is None:
            return
        index = max(0, min(index, self.frame_count - 1))
        if index == self.current_frame and self.selected_frames == {index}:
            return
        self.current_frame = index
        self._frame_anchor = index
        self.selected_frames = {index}
        self._refresh_frame_ui()
        self._update_status()
        self._schedule_render(0)

    def focus_frame(self, index: int) -> None:
        """把指定帧设为当前帧；已有多选时保留选择。"""
        if self.image is None:
            return
        index = max(0, min(index, self.frame_count - 1))
        if index not in self.selected_frames:
            self.selected_frames = {index}
        self.current_frame = index
        self._frame_anchor = index
        self._refresh_frame_ui()
        self._update_status()
        self._schedule_render(0)

    def toggle_frame_selection(self, index: int) -> None:
        if self.image is None:
            return
        index = max(0, min(index, self.frame_count - 1))
        if index in self.selected_frames and len(self.selected_frames) > 1:
            self.selected_frames.discard(index)
        else:
            self.selected_frames.add(index)
        self.current_frame = index
        self._frame_anchor = index
        self._refresh_frame_ui()
        self._update_status()
        self._schedule_render(0)

    def extend_frame_selection(self, index: int) -> None:
        if self.image is None:
            return
        index = max(0, min(index, self.frame_count - 1))
        start, end = sorted((self._frame_anchor, index))
        self.selected_frames = set(range(start, end + 1))
        self.current_frame = index
        self._refresh_frame_ui()
        self._update_status()
        self._schedule_render(0)

    def move_frame(self, source: int, target: int) -> None:
        """把 source 帧移动到 target 插入位置（0..frame_count）。"""
        if self.image is None:
            return
        count = self.frame_count
        source = max(0, min(source, count - 1))
        target = max(0, min(target, count))
        new_index = target if target <= source else target - 1
        new_index = max(0, min(new_index, count - 1))
        if new_index == source:
            return
        self._push_undo()
        width, height = self._frame_size()
        frames = [self.image.crop((i * width, 0, (i + 1) * width, height))
                  for i in range(count)]
        frames.insert(new_index, frames.pop(source))
        strip = Image.new("RGBA", (width * count, height), (0, 0, 0, 0))
        for index, frame in enumerate(frames):
            strip.paste(frame, (index * width, 0))
        self.image = strip
        self.current_frame = new_index
        self.selected_frames = {new_index}
        self._frame_anchor = new_index
        self.dirty = True
        self._refresh_frame_ui()
        self._update_title()
        self._update_status()
        self._schedule_render(0)
        self._notice(f"已移动帧 {source + 1} → {new_index + 1}", SUCCESS)

    # ------------------------------------------------------------------ dialogs
    def _center(self, window: tk.Toplevel, width: int, height: int) -> None:
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - height) // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

    def confirm(self, title: str, message: str, yes: str = "是", no: str = "否") -> bool:
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.configure(bg=BG)
        dialog.title(i18n.t(title))
        dialog.resizable(False, False)
        dialog.transient(self.root)
        result = {"value": False}

        body = tk.Frame(dialog, bg=BG, padx=24, pady=22)
        body.pack(fill="both", expand=True)
        TrLabel(body, text=title, bg=BG, fg=TEXT,
                 font=(self.display_font, 13, "bold"), anchor="w").pack(fill="x")
        TrLabel(body, text=message, bg=BG, fg=TEXT_SECONDARY,
                 font=(self.ui_font, 10), justify="left", wraplength=380,
                 anchor="w").pack(fill="x", pady=(8, 20))
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")

        def choose(value: bool) -> None:
            result["value"] = value
            dialog.destroy()

        yes_btn = FluentButton(row, yes, lambda: choose(True), variant="accent",
                               font=(self.ui_font, 10), min_width=88)
        yes_btn.pack(side="right")
        no_btn = FluentButton(row, no, lambda: choose(False),
                              font=(self.ui_font, 10), min_width=88)
        no_btn.pack(side="right", padx=(0, 8))

        dialog.bind("<Return>", lambda e: choose(True))
        dialog.bind("<Escape>", lambda e: choose(False))
        dialog.protocol("WM_DELETE_WINDOW", lambda: choose(False))
        dialog.update_idletasks()
        width = max(420, dialog.winfo_reqwidth())
        height = dialog.winfo_reqheight()
        self._center(dialog, width, height)
        _apply_window_style(dialog, dark_title=True)
        dialog.deiconify()
        dialog.grab_set()
        dialog.focus_set()
        self.root.wait_window(dialog)
        return result["value"]

    def message(self, title: str, message: str, kind: str = "info") -> None:
        color = {"info": ACCENT, "error": DANGER, "success": SUCCESS}.get(kind, ACCENT)
        glyph = {"info": "\uE946", "error": "\uE783", "success": "\uE930"}.get(kind, "\uE946")
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.configure(bg=BG)
        dialog.title(i18n.t(title))
        dialog.resizable(False, False)
        dialog.transient(self.root)

        body = tk.Frame(dialog, bg=BG, padx=24, pady=22)
        body.pack(fill="both", expand=True)
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        if self.has_icon_font:
            TrLabel(head, text=glyph, bg=BG, fg=color,
                     font=(self.icon_font, 14)).pack(side="left", padx=(0, 10))
        TrLabel(head, text=title, bg=BG, fg=TEXT,
                 font=(self.display_font, 13, "bold"), anchor="w").pack(side="left")
        TrLabel(body, text=message, bg=BG, fg=TEXT_SECONDARY,
                 font=(self.ui_font, 10), justify="left", wraplength=380,
                 anchor="w").pack(fill="x", pady=(8, 20))
        ok_btn = FluentButton(body, "确定", dialog.destroy, variant="accent",
                              font=(self.ui_font, 10), min_width=88)
        ok_btn.pack(anchor="e")
        dialog.bind("<Return>", lambda e: dialog.destroy())
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        self._center(dialog, max(420, dialog.winfo_reqwidth()), dialog.winfo_reqheight())
        _apply_window_style(dialog, dark_title=True)
        dialog.deiconify()
        dialog.grab_set()
        dialog.focus_set()
        self.root.wait_window(dialog)

    # ------------------------------------------------------------------ file ops
    def _ask_open(self, types, multiple: bool = False):
        options = dict(title=i18n.t("打开"), filetypes=_tr_types(types),
                       initialdir=self.last_dir)
        try:
            if multiple:
                paths = filedialog.askopenfilenames(parent=self.root, **options)
            else:
                path = filedialog.askopenfilename(parent=self.root, **options)
                paths = (path,) if path else ()
        except tk.TclError:
            # 上次打开的目录已被移动或删除时，退回当前工作目录，避免对话框静默失败
            options.pop("initialdir", None)
            if multiple:
                paths = filedialog.askopenfilenames(parent=self.root, **options)
            else:
                path = filedialog.askopenfilename(parent=self.root, **options)
                paths = (path,) if path else ()
        if paths:
            self.last_dir = os.path.dirname(paths[0])
        return paths

    def _ask_save(self, types, default_ext: str, initial: str = ""):
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title=i18n.t("保存"),
            filetypes=_tr_types(types),
            defaultextension=default_ext,
            initialfile=initial,
            initialdir=self.last_dir,
        )
        if path:
            self.last_dir = os.path.dirname(path)
        return path

    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        return self.confirm("未保存的更改", "当前修改尚未保存，是否继续？")

    def open_sprite_dialog(self) -> None:
        if not self._confirm_discard():
            return
        paths = self._ask_open(SPRITE_TYPES)
        if paths:
            self.open_sprite(paths[0])

    def open_sprite(self, path: str) -> bool:
        if not self._confirm_discard():
            return False
        try:
            image, info = sp.read_sprite(path)
        except Exception as exc:
            self.message("无法打开精灵", f"{os.path.basename(path)}\n{exc}", "error")
            return False
        self.info = info
        self.path = path
        self.dirty = False
        self.frame_count = max(1, info.frame_count)
        self.current_frame = 0
        self.selected_frames = {0}
        self._frame_anchor = 0
        self._undo_stack.clear()
        self._set_image(image, info=info, fit=True)
        self._remember_recent(path)
        version = "RGBA" if info.version == 31 else "DXT5"
        self._notice(f"已打开 {os.path.basename(path)} · v{info.version} ({version})", SUCCESS)
        self._sync_folder_with(path)
        return True

    def close_file(self) -> None:
        if self.image is None:
            return
        if not self._confirm_discard():
            return
        self.image = None
        self.info = None
        self.path = None
        self.dirty = False
        self.frame_count = 1
        self.current_frame = 0
        self.selected_frames = set()
        self._frame_anchor = 0
        self._undo_stack.clear()
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom_var.set(100)
        self.zoom_label.configure(text="100%")
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_status()
        self._update_title()
        self._render()
        self._notice("已关闭当前文件", SUCCESS)
        self._sync_undo_hint()

    def new_file(self) -> None:
        if not self._confirm_discard():
            return
        created = self._ask_new_sprite()
        if created is None:
            return
        width, height, frames, source = created
        self._new_defaults = (width, height, frames)
        self.image = source if source is not None else Image.new("RGBA", (width * frames, height), (0, 0, 0, 0))
        self.info = None
        self.path = None
        self.dirty = False
        self.frame_count = frames
        self.current_frame = 0
        self.selected_frames = {0}
        self._frame_anchor = 0
        self._undo_stack.clear()
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom_var.set(100)
        self.zoom_label.configure(text="100%")
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_status()
        self._update_title()
        self._sync_undo_hint()
        self.fit_to_window()
        if source is not None:
            self._notice(f"已新建 {width}×{height} 精灵并导入图片", SUCCESS)
        else:
            self._notice(i18n.tn("已新建 {0}×{1} · {2} 帧的空白精灵", frames,
                                 width, height, frames), SUCCESS)

    def _ask_new_sprite(self):
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.configure(bg=BG)
        dialog.title(i18n.t("新建 .sprite"))
        dialog.resizable(False, False)
        dialog.transient(self.root)
        result = {"value": None}
        default_w, default_h, default_f = getattr(self, "_new_defaults", (40, 40, 1))

        body = tk.Frame(dialog, bg=BG, padx=24, pady=22)
        body.pack(fill="both", expand=True)
        TrLabel(body, text="新建 .sprite 文件", bg=BG, fg=TEXT,
                 font=(self.display_font, 14, "bold"), anchor="w").pack(anchor="w")
        TrLabel(body, text="设置单帧尺寸与帧数（初始为全透明），也可从图片直接新建。", bg=BG,
                 fg=TEXT_SECONDARY, font=(self.ui_font, 10),
                 anchor="w").pack(anchor="w", pady=(4, 16))

        form = tk.Frame(body, bg=BG)
        form.pack(fill="x")
        entries = {}
        first_entry = None
        for row_index, (key, label, value, unit) in enumerate((
            ("width", "宽度", default_w, "px"),
            ("height", "高度", default_h, "px"),
            ("frames", "帧数", default_f, "帧"),
        )):
            TrLabel(form, text=label, bg=BG, fg=TEXT, width=6, anchor="w",
                     font=(self.ui_font, 10)).grid(row=row_index, column=0, sticky="w", pady=6)
            var = tk.StringVar(value=str(value))
            entry = ttk.Entry(form, textvariable=var, width=14, font=(self.ui_font, 10))
            entry.grid(row=row_index, column=1, sticky="w", padx=(6, 8), pady=6)
            TrLabel(form, text=unit, bg=BG, fg=TEXT_TERTIARY, font=(self.ui_font, UI_HINT_PT),
                     anchor="w").grid(row=row_index, column=2, sticky="w")
            entries[key] = var
            if first_entry is None:
                first_entry = entry

        pick_row = tk.Frame(body, bg=BG)
        pick_row.pack(fill="x", pady=(12, 0))
        pick_btn = FluentButton(
            pick_row, "从图片新建…", lambda: pick_image(),
            icon="\uE91B" if self.has_icon_font else None,
            icon_font=(self.icon_font, 9) if self.has_icon_font else None,
            font=(self.ui_font, UI_HINT_PT), height=30, pad_x=10,
        )
        pick_btn.pack(side="left")
        TrLabel(pick_row, text="选择图片后直接创建并导入", bg=BG, fg=TEXT_TERTIARY,
                 font=(self.ui_font, UI_HINT_PT)).pack(side="left", padx=(10, 0))

        error = TrLabel(body, text="", bg=BG, fg=DANGER, font=(self.ui_font, UI_HINT_PT), anchor="w")
        error.pack(fill="x", pady=(6, 0))

        def pick_image() -> None:
            path = filedialog.askopenfilename(
                parent=dialog, title=i18n.t("选择图片新建精灵"),
                filetypes=_tr_types(IMAGE_TYPES),
                initialdir=self.last_dir or "",
            )
            if not path:
                return
            try:
                with Image.open(path) as image:
                    source = image.convert("RGBA")
            except Exception:
                error.configure(text="无法读取该图片。")
                return
            result["value"] = (source.width, source.height, 1, source)
            dialog.destroy()

        def clear_error(*_args) -> None:
            if error.cget("text"):
                error.configure(text="")

        for var in entries.values():
            var.trace_add("write", clear_error)

        def submit() -> None:
            values = {}
            for key, var in entries.items():
                try:
                    values[key] = int(var.get().strip())
                except ValueError:
                    error.configure(text="请输入有效的整数。")
                    return
            width, height, frames = values["width"], values["height"], values["frames"]
            if not (1 <= width <= 4096 and 1 <= height <= 4096):
                error.configure(text="宽度和高度需在 1 ~ 4096 之间。")
                return
            if not (1 <= frames <= 200):
                error.configure(text="帧数需在 1 ~ 200 之间。")
                return
            if width * frames > 16384:
                error.configure(text="总宽度（宽度 × 帧数）不能超过 16384。")
                return
            result["value"] = (width, height, frames, None)
            dialog.destroy()

        footer = tk.Frame(body, bg=BG)
        footer.pack(fill="x", pady=(14, 0))
        create_btn = FluentButton(footer, "创建", submit, variant="accent",
                                  font=(self.ui_font, 10), min_width=88)
        create_btn.pack(side="right")
        cancel_btn = FluentButton(footer, "取消", dialog.destroy,
                                  font=(self.ui_font, 10), min_width=88)
        cancel_btn.pack(side="right", padx=(0, 8))

        dialog.bind("<Return>", lambda e: submit())
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        width = max(400, dialog.winfo_reqwidth())
        height = dialog.winfo_reqheight()
        self._center(dialog, width, height)
        _apply_window_style(dialog, dark_title=True)
        dialog.deiconify()
        dialog.grab_set()
        if first_entry is not None:
            first_entry.focus_set()
        self.root.wait_window(dialog)
        return result["value"]

    def save(self) -> None:
        """直接保存到当前文件；尚未保存过时转为另存为。"""
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        if not self.path:
            self.save_as()
            return
        self._write_sprite(self.path)

    def save_as(self) -> None:
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        initial = os.path.basename(self.path) if self.path else "sprite.sprite"
        path = self._ask_save(SPRITE_TYPES, ".sprite", initial)
        if not path:
            return
        self._write_sprite(path)

    def save_as_dxt5(self) -> None:
        """另存为 DXT5（v61）压缩精灵，同时生成半尺寸 lowend 文件。"""
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        initial = os.path.basename(self.path) if self.path else "sprite.sprite"
        path = self._ask_save(SPRITE_TYPES, ".sprite", initial)
        if not path:
            return
        self._write_sprite(path, version=sp.VERSION_DXT5)

    def _write_sprite(self, path: str, version: int = sp.VERSION_RGBA) -> None:
        if self._save_busy:
            return
        pixels = self.image.width * self.image.height
        threshold = 2_000_000 if version == sp.VERSION_DXT5 else 6_000_000
        if pixels < threshold:
            try:
                main_path, lowend_path = sp.write_sprite_with_lowend(
                    path, self.image, self.frame_count, version=version)
            except Exception as exc:
                self.message("保存失败", str(exc), "error")
                return
            self._finish_save(main_path, lowend_path, version)
            return
        self._write_sprite_async(path, version)

    def _write_sprite_async(self, path: str, version: int) -> None:
        """大文件保存：后台线程写盘，主线程显示进度对话框。"""
        self._save_busy = True
        dialog = SaveProgress(self, os.path.basename(path))
        messages: queue.Queue = queue.Queue()
        image = self.image
        frame_count = self.frame_count

        def work() -> None:
            try:
                main_path, lowend_path = sp.write_sprite_with_lowend(
                    path, image, frame_count, version=version,
                    progress=lambda value: messages.put(("progress", value)))
                messages.put(("done", main_path, lowend_path))
            except Exception as exc:  # noqa: BLE001
                messages.put(("error", exc))

        threading.Thread(target=work, daemon=True).start()

        def poll() -> None:
            try:
                while True:
                    message = messages.get_nowait()
                    if message[0] == "progress":
                        dialog.set(message[1])
                    elif message[0] == "error":
                        dialog.close()
                        self._save_busy = False
                        self.message("保存失败", str(message[1]), "error")
                        return
                    else:
                        dialog.close()
                        self._save_busy = False
                        self._finish_save(message[1], message[2], version)
                        return
            except queue.Empty:
                pass
            self.root.after(50, poll)

        self.root.after(50, poll)

    def _finish_save(self, main_path, lowend_path, version: int) -> None:
        self.path = str(main_path)
        self.dirty = False
        self._update_title()
        self._update_status()
        if lowend_path is None:
            text = i18n.t("已保存 {0}").format(main_path.name)
        else:
            text = i18n.t("已保存 {0} 与 {1}").format(main_path.name, lowend_path.name)
        if version == sp.VERSION_DXT5:
            text += " (DXT5)"
        self._notice(text, SUCCESS)
        self._remember_recent(str(main_path))

    def show_save_menu(self) -> None:
        """点击保存按钮的小箭头：弹出含「另存为」的菜单。"""
        menu = getattr(self, "save_menu", None)
        if menu is None:
            menu = self._menu(self.root)
            menu.add_command(label="另存为…", command=self.save_as)
            menu.add_command(label="另存为 DXT5…", command=self.save_as_dxt5)
            self.save_menu = menu
        btn = self.save_btn
        x = btn.winfo_rootx()
        y = btn.winfo_rooty() + btn.winfo_height() + 2
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def show_open_menu(self) -> None:
        """点击打开时选择打开文件或打开文件夹。"""
        menu = getattr(self, "open_menu", None)
        if menu is None:
            menu = self._menu(self.root)
            menu.add_command(label="打开文件…", command=self.open_sprite_dialog)
            menu.add_command(label="打开文件夹…", command=self.choose_folder)
            self.open_menu = menu
        x = self.open_btn.winfo_rootx()
        y = self.open_btn.winfo_rooty() + self.open_btn.winfo_height() + 2
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def show_export_menu(self) -> None:
        """点击导出按钮的小箭头：弹出「当前帧」导出菜单。"""
        menu = getattr(self, "export_menu", None)
        if menu is None:
            menu = self._menu(self.root)
            menu.add_command(label="当前帧", command=self.export_frame)
            self.export_menu = menu
        btn = self.export_btn
        x = btn.winfo_rootx()
        y = btn.winfo_rooty() + btn.winfo_height() + 2
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def export_image(self) -> None:
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        starter = Path(self.path).stem if self.path else "image"
        path = self._ask_save(EXPORT_TYPES, ".png", starter + ".png")
        if not path:
            return
        try:
            _save_image(self.image, path)
        except Exception as exc:
            self.message("导出失败", str(exc), "error")
            return
        self._notice(f"已导出 {os.path.basename(path)}", SUCCESS)

    def import_image(self) -> None:
        paths = self._ask_open(IMAGE_TYPES)
        if paths:
            self._load_image_file(paths[0])

    def _load_image_file(self, path: str) -> bool:
        if not self._confirm_discard():
            return False
        try:
            image = Image.open(path).convert("RGBA")
        except Exception as exc:
            self.message("无法导入图像", str(exc), "error")
            return False
        self.frame_count = 1
        self.current_frame = 0
        self.selected_frames = {0}
        self._frame_anchor = 0
        self.info = None
        self.path = path
        self.dirty = True
        self._undo_stack.clear()
        self._set_image(image, info=None, fit=True)
        self._notice(f"已导入 {os.path.basename(path)}（{image.width}×{image.height}）", SUCCESS)
        self._sync_folder_with(path)
        return True

    def import_frame(self) -> None:
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        fw, fh = self._frame_size()
        paths = self._ask_open(IMAGE_TYPES)
        if not paths:
            return
        try:
            overlay = Image.open(paths[0]).convert("RGBA")
        except Exception as exc:
            self.message("无法导入帧", str(exc), "error")
            return
        if overlay.size != (fw, fh):
            self.message(
                "尺寸不匹配",
                f"该图像尺寸为 {overlay.width}×{overlay.height}，"
                f"当前帧需要 {fw}×{fh} 的图像。",
                "error",
            )
            return
        self._push_undo()
        base = self.image.copy()
        x = min(self.current_frame, self.frame_count - 1) * fw
        base.paste(overlay, (x, 0))
        self.dirty = True
        self._set_image(base, fit=False)
        self._notice(f"已导入帧 {self.current_frame + 1}（替换原内容）", SUCCESS)

    def import_frame_at_end(self) -> None:
        """从图像文件导入一帧，追加到帧序列末尾。"""
        self.insert_imported_frame(self.frame_count)

    def import_frame_into(self, index: int) -> None:
        """把图像导入到指定帧：先清空该帧原内容，再写入图片。"""
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        self.select_frame(index)
        self.import_frame()

    def insert_imported_frame(self, index: int) -> None:
        """从图像文件导入一帧，插入到指定位置。"""
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        fw, fh = self._frame_size()
        paths = self._ask_open(IMAGE_TYPES)
        if not paths:
            return
        try:
            frame = Image.open(paths[0]).convert("RGBA")
        except Exception as exc:
            self.message("无法导入帧", str(exc), "error")
            return
        if frame.size != (fw, fh):
            self.message(
                "尺寸不匹配",
                f"该图像尺寸为 {frame.width}×{frame.height}，"
                f"当前帧需要 {fw}×{fh} 的图像。",
                "error",
            )
            return
        self._insert_frame_image(index, frame)
        self._notice(f"已导入帧 {self.current_frame + 1} / {self.frame_count}", SUCCESS)

    def import_frames_batch(self) -> None:
        """一次选择多张图像，按顺序追加为当前文档的连续帧。"""
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        paths = self._ask_open(IMAGE_TYPES, multiple=True)
        if not paths:
            return
        fw, fh = self._frame_size()
        images = []
        failed = []
        for path in paths:
            try:
                images.append(Image.open(path).convert("RGBA"))
            except Exception:
                failed.append(os.path.basename(path))
        if failed:
            self.message("无法导入帧", "以下文件无法读取：" + "、".join(failed), "error")
            return
        bad = [img for img in images if img.size != (fw, fh)]
        if bad:
            self.message(
                "尺寸不匹配",
                i18n.tn("当前帧需要 {0}×{1}，其中 {2} 张尺寸不符（首张为 {3}×{4}）。",
                        len(bad), fw, fh, len(bad), bad[0].width, bad[0].height),
                "error",
            )
            return
        self._insert_frame_images(self.frame_count, images)
        self._notice(i18n.tn("已批量导入 {0} 帧", len(images), len(images)), SUCCESS)

    def copy_frame(self, index: int) -> None:
        """复制所选帧（或指定帧）到帧剪贴板。"""
        if self.image is None:
            return
        index = max(0, min(index, self.frame_count - 1))
        indices = sorted(self.selected_frames) if index in self.selected_frames else [index]
        fw, fh = self._frame_size()
        self._frame_clip = [
            self.image.crop((fw * i, 0, fw * (i + 1), fh)).copy() for i in indices
        ]
        # 同步到系统剪贴板，便于在其他 SpriteEdit 实例或图像程序中粘贴
        try:
            import clipboard_image
            if len(self._frame_clip) == 1:
                clip_image = self._frame_clip[0]
            else:
                clip_image = Image.new("RGBA", (fw * len(self._frame_clip), fh),
                                       (0, 0, 0, 0))
                for offset, frame in enumerate(self._frame_clip):
                    clip_image.paste(frame, (fw * offset, 0))
            clipboard_image.write_image(clip_image)
        except Exception:
            pass
        if len(indices) > 1:
            self._notice(i18n.tn("已复制 {0} 帧", len(indices), len(indices)), SUCCESS)
        else:
            self._notice(f"已复制帧 {indices[0] + 1}", SUCCESS)

    def _clipboard_frames(self) -> list[Image.Image] | None:
        """从系统剪贴板读取帧；条带宽度能被帧宽整除时拆分为多帧。"""
        try:
            import clipboard_image
            image = clipboard_image.read_image()
        except Exception:
            return None
        if image is None:
            return None
        fw, fh = self._frame_size()
        if fw > 0 and fh > 0 and image.height == fh and image.width % fw == 0:
            count = image.width // fw
            return [image.crop((i * fw, 0, (i + 1) * fw, fh))
                    for i in range(count)]
        return [image]

    def paste_frame(self, index: int) -> None:
        """把帧剪贴板中的帧插入到指定位置。"""
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        frames = self._clipboard_frames()
        if not frames:
            frames = self._frame_clip
        if not frames:
            self.message("没有可粘贴的帧", "请先按 Ctrl+C 复制当前帧。", "info")
            return
        self._frame_clip = frames
        fw, fh = self._frame_size()
        for frame in frames:
            if frame.size != (fw, fh):
                self.message(
                    "尺寸不匹配",
                    f"复制的帧为 {frame.width}×{frame.height}，"
                    f"当前帧需要 {fw}×{fh}。",
                    "error",
                )
                return
        self._insert_frame_images(index, frames)
        count = len(frames)
        self._notice(i18n.tn("已粘贴 {0} 帧", count, count), SUCCESS)

    def _insert_frame_images(self, index: int, frames: list[Image.Image]) -> None:
        """把若干帧插入到指定位置（单条撤销记录）。"""
        fw, fh = self._frame_size()
        count = self.frame_count
        count_new = len(frames)
        insert_at = max(0, min(index, count))
        self._push_undo()
        strip = Image.new("RGBA", (fw * (count + count_new), fh), (0, 0, 0, 0))
        strip.paste(self.image.crop((0, 0, fw * insert_at, fh)), (0, 0))
        for offset, frame in enumerate(frames):
            strip.paste(frame, (fw * (insert_at + offset), 0))
        strip.paste(self.image.crop((fw * insert_at, 0, fw * count, fh)),
                    (fw * (insert_at + count_new), 0))
        self.image = strip
        self.frame_count = count + count_new
        self.current_frame = insert_at
        self.selected_frames = set(range(insert_at, insert_at + count_new))
        self._frame_anchor = insert_at
        self.dirty = True
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_title()
        self._update_status()
        self._schedule_render(0)

    def _insert_frame_image(self, index: int, frame: Image.Image) -> None:
        """把一帧图像插入到指定位置（可撤销）。"""
        self._insert_frame_images(index, [frame])

    def combine_frames(self) -> None:
        if not self._confirm_discard():
            return
        paths = self._ask_open(IMAGE_TYPES, multiple=True)
        if not paths:
            return
        images = []
        try:
            for path in paths:
                images.append(Image.open(path).convert("RGBA"))
        except Exception as exc:
            self.message("无法导入图像", str(exc), "error")
            return
        first = images[0].size
        if any(img.size != first for img in images):
            self.message("尺寸不一致", "所有选择的图像必须具有相同尺寸。", "error")
            return
        strip = Image.new("RGBA", (first[0] * len(images), first[1]), (0, 0, 0, 0))
        for index, img in enumerate(images):
            strip.alpha_composite(img, (first[0] * index, 0))
        self.frame_count = len(images)
        self.current_frame = 0
        self.selected_frames = {0}
        self._frame_anchor = 0
        self.info = None
        self.path = None
        self.dirty = True
        self._set_image(strip, info=None, fit=True)
        self._notice(i18n.tn("已合成 {0} 帧 · 单帧 {1}×{2}", len(images),
                             len(images), first[0], first[1]), SUCCESS)

    def bulk_import(self) -> None:
        paths = self._ask_open(IMAGE_TYPES, multiple=True)
        if not paths:
            return
        converted = 0
        failures = []
        for path in paths:
            try:
                image = Image.open(path).convert("RGBA")
                target = Path(path).with_suffix(".sprite")
                sp.write_sprite(target, image, 1)
                converted += 1
            except Exception:
                failures.append(os.path.basename(path))
        if failures:
            text = i18n.tn("已转换 {0} 张图像为 .sprite。\n失败：{1}", converted,
                           converted, ", ".join(failures))
        else:
            text = i18n.tn("已转换 {0} 张图像为 .sprite。", converted, converted)
        self.message("批量导入完成", text, "success" if not failures else "info")

    def bulk_export(self) -> None:
        paths = self._ask_open(SPRITE_TYPES, multiple=True)
        if not paths:
            return
        folder = filedialog.askdirectory(parent=self.root, title=i18n.t("选择导出目录"),
                                         initialdir=self.last_dir)
        if not folder:
            return
        self.last_dir = folder
        converted = 0
        failures = []
        for path in paths:
            try:
                image, _info = sp.read_sprite(path)
                target = Path(folder) / (Path(path).stem + ".bmp")
                image.convert("RGBA").save(target)
                converted += 1
            except Exception:
                failures.append(os.path.basename(path))
        if failures:
            text = i18n.tn("已将 {0} 个精灵导出为 BMP。\n失败：{1}", converted,
                           converted, ", ".join(failures))
        else:
            text = i18n.tn("已将 {0} 个精灵导出为 BMP。", converted, converted)
        self.message("批量导出完成", text, "success" if not failures else "info")

    def export_frame(self) -> None:
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        if self.frame_count <= 1:
            self.export_image()
            return
        fw, fh = self._frame_size()
        index = min(self.current_frame, self.frame_count - 1)
        starter = (Path(self.path).stem if self.path else "frame") + f"_{index}"
        path = self._ask_save(EXPORT_TYPES, ".png", starter + ".png")
        if not path:
            return
        frame = self.image.crop((index * fw, 0, index * fw + fw, fh))
        try:
            _save_image(frame, path)
        except Exception as exc:
            self.message("导出失败", str(exc), "error")
            return
        self._notice(f"已导出帧 {index + 1}", SUCCESS)

    def export_frames(self) -> None:
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        if self.frame_count <= 1:
            self.export_image()
            return
        starter = (Path(self.path).stem if self.path else "frame") + "_0.png"
        path = self._ask_save(EXPORT_TYPES, ".png", starter)
        if not path:
            return
        fw, fh = self._frame_size()
        target = Path(path)
        try:
            for index in range(self.frame_count):
                frame = self.image.crop((index * fw, 0, index * fw + fw, fh))
                out = target.with_name(f"{target.stem}_{index}{target.suffix}")
                _save_image(frame, str(out))
        except Exception as exc:
            self.message("导出失败", str(exc), "error")
            return
        self._notice(i18n.tn("已导出 {0} 帧", self.frame_count, self.frame_count), SUCCESS)

    # ------------------------------------------------------------------ edit ops
    def _map_frames(self, operation) -> Image.Image | None:
        """逐帧执行变换并保持横向条带布局，使操作覆盖全部帧。"""
        if self.image is None:
            return None
        if self.frame_count <= 1:
            return operation(self.image)
        width, height = self._frame_size()
        frames = [
            operation(self.image.crop((index * width, 0, (index + 1) * width, height)))
            for index in range(self.frame_count)
        ]
        frame_width, frame_height = frames[0].size
        strip = Image.new("RGBA", (frame_width * self.frame_count, frame_height))
        for index, frame in enumerate(frames):
            strip.paste(frame, (index * frame_width, 0))
        return strip

    def rotate(self, degrees: int) -> None:
        if self.image is None:
            return
        mapping = {90: Image.ROTATE_90, 180: Image.ROTATE_180, 270: Image.ROTATE_270}
        if degrees not in mapping:
            return
        self._push_undo()
        self.image = self._map_frames(lambda frame: frame.transpose(mapping[degrees]))
        self.frame_strip.refresh(force=True)
        self.dirty = True
        self._update_title()
        self._update_status()
        self.fit_to_window()
        suffix = (i18n.tn("（全部 {0} 帧）", self.frame_count, self.frame_count)
                  if self.frame_count > 1 else "")
        self._notice(f"已旋转 {degrees}°{suffix}", SUCCESS)

    def flip(self, direction: str) -> None:
        if self.image is None:
            return
        method = Image.FLIP_LEFT_RIGHT if direction == "h" else Image.FLIP_TOP_BOTTOM
        self._push_undo()
        self.image = self._map_frames(lambda frame: frame.transpose(method))
        self.frame_strip.refresh(force=True)
        self.dirty = True
        self._update_title()
        self._update_status()
        self._schedule_render(0)
        suffix = (i18n.tn("（全部 {0} 帧）", self.frame_count, self.frame_count)
                  if self.frame_count > 1 else "")
        base = "已水平翻转" if direction == "h" else "已垂直翻转"
        self._notice(i18n.t(base) + suffix, SUCCESS)

    def _push_undo(self) -> None:
        if self.image is None:
            return
        self._undo_stack.append((
            self.image.copy(), self.frame_count, self.current_frame,
            self.dirty, self.path, self.info,
        ))
        self._trim_undo()
        self._sync_undo_hint()

    def _trim_undo(self) -> None:
        overflow = len(self._undo_stack) - MAX_UNDO
        if overflow > 0:
            del self._undo_stack[:overflow]

    def _sync_undo_hint(self) -> None:
        if not hasattr(self, "undo_hint"):
            return
        if self.image is not None and self._undo_stack:
            self.undo_hint.place(relx=0.5, rely=1.0, y=-14, anchor="s")
        else:
            self.undo_hint.place_forget()

    def undo(self) -> None:
        if not self._undo_stack:
            return
        image, frame_count, current_frame, dirty, path, info = self._undo_stack.pop()
        old_frame_size = self._frame_size()
        self.image = image
        self.frame_count = frame_count
        self.current_frame = min(current_frame, frame_count - 1)
        self.selected_frames = {self.current_frame}
        self._frame_anchor = self.current_frame
        self.dirty = dirty
        self.path = path
        self.info = info
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_status()
        self._update_title()
        if self._frame_size() != old_frame_size:
            self.fit_to_window()
        else:
            self._schedule_render(0)
        steps = len(self._undo_stack)
        self._notice(i18n.tn("已撤销（还可撤销 {0} 步）", steps, steps), SUCCESS)
        self._sync_undo_hint()

    def add_blank_frame(self, *, at_end: bool = False) -> None:
        """在当前帧之后插入一帧全透明帧；at_end=True 时追加到末尾。"""
        if self.image is None:
            return
        count = max(1, self.frame_count)
        insert_at = count if at_end else min(self.current_frame + 1, count)
        self.insert_blank_frame(insert_at)

    def insert_blank_frame(self, index: int) -> None:
        """在指定插入位置插入一帧全透明帧。"""
        if self.image is None:
            return
        width, height = self._frame_size()
        count = max(1, self.frame_count)
        insert_at = max(0, min(index, count))
        self._push_undo()
        blank = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        strip = Image.new("RGBA", (width * (count + 1), height))
        strip.paste(self.image.crop((0, 0, width * insert_at, height)), (0, 0))
        strip.paste(blank, (width * insert_at, 0))
        strip.paste(self.image.crop((width * insert_at, 0, width * count, height)),
                    (width * (insert_at + 1), 0))
        self.image = strip
        self.frame_count = count + 1
        self.current_frame = insert_at
        self.selected_frames = {insert_at}
        self._frame_anchor = insert_at
        self.dirty = True
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_title()
        self._update_status()
        self._schedule_render(0)
        self._notice(f"已插入空白帧（{self.current_frame + 1} / {self.frame_count}）", SUCCESS)

    def delete_current_frame(self) -> None:
        if len(self.selected_frames) > 1:
            self.delete_frames(sorted(self.selected_frames))
        else:
            self.delete_frame(self.current_frame)

    def delete_frame(self, index: int) -> None:
        """删除指定帧；仅剩一帧时不允许删除。"""
        if self.image is None:
            return
        if self.frame_count <= 1:
            self.message("无法删除帧", "当前文件只有一帧，无法删除。", "info")
            return
        index = max(0, min(index, self.frame_count - 1))
        self._push_undo()
        width, height = self._frame_size()
        count = self.frame_count
        strip = Image.new("RGBA", (width * (count - 1), height))
        strip.paste(self.image.crop((0, 0, width * index, height)), (0, 0))
        strip.paste(self.image.crop((width * (index + 1), 0, width * count, height)),
                    (width * index, 0))
        self.image = strip
        self.frame_count = count - 1
        self.current_frame = min(index, self.frame_count - 1)
        self.selected_frames = {self.current_frame}
        self._frame_anchor = self.current_frame
        self.dirty = True
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_title()
        self._update_status()
        self._schedule_render(0)
        self._notice(i18n.tn("已删除帧 {0}（剩余 {1} 帧）", self.frame_count,
                             index + 1, self.frame_count), SUCCESS)

    def delete_frames(self, indices: list[int]) -> None:
        """一次删除多帧（单条撤销记录）。"""
        if self.image is None:
            return
        count = self.frame_count
        targets = sorted({max(0, min(i, count - 1)) for i in indices})
        if not targets:
            return
        if count - len(targets) < 1:
            self.message("无法删除帧", "至少要保留一帧。", "info")
            return
        width, height = self._frame_size()
        self._push_undo()
        strip = Image.new("RGBA", (width * (count - len(targets)), height), (0, 0, 0, 0))
        cursor = 0
        for index in range(count):
            if index in targets:
                continue
            strip.paste(self.image.crop((width * index, 0, width * (index + 1), height)),
                        (width * cursor, 0))
            cursor += 1
        self.image = strip
        self.frame_count = count - len(targets)
        self.current_frame = min(targets[0], self.frame_count - 1)
        self.selected_frames = {self.current_frame}
        self._frame_anchor = self.current_frame
        self.dirty = True
        self._refresh_frame_ui()
        self._update_enabled_state()
        self._update_title()
        self._update_status()
        self._schedule_render(0)
        self._notice(i18n.tn("已删除 {0} 帧（剩余 {1} 帧）", len(targets),
                             len(targets), self.frame_count), SUCCESS)

    def _apply_to_current_frame(self, operation) -> bool:
        """只修改当前帧；单帧文件等同于修改整张图。"""
        if self.image is None:
            return False
        if self.frame_count <= 1:
            self.image = operation(self.image)
            return True
        width, height = self._frame_size()
        index = min(self.current_frame, self.frame_count - 1)
        box = (index * width, 0, index * width + width, height)
        frame = operation(self.image.crop(box))
        if frame.size != (width, height):
            return False
        self.image.paste(frame, (box[0], box[1]))
        return True

    def rotate_frame(self, degrees: int) -> None:
        if self.image is None:
            return
        mapping = {90: Image.ROTATE_90, 180: Image.ROTATE_180, 270: Image.ROTATE_270}
        if degrees not in mapping:
            return
        if self.frame_count > 1 and degrees in (90, 270):
            self.message(
                "无法只旋转当前帧",
                "多帧文件中 90° 旋转会改变单帧尺寸，无法只作用于一帧。\n"
                "请使用“变换”菜单旋转全部帧，或右键旋转 180°/翻转。",
                "info",
            )
            return
        before = self.image.size
        self._push_undo()
        if not self._apply_to_current_frame(lambda frame: frame.transpose(mapping[degrees])):
            return
        self.frame_strip.refresh(force=True)
        self.dirty = True
        self._update_title()
        self._update_status()
        if self.image.size != before:
            self.fit_to_window()
        else:
            self._schedule_render(0)
        suffix = i18n.t("当前帧" if self.frame_count > 1 else "图像")
        self._notice(i18n.t("已旋转{0} {1}°").format(suffix, degrees), SUCCESS)

    def flip_frame(self, direction: str) -> None:
        if self.image is None:
            return
        method = Image.FLIP_LEFT_RIGHT if direction == "h" else Image.FLIP_TOP_BOTTOM
        self._push_undo()
        if not self._apply_to_current_frame(lambda frame: frame.transpose(method)):
            return
        self.frame_strip.refresh(force=True)
        self.dirty = True
        self._update_title()
        self._update_status()
        self._schedule_render(0)
        suffix = i18n.t("当前帧" if self.frame_count > 1 else "图像")
        base = "已水平翻转" if direction == "h" else "已垂直翻转"
        self._notice(i18n.t(base) + suffix, SUCCESS)

    def open_hsv(self, frame_only: bool = False) -> None:
        if self.image is None:
            self.message("尚未加载图像", "请先打开精灵或导入一张图像。", "info")
            return
        if self._hsv_editor is not None:
            self._hsv_editor.lift()
            return
        self._hsv_editor = HsvEditor(self, frame_only=frame_only)

    def close(self) -> None:
        if not self._confirm_discard():
            return
        self._remove_drop_handler()
        self.root.destroy()

    def show_about(self) -> None:
        self.message(
            "关于 SpriteEdit",
            "SpriteEdit 2.0\n"
            "作者：七七\n\n"
            ".sprite 精灵编辑器：\n"
            "• 读取 SpA1 v31（RGBA）与 v61（DXT5）\n"
            "• 保存 v31 并自动生成 .lowend.sprite\n"
            "• 帧条带导入 / 导出、旋转、翻转、色相调整",
            "info",
        )


class HsvEditor(tk.Toplevel):
    def __init__(self, app: App, frame_only: bool = False):
        super().__init__(app.root)
        self.app = app
        self.base = app.image.copy()
        self.frame_only = frame_only and app.frame_count > 1
        self._start_state = (app.frame_count, app.current_frame, app.dirty)
        self._job = None
        self._committed = False

        self.title(i18n.t("色相 / 饱和度"))
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(app.root)
        self.withdraw()

        self.hue = tk.DoubleVar(value=50)
        self.sat = tk.DoubleVar(value=50)
        self.bright = tk.DoubleVar(value=50)

        body = tk.Frame(self, bg=BG, padx=24, pady=22)
        body.pack(fill="both", expand=True)
        TrLabel(body, text="色相 / 饱和度", bg=BG, fg=TEXT,
                 font=(app.display_font, 14, "bold"), anchor="w").pack(anchor="w")
        if self.frame_only:
            scope = "当前帧"
        elif app.frame_count > 1:
            scope = "全部帧"
        else:
            scope = "当前图像"
        TrLabel(body, text=i18n.t("实时预览，确认后应用到{0}。").format(i18n.t(scope)),
                bg=BG, fg=TEXT_SECONDARY,
                 font=(app.ui_font, 10), anchor="w").pack(anchor="w", pady=(4, 16))

        self._rows = {}
        for key, label, lo, hi in (
            ("hue", "色相", 0, 100),
            ("sat", "饱和度", 0, 100),
            ("bright", "亮度", 0, 100),
        ):
            row = tk.Frame(body, bg=BG)
            row.pack(fill="x", pady=6)
            TrLabel(row, text=label, bg=BG, fg=TEXT, width=7, anchor="w",
                     font=(app.ui_font, 10)).pack(side="left")
            scale = FlatSlider(row, getattr(self, key), from_=lo, to=hi,
                               command=lambda v, k=key: self._changed(k), width=190)
            scale.pack(side="left", padx=(4, 12))
            value_label = TrLabel(row, text="0", bg=BG, fg=TEXT_TERTIARY, width=6,
                                   anchor="e", font=(app.ui_font, 10))
            value_label.pack(side="left")
            self._rows[key] = value_label

        footer = tk.Frame(body, bg=BG)
        footer.pack(fill="x", pady=(18, 0))
        reset_btn = FluentButton(footer, "重置", self._reset, variant="subtle",
                                 font=(app.ui_font, 10), height=30, pad_x=10)
        reset_btn.pack(side="left")
        ok_btn = FluentButton(footer, "确定", self._ok, variant="accent",
                              font=(app.ui_font, 10), min_width=88)
        ok_btn.pack(side="right")
        cancel_btn = FluentButton(footer, "取消", self._cancel,
                                  font=(app.ui_font, 10), min_width=88)
        cancel_btn.pack(side="right", padx=(0, 8))

        self._update_labels()
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.update_idletasks()
        width = max(376, self.winfo_reqwidth())
        height = self.winfo_reqheight()
        x = app.root.winfo_rootx() + app.root.winfo_width() - width - 28
        y = app.root.winfo_rooty() + app.root.winfo_height() - height - 60
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        _apply_window_style(self, dark_title=True)
        self.deiconify()
        self.grab_set()
        self.focus_set()

    def _values(self):
        hue = (self.hue.get() - 50) / 100.0
        sat = self.sat.get() / 50.0
        bright = (self.bright.get() - 50) / 50.0
        return hue, sat, bright

    def _update_labels(self) -> None:
        hue, sat, bright = self._values()
        self._rows["hue"].configure(text=f"{hue * 100:+.0f}")
        self._rows["sat"].configure(text=f"{sat * 100:.0f}%")
        self._rows["bright"].configure(text=f"{bright * 100:+.0f}")

    def _reset(self) -> None:
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self.hue.set(50)
        self.sat.set(50)
        self.bright.set(50)
        self._update_labels()
        self._preview()

    def _changed(self, key: str) -> None:
        self._update_labels()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(40, self._preview)

    def _preview(self) -> None:
        self._job = None
        hue, sat, bright = self._values()
        try:
            if self.frame_only:
                width, height = self.app._frame_size()
                index = min(self.app.current_frame, self.app.frame_count - 1)
                box = (index * width, 0, index * width + width, height)
                result = self.base.copy()
                result.paste(_apply_hsv(self.base.crop(box), hue, sat, bright), (box[0], box[1]))
                self.app.image = result
            else:
                self.app.image = _apply_hsv(self.base, hue, sat, bright)
        except Exception:
            return
        self.app._schedule_render(0)

    def _ok(self) -> None:
        if self._job:
            self.after_cancel(self._job)
        self._preview()
        self.app.frame_strip.refresh(force=True)
        count, frame, dirty = self._start_state
        self.app._undo_stack.append((self.base.copy(), count, frame, dirty,
                                     self.app.path, self.app.info))
        self.app._trim_undo()
        self._committed = True
        self.app.dirty = True
        self.app._update_title()
        scope = "当前帧" if self.frame_only else ""
        self.app._notice(f"已应用色相 / 饱和度调整{scope}", SUCCESS)
        self._finish()

    def _cancel(self) -> None:
        if self._job:
            self.after_cancel(self._job)
        if not self._committed:
            self.app.image = self.base
            self.app.frame_strip.refresh(force=True)
            self.app._schedule_render(0)
        self._finish()

    def _finish(self) -> None:
        self.app._hsv_editor = None
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


class SaveProgress(tk.Toplevel):
    """大文件保存时的模态进度提示。"""

    BAR_WIDTH = 320
    BAR_HEIGHT = 6

    def __init__(self, app: "App", name: str):
        super().__init__(app.root)
        self.app = app
        self.withdraw()
        self.overrideredirect(True)
        self.configure(bg=BORDER)
        self.transient(app.root)
        self.attributes("-topmost", True)

        body = tk.Frame(self, bg=BG, padx=22, pady=18)
        body.pack(fill="both", expand=True, padx=1, pady=1)
        TrLabel(body, text=i18n.t("正在保存 {0}").format(name), bg=BG, fg=TEXT,
                 font=(app.ui_font, 10, "bold"), anchor="w",
                 wraplength=self.BAR_WIDTH).pack(fill="x")
        self._canvas = tk.Canvas(body, width=self.BAR_WIDTH, height=self.BAR_HEIGHT,
                                 bg=SURFACE_ALT, highlightthickness=0, bd=0)
        self._canvas.pack(fill="x", pady=(14, 0))
        self._bar = self._canvas.create_rectangle(
            0, 0, 0, self.BAR_HEIGHT, fill=ACCENT, outline="")

        self.update_idletasks()
        width = max(360, self.winfo_reqwidth())
        app._center(self, width, self.winfo_reqheight())
        self.deiconify()
        self.lift()
        self.grab_set()

    def set(self, fraction: float) -> None:
        fraction = max(0.0, min(1.0, fraction))
        width = self._canvas.winfo_width() or self.BAR_WIDTH
        self._canvas.coords(self._bar, 0, 0, width * fraction, self.BAR_HEIGHT)
        self.update_idletasks()

    def close(self) -> None:
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


def _settings_file() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SpriteEdit", "settings.json")


def _load_settings() -> dict:
    try:
        with open(_settings_file(), "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_settings(**updates) -> None:
    data = _load_settings()
    data.update(updates)
    path = _settings_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _load_recent() -> list[str]:
    data = _load_settings().get("recent")
    if not isinstance(data, list):
        return []
    result: list[str] = []
    for item in data:
        if isinstance(item, str) and item and item not in result:
            result.append(item)
    return result[:RECENT_LIMIT]


def _remember_recent(path: str) -> None:
    target = os.path.abspath(path)
    paths = [p for p in _load_recent()
             if os.path.normcase(p) != os.path.normcase(target)]
    paths.insert(0, target)
    _save_settings(recent=paths[:RECENT_LIMIT])


def _forget_recent(path: str) -> None:
    target = os.path.normcase(os.path.abspath(path))
    _save_settings(recent=[p for p in _load_recent()
                           if os.path.normcase(os.path.abspath(p)) != target])


def _load_theme_pref() -> str:
    name = _load_settings().get("theme", "amber")
    return name if name in THEMES else "amber"


def _save_theme_pref(name: str) -> None:
    _save_settings(theme=name)


def _load_language_pref() -> str:
    value = _load_settings().get("language")
    if value in i18n.LANGUAGES:
        return value
    # 首次启动（或旧版本写入的 system）按系统语言选择，非中/英/韩系统回落中文
    detected = i18n.system_language()
    _save_settings(language=detected)
    return detected


def run(initial_file: str | None = None) -> None:
    _enable_dpi_awareness()
    i18n.set_language(_load_language_pref())
    apply_theme(_load_theme_pref())
    root = tk.Tk()
    app = App(root)
    if initial_file:
        root.after(60, lambda: app.open_sprite(initial_file))
    root.mainloop()
