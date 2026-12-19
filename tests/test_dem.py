"""DEM: парсинг, fallback, интерполяция. Без реальных сетевых запросов."""
import json

import numpy as np
import pytest

from core.domain.map_model import IronCoreMap
from core.importers import dem, net


@pytest.fixture(autouse=True)
def _reset_http():
    yield
    net.set_http_client(None)


def _mock_opentopo(url, body, headers):
    n = url.count("|") + 1 if "locations=" in url else 0
    return json.dumps(
        {"results": [{"elevation": 100.0 + i} for i in range(n)]}
    ).encode("utf-8")


def _mock_open_elevation(url, body, headers):
    data = json.loads(body)
    n = len(data["locations"])
    return json.dumps(
        {"results": [{"elevation": 200.0 + i} for i in range(n)]}
    ).encode("utf-8")


def test_fetch_opentopo_parses():
    net.set_http_client(_mock_opentopo)
    out = dem.fetch_elevation_grid(54.0, 24.0, 500.0, 500.0)
    assert out is not None
    elevs_2d, s_rows, s_cols = out
    assert s_rows == 5 and s_cols == 5
    assert elevs_2d.shape == (5, 5)
    assert float(elevs_2d.min()) == 100.0
    assert float(elevs_2d.max()) == 124.0


def test_fetch_falls_back_to_open_elevation():
    def mock(url, body, headers):
        if "opentopodata" in url:
            raise IOError("opentopo down")
        return _mock_open_elevation(url, body, headers)

    net.set_http_client(mock)
    out = dem.fetch_elevation_grid(54.0, 24.0, 500.0, 500.0)
    assert out is not None
    elevs_2d, s_rows, s_cols = out
    assert s_rows == 5 and s_cols == 5
    assert float(elevs_2d.min()) == 200.0
    assert float(elevs_2d.max()) == 224.0


def test_fetch_returns_none_if_both_fail():
    def mock(url, body, headers):
        raise IOError("all down")

    net.set_http_client(mock)
    out = dem.fetch_elevation_grid(54.0, 24.0, 500.0, 500.0)
    assert out is None


def test_apply_dem_to_map_real_dem():
    """Сдвиг: elevs - percentile(15) + 2.0 → min/max/углы сохраняются."""
    net.set_http_client(_mock_opentopo)
    m = IronCoreMap(name="DemTest", half_width_m=500, half_height_m=500, height_step_m=25)
    used_real = dem.apply_dem_to_map(m, center_lat=54.0, center_lon=24.0)
    assert used_real is True
    assert m.heightmap.shape == (41, 41)
    assert float(m.heightmap.min()) == pytest.approx(-1.6, abs=1e-2)
    assert float(m.heightmap.max()) == pytest.approx(22.4, abs=1e-2)
    assert float(m.heightmap[0, 0]) == pytest.approx(-1.6, abs=1e-3)
    assert float(m.heightmap[-1, -1]) == pytest.approx(22.4, abs=1e-3)
    # Санити: на линейном ramp большая часть над водой (не 15% как на реальном DEM)
    below_zero_pct = 100.0 * float(np.mean(m.heightmap < 0.0))
    assert 0.0 < below_zero_pct < 10.0


def test_apply_dem_to_map_fallback():
    def mock(url, body, headers):
        raise IOError("all down")

    net.set_http_client(mock)
    m = IronCoreMap(name="FallbackTest", half_width_m=500, half_height_m=500, height_step_m=25)
    used_real = dem.apply_dem_to_map(m, center_lat=54.0, center_lon=24.0)
    assert used_real is False
    assert m.heightmap.shape == (41, 41)
    assert float(m.heightmap.min()) > -5.0
    assert float(m.heightmap.max()) < 15.0


def test_interpolate_preserves_corners():
    src = np.array([[0.0, 1.0], [2.0, 3.0]], dtype=np.float32)
    out = dem.interpolate_to_heightmap(src, target_rows=5, target_cols=5)
    assert out[0, 0] == pytest.approx(0.0)
    assert out[0, -1] == pytest.approx(1.0)
    assert out[-1, 0] == pytest.approx(2.0)
    assert out[-1, -1] == pytest.approx(3.0)
