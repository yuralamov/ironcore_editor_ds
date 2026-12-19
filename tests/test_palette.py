"""PrimitivePalette: сборка из presets, поиск."""
from ui.tools.palette import PaletteItem, PrimitivePalette, find_item


def test_default_palette_contains_all_categories():
    pal = PrimitivePalette.default()
    assert len(pal.surfaces) >= 3
    assert len(pal.obstacles) >= 5
    assert len(pal.vegetation) >= 3
    assert len(pal.symbols) == 5
    assert len(pal.brush_modes) >= 5


def test_find_item():
    pal = PrimitivePalette.default()
    item = find_item(pal.obstacles, "brick_house")
    assert item is not None
    assert item.data == "brick_house"
    assert item.label
    assert item.label != "brick_house"
    assert item.label != "obstacle.brick_house"


def test_palette_labels_are_localized():
    pal = PrimitivePalette.default()
    for items, prefix in (
        (pal.obstacles, "obstacle"),
        (pal.vegetation, "vegetation"),
        (pal.symbols, "symbol"),
    ):
        for item in items:
            assert item.label
            assert not item.label.startswith(f"{prefix}.")


def test_find_item_missing_returns_none():
    pal = PrimitivePalette.default()
    assert find_item(pal.symbols, "nonexistent") is None
