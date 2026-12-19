"""surface_mask.bin: заголовок ICSM, коды воды/льда/грунтов."""
import struct

import numpy as np

from core.domain.constants import (
    FORD_DEPTH_LIMIT_M,
    SURFACE_DEEP_WATER,
    SURFACE_DIRT_ROAD,
    SURFACE_ICE,
    SURFACE_SHALLOW_FORD,
)
from core.domain.map_model import IronCoreMap
from core.exporters.mask_bin import build_surface_mask, save_surface_mask_bin
from core.terrain.smoothing import smooth_shorelines


def _make_map_with_river(season="SUMMER"):
    m = IronCoreMap(name="T", half_width_m=250, half_height_m=250, height_step_m=25)
    m.season = season
    m.heightmap[:] = 3.0
    m.heightmap[10, :] = -3.0
    return m


def test_header_magic_and_dims(tmp_path):
    m = _make_map_with_river()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    mask, step_m = build_surface_mask(m, smoothed, step_m=5)
    path = tmp_path / "mask.bin"
    save_surface_mask_bin(str(path), mask, step_m)

    data = path.read_bytes()
    assert len(data) >= 16
    magic, cols, rows, step_mm = struct.unpack("<4sIII", data[:16])
    assert magic == b"ICSM"
    assert step_mm == 5000
    assert cols == mask.shape[1]
    assert rows == mask.shape[0]
    assert len(data) == 16 + rows * cols


def test_summer_water_codes_present():
    m = _make_map_with_river(season="SUMMER")
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    mask, _ = build_surface_mask(m, smoothed, step_m=5)
    assert np.any(mask == SURFACE_DEEP_WATER)


def test_winter_water_becomes_ice():
    m = _make_map_with_river(season="WINTER")
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    mask, _ = build_surface_mask(m, smoothed, step_m=5)
    assert np.any(mask == SURFACE_ICE), "зимой должна быть вода → лёд (9)"
    assert not np.any(mask == SURFACE_DIRT_ROAD)
    assert not np.any(mask == SURFACE_SHALLOW_FORD)


def test_ford_vs_deep_water():
    m = IronCoreMap(name="T", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.heightmap[8, :] = -0.8
    m.heightmap[12, :] = (FORD_DEPTH_LIMIT_M - 0.5)

    mask, _ = build_surface_mask(m, m.heightmap, step_m=5)
    assert np.any(mask == SURFACE_SHALLOW_FORD)
    assert np.any(mask == SURFACE_DEEP_WATER)


def test_surfaces_override_water():
    from core.domain.layers import SurfaceZone

    m = IronCoreMap(name="T", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.heightmap[10, :] = -3.0
    m.surfaces.append(SurfaceZone(2, -100, -10, 100, 10))

    mask, _ = build_surface_mask(m, m.heightmap, step_m=5)
    c_center = mask.shape[1] // 2
    r_center = mask.shape[0] // 2
    assert mask[r_center, c_center] == 2
