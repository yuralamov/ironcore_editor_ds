"""Проверка, что write_icmap пишет ВСЕ секции, которые умеет читать load_icmap."""
import numpy as np

from core.domain.layers import ObstacleBox, SurfaceZone, VegetationZone
from core.domain.map_model import IronCoreMap
from core.domain.tactical import CapturePoint, TacticalBase, TacticalSpawn
from core.exporters.icmap_reader import read_icmap
from core.exporters.icmap_writer import write_icmap
from core.terrain.smoothing import smooth_shorelines

EXPECTED_SECTIONS = (
    "[META]", "[TACTICAL]", "[SURFACES]", "[SURFACES_WINTER]",
    "[OBSTACLES]", "[VEGETATION]", "[TACTICAL_SYMBOLS]", "[HEIGHTMAP]",
)


def _populate_map():
    m = IronCoreMap(name="AllSections", half_width_m=500, half_height_m=500, height_step_m=25)
    m.bases = [TacticalBase("ALPHA", -400, -50, -300, 50)]
    m.spawns = [TacticalSpawn("ALPHA", -350, 0, 90.0)]
    m.capture_points = [CapturePoint(1, 100, 100, 20)]
    m.surfaces = [
        SurfaceZone(2, -100, -5, 100, 5),
        SurfaceZone(4, -50, -50, 50, 50),
    ]
    m.obstacles = [ObstacleBox("brick_house", 50, 50, 14, 22, 8, 0, 180, 1)]
    m.vegetation = [VegetationZone("pine_forest", 0, 0, 80, 50, 0.8)]
    return m


def test_writer_emits_all_sections(tmp_path):
    m = _populate_map()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "all.icmap"
    write_icmap(str(path), m, smoothed)

    content = path.read_text()
    for section in EXPECTED_SECTIONS:
        assert section in content, f"секция {section} отсутствует в map.icmap"


def test_surfaces_survive_roundtrip(tmp_path):
    m = _populate_map()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "surfaces.icmap"
    write_icmap(str(path), m, smoothed)

    loaded = read_icmap(str(path))
    assert len(loaded.surfaces) == 2
    types = sorted(s.surface_type for s in loaded.surfaces)
    assert types == [2, 4]

    asphalt = next(s for s in loaded.surfaces if s.surface_type == 2)
    assert abs(asphalt.min_x_m - (-100.0)) < 0.001
    assert abs(asphalt.max_x_m - 100.0) < 0.001


def test_obstacles_13_columns_with_state(tmp_path):
    """[OBSTACLES] v2 — 13 колонок: state, health_pct, ruins_spawn_delay_sec."""
    from core.domain.layers import ObstacleBox
    m = IronCoreMap(name="O13", half_width_m=500, half_height_m=500, height_step_m=25)
    obs = ObstacleBox("brick_house", 100.0, 100.0, 14, 22, 8, 45.0, 180, 1,
                     state=1, health_pct=50, ruins_spawn_delay_sec=5)
    m.obstacles.append(obs)
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "o13.icmap"
    write_icmap(str(path), m, smoothed)

    loaded = read_icmap(str(path))
    o = loaded.obstacles[0]
    assert o.state == 1
    assert o.health_pct == 50
    assert o.ruins_spawn_delay_sec == 5
