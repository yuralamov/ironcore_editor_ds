"""MapViewport3D.set_active_texture сохраняет tile_size из bundle."""
import pytest


def test_set_active_texture_stores_tile_size(tmp_path, monkeypatch):
    """При смене bundle tile_size_m передаётся в _active_tile_size."""
    from core.domain import texture_presets as tp
    import json

    # Подготовить фейковый tool_dir
    tool_dir = tmp_path / "terrain_grass"
    tool_dir.mkdir()
    (tool_dir / "preset.json").write_text(json.dumps({
        "surface_type": 1,
        "items": {
            "coarse": {"display_name": "Coarse", "tile_size_m": 12.0},
        },
    }))
    bundle = tool_dir / "coarse"
    bundle.mkdir()
    (bundle / "albedo.png").write_bytes(b"\x89PNG")

    tp.load_all(tmp_path)

    from ui.viewport.gl.viewport import MapViewport3D
    from core.domain.map_model import IronCoreMap

    m = IronCoreMap(name="T", half_width_m=100, half_height_m=100)
    v = MapViewport3D(m)
    try:
        v.set_active_texture(1, "coarse")
        assert v._active_tile_size == 12.0
    finally:
        v.shutdown()


def test_set_active_texture_fallback_when_no_bundle():
    """Если bundle нет — tile_size = 8.0 по умолчанию."""
    from ui.viewport.gl.viewport import MapViewport3D
    from core.domain.map_model import IronCoreMap

    m = IronCoreMap(name="T", half_width_m=100, half_height_m=100)
    v = MapViewport3D(m)
    try:
        v.set_active_texture(99, "nonexistent")   # surface_type 99 не существует
        assert v._active_tile_size == 8.0
    finally:
        v.shutdown()
