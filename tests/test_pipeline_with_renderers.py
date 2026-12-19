"""map_compiler: с автопоиском рендереров и без них."""
import os

from core.domain.layers import SurfaceZone
from core.domain.map_model import IronCoreMap
from core.pipeline.map_compiler import compile_map_bundle


def _make_map(name="Full"):
    m = IronCoreMap(name=name, half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.heightmap[10, :] = -2.0
    m.surfaces.append(SurfaceZone(2, -50, -5, 50, 5))
    return m


def test_compile_with_auto_renderers(tmp_path):
    m = _make_map("AutoFull")
    out = compile_map_bundle(m, base_dir=str(tmp_path))
    files = set(os.listdir(out))
    assert "map.icmap" in files
    assert "surface_mask.bin" in files
    assert "splat_map.png" in files
    assert "tactical_2d.png" in files


def test_compile_without_renderers(tmp_path):
    """renderers={} — только icmap + mask, PNG пропускаются + 2 warning."""
    import warnings
    m = _make_map("CoreOnly")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = compile_map_bundle(m, base_dir=str(tmp_path), renderers={})
    files = set(os.listdir(out))
    assert "map.icmap" in files
    assert "surface_mask.bin" in files
    assert "splat_map.png" not in files
    assert "tactical_2d.png" not in files

    runtime_warns = [w for w in caught if issubclass(w.category, RuntimeWarning)]
    assert len(runtime_warns) == 2
    messages = " ".join(str(w.message) for w in runtime_warns)
    assert "splat_map.png" in messages
    assert "tactical_2d.png" in messages
