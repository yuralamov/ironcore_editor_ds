"""tactical_2d.png: рендер не падает, размеры и overlay корректны."""
import os

from PySide6.QtGui import QImage

from core.domain.layers import ObstacleBox, SurfaceZone, VegetationZone
from core.domain.map_model import IronCoreMap
from core.domain.tactical import CapturePoint, TacticalBase, TacticalSpawn
from core.render.tactical_2d import render_tactical_2d_png
from core.terrain.smoothing import smooth_shorelines


def _populated_map():
    m = IronCoreMap(name="T", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.heightmap[10, :] = -3.0
    m.obstacles.append(ObstacleBox("brick_house", 0, 0, 14, 22, 8, 30))
    m.vegetation.append(VegetationZone("pine_forest", 50, 50, 80, 50, 0.8))
    m.surfaces.append(SurfaceZone(2, -100, -5, 100, 5))
    m.bases = [TacticalBase("ALPHA", -200, -50, -100, 50)]
    m.spawns = [TacticalSpawn("ALPHA", -150, 0, 0.0)]
    m.capture_points = [CapturePoint(1, 0, 0, 20)]
    return m


def test_tactical_png_creates_file(tmp_path):
    m = _populated_map()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "tactical.png")
    render_tactical_2d_png(path, m, smoothed, size_px=256)

    img = QImage(path)
    assert not img.isNull()
    assert img.width() == 256
    assert img.height() == 256
    assert os.path.getsize(path) > 1000


def test_tactical_overlay_optional(tmp_path):
    m = _populated_map()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path_with = str(tmp_path / "with.png")
    path_without = str(tmp_path / "without.png")
    render_tactical_2d_png(path_with, m, smoothed, size_px=256, include_tactical_overlay=True)
    render_tactical_2d_png(path_without, m, smoothed, size_px=256, include_tactical_overlay=False)
    assert os.path.getsize(path_with) != os.path.getsize(path_without)
