"""i18n: load, t, fallback, format kwargs."""
from core.i18n import load, t, _translations


def test_load_ru_and_translate():
    load("ru")
    assert t("tool.select") == "Выделение / Перемещение"
    assert t("brush_mode.RAISE") == "Поднять высоту"


def test_missing_key_returns_key():
    load("ru")
    assert t("nonexistent.key") == "nonexistent.key"


def test_format_kwargs():
    load("ru")
    _translations["test.greeting"] = "Привет, {name}!"
    try:
        assert t("test.greeting", name="Танкист") == "Привет, Танкист!"
        assert t("test.greeting") == "Привет, {name}!"
    finally:
        _translations.pop("test.greeting", None)
