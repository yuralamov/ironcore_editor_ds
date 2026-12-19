"""splat_map.png: каналы R/G/B/A строго по спецификации."""
import numpy as np
from PySide6.QtGui import QImage

from core.domain.layers import SurfaceZone
from core.domain.map_model import IronCoreMap
from core.render.splat_png import save_splat_map_png
from core.terrain.smoothing import smooth_shorelines


def _read_png_rgba(path: str) -> np.ndarray:
    img = QImage(path).convertToFormat(QImage.Format_RGBA8888)
    assert not img.isNull(), f"PNG не создан: {path}"
    w, h = img.width(), img.height()
    return np.frombuffer(img.constBits(), dtype=np.uint8).reshape((h, w, 4)).copy()


def _make_map_with_river():
    m = IronCoreMap(name="SplatTest", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.heightmap[10, :] = -3.0
    return m


def test_splat_channels_land_and_water(tmp_path):
    m = _make_map_with_river()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "splat.png")
    save_splat_map_png(path, m, smoothed, size_px=256)

    arr = _read_png_rgba(path)
    water_mask = arr[:, :, 3] > 200
    land_mask = (arr[:, :, 3] == 0) & (arr[:, :, 0] > 100)
    assert np.any(water_mask)
    assert np.any(land_mask)


def test_splat_asphalt_in_b_channel(tmp_path):
    m = IronCoreMap(name="RoadTest", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.surfaces.append(SurfaceZone(2, -100, -10, 100, 10))
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "road.png")
    save_splat_map_png(path, m, smoothed, size_px=256)

    arr = _read_png_rgba(path)
    h, w = arr.shape[:2]
    center = arr[h // 2, w // 2]
    assert center[2] > 100
    assert center[3] == 0


def test_splat_winter_ice(tmp_path):
    m = _make_map_with_river()
    m.season = "WINTER"
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "winter.png")
    save_splat_map_png(path, m, smoothed, size_px=128)
    arr = _read_png_rgba(path)
    assert np.any(arr[:, :, 3] > 200)
