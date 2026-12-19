"""surface_fill_presets: скан preset.json → пресеты, fallback, ссылки."""
import json

from core.domain import surface_fill_presets as sfp


def _make_fill(tmp_path, items, existing_bundles=None):
    fill = tmp_path / "surface_fill"
    fill.mkdir(parents=True, exist_ok=True)
    (fill / "preset.json").write_text(json.dumps({"items": items}))
    for rel, has_albedo in (existing_bundles or {}).items():
        d = tmp_path / rel
        d.mkdir(parents=True, exist_ok=True)
        if has_albedo:
            (d / "albedo.png").write_bytes(b"\x89PNG")
    return fill


def test_load_valid_preset(tmp_path):
    root = _make_fill(
        tmp_path,
        {"meadow": {"display_name": "Луг", "bundle_path": "terrain_grass/grass_ground_2k",
                    "surface_type": 1, "tile_size_m": 8.0}},
        existing_bundles={"terrain_grass/grass_ground_2k": True},
    )
    sfp.load_all(root)
    presets = sfp.list_presets()
    assert len(presets) == 1
    p = presets[0]
    assert p.key == "meadow"
    assert p.surface_type == 1
    assert p.tile_size_m == 8.0


def test_skip_preset_without_albedo(tmp_path):
    root = _make_fill(
        tmp_path,
        {"broken": {"display_name": "Битый", "bundle_path": "terrain_grass/no_albedo",
                    "surface_type": 1}},
        existing_bundles={"terrain_grass/no_albedo": False},
    )
    sfp.load_all(root)
    assert sfp.list_presets() == []


def test_skip_preset_missing_folder(tmp_path):
    root = _make_fill(
        tmp_path,
        {"gone": {"display_name": "Пропал", "bundle_path": "terrain_grass/nonexistent",
                  "surface_type": 1}},
    )
    sfp.load_all(root)
    assert sfp.list_presets() == []


def test_local_surface_fill_bundle(tmp_path):
    root = _make_fill(
        tmp_path,
        {"special": {"display_name": "Особый", "bundle_path": "surface_fill/special",
                     "surface_type": 9, "tile_size_m": 4.0}},
        existing_bundles={"surface_fill/special": True},
    )
    sfp.load_all(root)
    presets = sfp.list_presets()
    assert len(presets) == 1
    assert presets[0].surface_type == 9
    assert presets[0].tile_size_m == 4.0


def test_get_preset_by_key(tmp_path):
    root = _make_fill(
        tmp_path,
        {"a": {"display_name": "A", "bundle_path": "terrain_grass/a", "surface_type": 1},
         "b": {"display_name": "B", "bundle_path": "terrain_grass/b", "surface_type": 3}},
        existing_bundles={"terrain_grass/a": True, "terrain_grass/b": True},
    )
    sfp.load_all(root)
    assert sfp.get_preset("a").display_name == "A"
    assert sfp.get_preset("b").surface_type == 3
    assert sfp.get_preset("nonexistent") is None
