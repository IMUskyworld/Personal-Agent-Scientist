"""Interface language (default Chinese, optional English): resolution and tiny text helper."""

from __future__ import annotations

import os
from collections.abc import Mapping

DEFAULT_LANGUAGE = "zh"
SUPPORTED_LANGUAGES = ("zh", "en")
LANG_ENV = "LABLOOP_LANG"

_ALIASES = {
    "zh": "zh",
    "zh-cn": "zh",
    "zh_cn": "zh",
    "zh-hans": "zh",
    "cn": "zh",
    "chinese": "zh",
    "中文": "zh",
    "en": "en",
    "en-us": "en",
    "en_us": "en",
    "en-gb": "en",
    "english": "en",
    "英文": "en",
}


def normalize_language(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip().lower().replace("_", "-")
    if not text:
        return None
    return _ALIASES.get(text)


def env_language(env: Mapping[str, str] | None = None) -> str | None:
    source = os.environ if env is None else env
    return normalize_language(source.get(LANG_ENV))


_current: str = DEFAULT_LANGUAGE


def get_language() -> str:
    return _current


def set_language(language: object = None) -> str:
    global _current
    _current = normalize_language(language) or env_language() or DEFAULT_LANGUAGE
    return _current


def resolve_language(
    *,
    cli: object = None,
    config: object = None,
    env: Mapping[str, str] | None = None,
) -> str:
    source = os.environ if env is None else env
    for candidate in (cli, source.get(LANG_ENV), config):
        normalized = normalize_language(candidate)
        if normalized is not None:
            return normalized
    return DEFAULT_LANGUAGE


def L(zh: str, en: str, *, lang: str | None = None) -> str:
    """Return the Chinese or English string for the active (or explicit) language."""
    active = (normalize_language(lang) if lang is not None else None) or _current
    return en if active == "en" else zh


def html_lang(lang: str | None = None) -> str:
    return "en" if L("zh", "en", lang=lang) == "en" else "zh-CN"
