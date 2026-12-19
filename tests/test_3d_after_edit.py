"""Диагностика: объекты в map_data после инструментов 2D."""
from core.domain.map_model import IronCoreMap
from ui.canvas_2d import MapCanvas2D


def test_obstacle_after_tool():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    c = MapCanvas2D(m)
    c.set_tool("obstacle_place")
    c.handle_press((100.0, 100.0))
    assert len(m.obstacles) == 1


def test_obstacle_in_mesh():
    from ui.viewport.gl.mesh_builder import build_objects_mesh
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    c = MapCanvas2D(m)
    c.set_tool("obstacle_place")
    c.handle_press((100.0, 100.0))
    mesh = build_objects_mesh(m)
    assert mesh.vertex_count > 0


def test_surface_after_tool():
    from ui.viewport.gl.mesh_builder import build_objects_mesh
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    c = MapCanvas2D(m)
    c.set_tool("surface_line")
    c.handle_press((-100.0, 0.0))
    c.handle_move((100.0, 0.0))
    c.handle_release((100.0, 0.0))
    assert len(m.surfaces) > 0
