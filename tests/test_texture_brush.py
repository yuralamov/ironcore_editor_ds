"""Кисть текстуры: рисует surface_type маленькими зонами, undo."""
from core.domain.map_model import IronCoreMap
from ui.canvas_2d import MapCanvas2D


def test_texture_brush_creates_zones():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    c = MapCanvas2D(m)
    # texture_brush уже зарегистрирован в MapCanvas2D.__init__
    c.set_tool("texture_brush")
    c.active_surface_type = 1

    c.handle_press((0.0, 0.0))
    c.handle_move((10.0, 0.0))
    c.handle_release((10.0, 0.0))

    assert len(m.surfaces) >= 2
    assert all(s.surface_type == 1 for s in m.surfaces)
    assert len(c.undo_stack) == 1


def test_texture_brush_undo_removes_all():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    c = MapCanvas2D(m)
    c.set_tool("texture_brush")

    c.handle_press((0.0, 0.0))
    c.handle_move((20.0, 0.0))
    c.handle_release((20.0, 0.0))
    n = len(m.surfaces)
    assert n > 0

    c.undo()
    assert len(m.surfaces) == 0
