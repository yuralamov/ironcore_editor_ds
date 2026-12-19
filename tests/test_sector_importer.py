"""Импорт сектора: геометрия, реки, дороги, здания, леса.

Регрессия: река создаётся в heightmap и smooth_shorelines НЕ заливает её.
"""
import json

import numpy as np
import pytest

from core.importers import net, sector
from core.terrain.smoothing import smooth_shorelines


@pytest.fixture(autouse=True)
def _reset_http():
    yield
    net.set_http_client(None)


def _mock_full_osm():
    return {
        "elements": [
            # Река через центр
            {"type": "node", "id": 1, "lat": 54.000, "lon": 23.999},
            {"type": "node", "id": 2, "lat": 54.000, "lon": 24.000},
            {"type": "node", "id": 3, "lat": 54.000, "lon": 24.001},
            {"type": "way", "id": 10, "nodes": [1, 2, 3], "tags": {"waterway": "river"}},
            # Дорога
            {"type": "node", "id": 4, "lat": 54.003, "lon": 23.998},
            {"type": "node", "id": 5, "lat": 54.003, "lon": 24.002},
            {"type": "way", "id": 20, "nodes": [4, 5], "tags": {"highway": "secondary"}},
            # Здание
            {"type": "node", "id": 6, "lat": 53.9980, "lon": 23.999},
            {"type": "node", "id": 7, "lat": 53.9980, "lon": 24.000},
            {"type": "node", "id": 8, "lat": 53.9985, "lon": 24.000},
            {"type": "node", "id": 9, "lat": 53.9985, "lon": 23.999},
            {"type": "way", "id": 30, "nodes": [6, 7, 8, 9],
             "tags": {"building": "brick_house"}},
            # Лес (замкнутый полигон)
            {"type": "node", "id": 11, "lat": 53.996, "lon": 23.996},
            {"type": "node", "id": 12, "lat": 53.996, "lon": 23.999},
            {"type": "node", "id": 13, "lat": 53.998, "lon": 23.999},
            {"type": "node", "id": 14, "lat": 53.998, "lon": 23.996},
            {"type": "way", "id": 40, "nodes": [11, 12, 13, 14],
             "tags": {"landuse": "forest"}},
        ]
    }


def _install_full_mock(osm_payload=None):
    payload = osm_payload if osm_payload is not None else _mock_full_osm()

    def mock(url, body, headers):
        if "opentopodata" in url:
            n = url.count("|") + 1 if "locations=" in url else 0
            return json.dumps({"results": [{"elevation": 100.0}] * n}).encode("utf-8")
        if "overpass" in url or "api/interpreter" in url:
            return json.dumps(payload).encode("utf-8")
        raise IOError(f"unexpected URL: {url}")

    net.set_http_client(mock)


def test_latlon_to_local_zero_at_center():
    x, y = sector.latlon_to_local_m(54.0, 24.0, 54.0, 24.0)
    assert x == pytest.approx(0.0)
    assert y == pytest.approx(0.0)


def test_latlon_to_local_y_is_north():
    x, y = sector.latlon_to_local_m(54.001, 24.001, 54.0, 24.0)
    assert y > 0
    assert x > 0


def test_oriented_bbox_pca_horizontal_rectangle():
    pts = [(-10, -5), (10, -5), (10, 5), (-10, 5)]
    cx, cy, w, l, yaw = sector.oriented_bbox_pca(pts)
    assert cx == pytest.approx(0.0)
    assert cy == pytest.approx(0.0)
    assert w == pytest.approx(20.0, abs=0.1)
    assert l == pytest.approx(10.0, abs=0.1)
    assert yaw == pytest.approx(0.0, abs=1.0)


def test_oriented_bbox_pca_vertical_rectangle():
    pts = [(-5, -10), (5, -10), (5, 10), (-5, 10)]
    cx, cy, w, l, yaw = sector.oriented_bbox_pca(pts)
    assert w == pytest.approx(20.0, abs=0.1)
    assert l == pytest.approx(10.0, abs=0.1)
    assert yaw == pytest.approx(90.0, abs=1.0)


def test_oriented_bbox_pca_yaw_deterministic():
    pts = [(-15, -4), (15, -4), (15, 4), (-15, 4)]
    _, _, _, _, yaw1 = sector.oriented_bbox_pca(pts)
    _, _, _, _, yaw2 = sector.oriented_bbox_pca(pts)
    assert yaw1 == yaw2


def test_full_import_produces_all_layers():
    _install_full_mock()
    m = sector.import_osm_sector(54.0, 24.0, "TestSector", half_size_m=500)
    assert len(m.surfaces) > 0
    assert len(m.obstacles) >= 1
    assert len(m.vegetation) >= 1
    assert {s.surface_type for s in m.surfaces} == {2}
    # Лес — реальный asset_id из env_objects.json (не "pine_forest")
    for v in m.vegetation:
        assert v.asset_id == "pine_tree_thick"


def test_import_river_creates_water_in_heightmap():
    _install_full_mock()
    m = sector.import_osm_sector(54.0, 24.0, "TestRiver", half_size_m=500)
    rows, cols = m.heightmap.shape
    r_center = rows // 2
    row = m.heightmap[r_center, :]
    assert np.any(row < 0)
    assert m.heightmap[0, 0] >= 0


def test_river_not_filled_by_smoothing_after_import():
    _install_full_mock()
    m = sector.import_osm_sector(54.0, 24.0, "TestRiverSmooth", half_size_m=500)
    original = m.heightmap.copy()
    water_before = int(np.sum(original < 0))
    assert water_before > 0

    smoothed = smooth_shorelines(original, step_m=25.0, iterations=4)
    assert int(np.sum(smoothed < 0)) >= water_before
    assert float(np.min(smoothed)) <= float(np.min(original)) + 1e-3


def test_import_does_not_mutate_previous_map():
    _install_full_mock()
    m1 = sector.import_osm_sector(54.0, 24.0, "First", half_size_m=500)
    h1_before = m1.heightmap.copy()
    surfaces1_len = len(m1.surfaces)

    m2 = sector.import_osm_sector(54.0, 24.0, "Second", half_size_m=500)

    assert m1 is not m2
    assert np.array_equal(m1.heightmap, h1_before)
    assert len(m1.surfaces) == surfaces1_len


def test_import_invalid_coords_raises():
    with pytest.raises(ValueError, match="Invalid coords"):
        sector.import_osm_sector(100.0, 24.0, "Bad", half_size_m=500)


def test_import_rejects_too_large_sector():
    with pytest.raises(ValueError, match="MAX_SECTOR_HALF_M"):
        sector.import_osm_sector(54.0, 24.0, "Huge", half_size_m=10_000)


def test_forest_zones_keeps_edge_forest():
    from core.importers.sector import _forest_zones
    pts = [(400, -50), (700, -50), (700, 50), (400, 50)]
    zones = _forest_zones(pts, half_size_m=500)
    assert len(zones) >= 1
    for z in zones:
        assert -500 <= z.center_x_m <= 500
        assert -500 <= z.center_y_m <= 500
        assert z.asset_id == "pine_tree_thick"
        assert z.seed != 0


def test_forest_zones_elongated_splits_into_chain():
    from core.importers.sector import _forest_zones
    pts = [(-400, -25), (400, -25), (400, 25), (-400, 25)]
    zones = _forest_zones(pts, half_size_m=500)
    assert len(zones) >= 2


def test_forest_zones_compact_single_circle():
    from core.importers.sector import _forest_zones
    pts = [(-100, -100), (100, -100), (100, 100), (-100, 100)]
    zones = _forest_zones(pts, half_size_m=500)
    assert len(zones) == 1
    assert zones[0].radius_m > 50
