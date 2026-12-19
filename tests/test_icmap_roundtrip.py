"""Roundtrip: write -> read. Все поля контракта сохраняются."""
import numpy as np
import pytest

from core.domain.layers import ObstacleBox, SurfaceZone, VegetationZone
from core.domain.map_model import IronCoreMap
from core.domain.tactical import CapturePoint
from core.exporters.icmap_reader import read_icmap
from core.exporters.icmap_writer import write_icmap
from core.terrain.smoothing import smooth_shorelines


def test_icmap_roundtrip(tmp_path):
    m = IronCoreMap(name="Roundtrip", half_width_m=500, half_height_m=500, height_step_m=25)
    m.heightmap[:] = 2.5
    m.heightmap[10, :] = -2.0
    m.obstacles.append(ObstacleBox("brick_house", 100.0, 100.0, 14.0, 22.0, 8.0, 45.0, 180, 1))
    m.obstacles.append(ObstacleBox("granite_rock", -200.0, -150.0, 12.0, 14.0, 5.0, 0.0, 999, 0))
    m.vegetation.append(VegetationZone("pine_forest", 0.0, 0.0, 100.0, 55, 0.85))
    m.surfaces.append(SurfaceZone(2, -100.0, -5.0, 100.0, 5.0))
    m.capture_points.append(CapturePoint(1, 50.0, 50.0, 25.0))

    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "test.icmap")
    write_icmap(path, m, smoothed)

    loaded = read_icmap(path)

    assert loaded.name == "Roundtrip"
    assert loaded.half_width_m == 500
    assert loaded.half_height_m == 500
    assert len(loaded.obstacles) == 2
    assert len(loaded.vegetation) == 1
    assert len(loaded.surfaces) == 1
    assert len(loaded.capture_points) == 1

    obs = {o.asset_id: o for o in loaded.obstacles}
    assert abs(obs["brick_house"].yaw_deg - 45.0) < 0.01
    assert obs["granite_rock"].wall_armor_mm == 999
    assert obs["granite_rock"].destructible == 0

    assert np.allclose(loaded.heightmap, smoothed, atol=0.001)


def test_icmap_obstacles_sorted_by_sector(tmp_path):
    m = IronCoreMap(name="Sort", half_width_m=1000, half_height_m=1000, height_step_m=25)
    m.obstacles = [
        ObstacleBox("brick_house", 800.0, 800.0, 14, 22, 8),
        ObstacleBox("brick_house", -800.0, -800.0, 14, 22, 8),
        ObstacleBox("brick_house", 0.0, 0.0, 14, 22, 8),
    ]
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "sorted.icmap"
    write_icmap(str(path), m, smoothed)

    content = path.read_text()
    in_obs = False
    sector_ids = []
    for line in content.splitlines():
        if line.strip() == "[OBSTACLES]":
            in_obs = True
            continue
        if in_obs and line.startswith("["):
            break
        if in_obs and line and not line.startswith("#"):
            sector_ids.append(int(line.split(",")[0]))

    assert sector_ids == sorted(sector_ids)
