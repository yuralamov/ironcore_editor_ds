"""Простая локализация: t("key") + JSON-файлы core/i18n/<lang>.json.

ВАЖНО: load() обновляет _translations IN-PLACE (clear + update),
не пересоздаёт dict. Иначе внешние ссылки на _translations теряются
(например, в тестах, если кто-то делает `from core.i18n import _translations`).
"""
import json
from pathlib import Path
from typing import Dict

_current_lang = "en"
_translations: Dict[str, str] = {}


def load(lang: str = "ru") -> None:
    global _current_lang
    base = Path(__file__).parent
    path = base / f"{lang}.json"
    if not path.exists():
        path = base / "en.json"
        lang = "en"
    _current_lang = lang
    _translations.clear()
    if not path.exists():
        return
    try:
        with open(path, encoding="utf-8") as f:
            _translations.update(json.load(f))
    except (json.JSONDecodeError, OSError):
        pass


def t(key: str, **kwargs) -> str:
    s = _translations.get(key, key)
    if kwargs:
        try:
            s = s.format(**kwargs)
        except (KeyError, IndexError):
            pass
    return s


def current_language() -> str:
    return _current_lang


def available_keys() -> list:
    return sorted(_translations.keys())
