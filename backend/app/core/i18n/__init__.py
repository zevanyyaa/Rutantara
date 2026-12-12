"""Internasionalisasi ringan (default Bahasa Indonesia)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_LOCALES = Path(__file__).resolve().parent


@lru_cache
def load_locale(lang: str = "id") -> dict[str, str]:
    fp = _LOCALES / f"{lang}.json"
    if not fp.exists():
        fp = _LOCALES / "id.json"
    with fp.open(encoding="utf-8") as f:
        return json.load(f)


def t(key: str, lang: str = "id", **kwargs: object) -> str:
    strings = load_locale(lang)
    template = strings.get(key, key)
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return template
