"""[VEGETATION]: реальный asset_id + ненулевой seed."""
from core.domain.layers import VegetationZone
from core.domain.map_model import IronCoreMap
from core.exporters.icmap_writer import format_icmap
from core.terrain.smoothing import smooth_shorelines


def test_legacy_pine_forest_becomes_pine_tree_thick():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    m.vegetation.append(VegetationZone("pine_forest", 0.0, 0.0, 100.0, 50, 0.8))
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    out = format_icmap(m, smoothed)
    assert "pine_tree_thick," in out
    assert "pine_forest," not in out


def test_seed_generated_when_zero():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    m.vegetation.append(VegetationZone("pine_tree_thick", 100.0, 200.0, 80.0, 50, 0.7, seed=0))
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    out = format_icmap(m, smoothed)
    lines = out.splitlines()
    veg_lines = []
    in_veg = False
    for ln in lines:
        if ln.startswith("[VEGETATION]"):
            in_veg = True
            continue
        if in_veg and ln.startswith("["):
            break
        if in_veg and ln and not ln.startswith("#"):
            veg_lines.append(ln)
    assert len(veg_lines) == 1
    parts = veg_lines[0].split(",")
    seed = int(parts[5])
    assert seed != 0


def test_seed_is_deterministic():
    def _seed_from(m):
        s = smooth_shorelines(m.heightmap, 25.0)
        out = format_icmap(m, s)
        in_veg = False
        for ln in out.splitlines():
            if ln.startswith("[VEGETATION]"):
                in_veg = True
                continue
            if in_veg and ln.startswith("["):
                break
            if in_veg and ln and not ln.startswith("#"):
                return int(ln.split(",")[5])
        return None

    m1 = IronCoreMap(name="A", half_width_m=500, half_height_m=500)
    m1.vegetation.append(VegetationZone("pine_tree_thick", 100.0, 200.0, 80.0, 50, 0.7))
    m2 = IronCoreMap(name="B", half_width_m=500, half_height_m=500)
    m2.vegetation.append(VegetationZone("pine_tree_thick", 100.0, 200.0, 80.0, 50, 0.7))

    assert _seed_from(m1) == _seed_from(m2)


def test_different_coords_different_seed():
    def _seed_from(m):
        s = smooth_shorelines(m.heightmap, 25.0)
        out = format_icmap(m, s)
        in_veg = False
        for ln in out.splitlines():
            if ln.startswith("[VEGETATION]"):
                in_veg = True
                continue
            if in_veg and ln.startswith("["):
                break
            if in_veg and ln and not ln.startswith("#"):
                return int(ln.split(",")[5])
        return None

    m1 = IronCoreMap(name="A", half_width_m=500, half_height_m=500)
    m1.vegetation.append(VegetationZone("pine_tree_thick", 100.0, 100.0, 80.0, 50, 0.7))
    m2 = IronCoreMap(name="B", half_width_m=500, half_height_m=500)
    m2.vegetation.append(VegetationZone("pine_tree_thick", 200.0, 300.0, 80.0, 50, 0.7))

    assert _seed_from(m1) != _seed_from(m2)
