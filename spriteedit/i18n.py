"""界面多语言支持。

用法：
    import i18n
    i18n.set_language("en")
    label = i18n.t("保存")

动态文案用 {0} {1} 占位，调用方格式化：
    i18n.t("帧 {0} / {1}").format(current + 1, count)

各语言词表放在同目录的 locale_<code>.py 中，结构为：
    EXACT = {"中文原文": "译文"}
    TEMPLATES = [("中文模板 {0}", "译文 {0}")]
"""

from __future__ import annotations

import ctypes
import re

import locale_de
import locale_en
import locale_es
import locale_fr
import locale_ja
import locale_ko
import locale_pl
import locale_pt
import locale_ru
import locale_tr
import locale_zh_tw

LANGUAGES = {
    "zh": "简体中文",
    "zh-TW": "繁體中文",
    "en": "English",
    "ja": "日本語",
    "ko": "한국어",
    "ru": "Русский",
    "es": "Español",
    "pt": "Português (Brasil)",
    "fr": "Français",
    "de": "Deutsch",
    "pl": "Polski",
    "tr": "Türkçe",
}
DEFAULT = "zh"

_LOCALES = {
    "zh-TW": (locale_zh_tw.EXACT, locale_zh_tw.TEMPLATES, {}),
    "en": (locale_en.EXACT, locale_en.TEMPLATES, getattr(locale_en, "PLURAL", {})),
    "ja": (locale_ja.EXACT, locale_ja.TEMPLATES, {}),
    "ko": (locale_ko.EXACT, locale_ko.TEMPLATES, {}),
    "ru": (locale_ru.EXACT, locale_ru.TEMPLATES, getattr(locale_ru, "PLURAL", {})),
    "es": (locale_es.EXACT, locale_es.TEMPLATES, getattr(locale_es, "PLURAL", {})),
    "pt": (locale_pt.EXACT, locale_pt.TEMPLATES, getattr(locale_pt, "PLURAL", {})),
    "fr": (locale_fr.EXACT, locale_fr.TEMPLATES, getattr(locale_fr, "PLURAL", {})),
    "de": (locale_de.EXACT, locale_de.TEMPLATES, getattr(locale_de, "PLURAL", {})),
    "pl": (locale_pl.EXACT, locale_pl.TEMPLATES, getattr(locale_pl, "PLURAL", {})),
    "tr": (locale_tr.EXACT, locale_tr.TEMPLATES, {}),
}

_current = DEFAULT

# Windows 主语言 ID → 语言代码
_WIN_LANG = {
    0x09: "en",
    0x0A: "es",
    0x0C: "fr",
    0x07: "de",
    0x11: "ja",
    0x12: "ko",
    0x15: "pl",
    0x16: "pt",
    0x19: "ru",
    0x1F: "tr",
}


def system_language() -> str:
    """按系统界面语言返回受支持的语言代码；其他语言回落到简体中文。"""
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except Exception:
        return DEFAULT
    primary = lang_id & 0x3FF
    if primary == 0x04:
        sub = (lang_id >> 10) & 0x3F
        return "zh-TW" if sub == 0x01 else "zh"
    return _WIN_LANG.get(primary, DEFAULT)


def get_language() -> str:
    return _current


def set_language(code: str) -> None:
    global _current
    _current = code if code in LANGUAGES else DEFAULT


_SLOT = re.compile(r"\{(\d+)\}")


def _match(pattern: str, target: str, text: str) -> str | None:
    parts = _SLOT.split(pattern)
    literals = parts[0::2]
    if len(literals) == 1:
        return None
    regex = "^" + "(.+?)".join(re.escape(p) for p in literals) + "$"
    found = re.match(regex, text, re.S)
    if not found:
        return None
    return _SLOT.sub(lambda m: found.group(int(m.group(1)) + 1), target)


def _plural_category(lang: str, n: int) -> str:
    """按语言的复数规则返回 one / few / many / other。"""
    if lang == "ru":
        if n % 10 == 1 and n % 100 != 11:
            return "one"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "few"
        return "many"
    if lang == "pl":
        if n == 1:
            return "one"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "few"
        return "many"
    if lang in ("fr", "pt"):
        return "one" if n in (0, 1) else "other"
    return "one" if n == 1 else "other"


def tn(text: str, n: int, *args) -> str:
    """按数量 n 选择单复数形态并格式化；无形态数据时回退 t()。

    用法：i18n.tn("已粘贴 {0} 帧", count, count)
    """
    locale = _LOCALES.get(_current)
    if locale is None or _current == DEFAULT:
        return text.format(*args)
    forms = locale[2].get(text)
    if forms:
        form = forms.get(_plural_category(_current, n)) or forms.get("other") \
            or forms.get("many") or forms.get("one")
        if form:
            return form.format(*args)
    return t(text).format(*args)


def t(text: str) -> str:
    """翻译静态文案或带数字的整句；未命中时原样返回。"""
    if not text or _current == DEFAULT:
        return text
    locale = _LOCALES.get(_current)
    if locale is None:
        return text
    hit = locale[0].get(text)
    if hit is not None:
        return hit
    for zh, target in locale[1]:
        out = _match(zh, target, text)
        if out is not None:
            return out
    return text
