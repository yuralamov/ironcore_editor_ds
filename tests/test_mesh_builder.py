"""Меши: чистая numpy-геометрия, без GL."""
import numpy as np

from core.domain.layers import ObstacleBox, VegetationZone
from core.domain.map_model import IronCoreMap
from core.domain.tactical import CapturePoint
from ui.viewport.gl.mesh_builder import (
    OBJECT_LAYOUT, TERRAIN_LAYOUT, WATER_LAYOUT,
    build_objects_mesh, build_terrain_mesh, build_water_mesh,
)


def _flat_map(hw=250, hh=250, step=25):
    m = IronCoreMap(name="T", half_width_m=hw, half_height_m=hh, height_step_m=step)
    m.heightmap[:] = 2.0
    return m


def test_terrain_vertex_count_and_layout():
    m = _flat_map(hw=100, hh=100, step=25)
    mesh = build_terrain_mesh(m.heightmap, 100.0, 100.0, 25.0)
    rows, cols = m.heightmap.shape
    assert mesh.vertex_count == (rows - 1) * (cols - 1) * 6
    assert mesh.layout == TERRAIN_LAYOUT


def test_terrain_flat_has_vertical_normals():
    m = _flat_map(hw=100, hh=100, step=25)
    mesh = build_terrain_mesh(m.heightmap, 100.0, 100.0, 25.0)
    v = mesh.vertices.reshape(-1, 8)
    assert np.allclose(v[:, 3:6], [0.0, 1.0, 0.0], atol=1e-3)
    assert np.allclose(v[:, 1], 2.0, atol=1e-5)


def test_water_vertex_count_and_layout():
    m = _flat_map(hw=100, hh=100, step=25)
    mesh = build_water_mesh(m.heightmap, 100.0, 100.0, 25.0)
    rows, cols = m.heightmap.shape
    assert mesh.vertex_count == (rows - 1) * (cols - 1) * 6
    assert mesh.layout == WATER_LAYOUT
    v = mesh.vertices.reshape(-1, 4)
    assert np.allclose(v[:, 1], 0.0)
    assert np.allclose(v[:, 3], 2.0)


def test_objects_empty_is_safe():
    m = _flat_map()
    mesh = build_objects_mesh(m)
    assert mesh.vertex_count == 1


def test_objects_obstacle_adds_vertices():
    m = _flat_map()
    m.obstacles.append(ObstacleBox("brick_house", 0.0, 0.0, 14, 22, 8, 0.0))
    mesh = build_objects_mesh(m)
    assert mesh.vertex_count == 60


def test_objects_vegetation_random_but_bounded():
    """Лес даёт вершины — из GLB-сосны или из fallback-кубов."""
    m = _flat_map()
    m.vegetation.append(VegetationZone("pine_forest", 0.0, 0.0, 100.0, 50, 0.8))
    mesh = build_objects_mesh(m)
    # 5..15 деревьев × (GLB ~930 или fallback-кубы 90)
    assert 450 <= mesh.vertex_count <= 14000


def test_objects_capture_point():
    m = _flat_map()
    m.capture_points.append(CapturePoint(1, 0.0, 0.0, 20.0))
    mesh = build_objects_mesh(m)
    assert mesh.vertex_count == 30
