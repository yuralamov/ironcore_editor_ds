"""Canvas 2D: интеграция инструментов, zoom, undo/redo. С QApplication."""
import pytest

from core.domain.map_model import IronCoreMap
from ui.canvas_2d import MapCanvas2D
from ui.tools.base import Modifiers


@pytest.fixture
def empty_map():
    return IronCoreMap(name="CanvasTest", half_width_m=500, half_height_m=500, height_step_m=25)


@pytest.fixture
def canvas(empty_map):
    c = MapCanvas2D(empty_map)
    c.resize(800, 600)
    return c


def test_canvas_default_tool_is_select(canvas):
    assert canvas.active_tool == "select"
    assert "height_brush" in canvas.tool_manager.keys
    assert "surface_line" in canvas.tool_manager.keys


def test_canvas_has_all_tools(canvas):
    expected = {
        "select", "height_brush", "texture_brush", "surface_rect", "surface_line",
        "vegetation_circle", "obstacle_place", "symbol_place",
    }
    assert set(canvas.tool_manager.keys) == expected


def test_canvas_set_tool_emits_signal(canvas):
    events = []
    canvas.toolChanged.connect(lambda k: events.append(k))
    canvas.set_tool("obstacle_place")
    assert canvas.active_tool == "obstacle_place"
    assert events == ["obstacle_place"]


def test_canvas_zoom_setter(canvas):
    initial = canvas.zoom
    canvas.zoom = initial * 2
    assert canvas.zoom == initial * 2


def test_canvas_world_to_screen_returns_qpointf(canvas):
    from PySide6.QtCore import QPointF
    p = canvas.world_to_screen(0.0, 0.0)
    assert isinstance(p, QPointF)


def test_canvas_obstacle_place_with_undo(canvas):
    canvas.set_tool("obstacle_place")
    canvas.handle_press((100.0, 100.0))
    assert len(canvas.map_data.obstacles) == 1
    assert len(canvas.undo_stack) == 1
    canvas.undo()
    assert len(canvas.map_data.obstacles) == 0


def test_canvas_undo_redo_roundtrip(canvas):
    canvas.set_tool("obstacle_place")
    canvas.handle_press((50.0, 50.0))
    assert len(canvas.map_data.obstacles) == 1
    canvas.undo()
    assert len(canvas.map_data.obstacles) == 0
    canvas.redo()
    assert len(canvas.map_data.obstacles) == 1


def test_canvas_map_modified_signal(canvas):
    events = []
    canvas.mapModified.connect(lambda: events.append(1))
    canvas.set_tool("obstacle_place")
    canvas.handle_press((100.0, 100.0))
    assert len(events) == 1
    canvas.undo()
    assert len(events) == 2


def test_canvas_selection_signal(canvas):
    events = []
    canvas.selectionChanged.connect(lambda o: events.append(o))
    canvas.set_tool("obstacle_place")
    canvas.handle_press((100.0, 100.0))
    assert len(events) == 1
    assert canvas.selection is not None


def test_canvas_snap_applies_to_obstacle(canvas):
    canvas.snap_grid_m = 5.0
    canvas.set_tool("obstacle_place")
    canvas.handle_press((102.0, 47.0))
    obs = canvas.map_data.obstacles[0]
    assert obs.center_x_m == 100.0
    assert obs.center_y_m == 45.0


def test_canvas_sample_height_at_center(canvas):
    assert canvas.sample_height(0.0, 0.0) == pytest.approx(0.0)


def test_canvas_surface_rect_tool(canvas):
    canvas.set_tool("surface_rect")
    canvas.handle_press((-50.0, -30.0))
    canvas.handle_move((50.0, 30.0))
    canvas.handle_release((50.0, 30.0))
    assert len(canvas.map_data.surfaces) == 1
    z = canvas.map_data.surfaces[0]
    assert z.min_x_m == -50.0
    assert z.max_x_m == 50.0


def test_canvas_visible_layers_has_all_keys(canvas):
    from core.domain.layers_keys import ALL_LAYERS
    for key in ALL_LAYERS:
        assert key in canvas.visible_layers
