"""BaseTool, ToolManager, отдельные инструменты — без QApplication."""
from typing import Any, Optional

import numpy as np
import pytest

from core.domain.map_model import IronCoreMap
from core.undo.stack import UndoStack
from ui.tools.base import BaseTool, Modifiers, ToolError
from ui.tools.manager import ToolManager


class FakeCanvas:
    def __init__(self, map_obj):
        self.map_data = map_obj
        self.undo_stack = UndoStack()
        self.zoom = 1.0
        self.selection = None
        self.repaints = 0

        self.active_surface_type = 2
        self.active_bundle_key = ""
        self.active_obstacle_asset = "brick_house"
        self.active_veg_asset = "pine_forest"
        self.active_symbol_id = "at_hedgehog"
        self.brush_mode = "RAISE"
        self.brush_radius_m = 100.0
        self.brush_strength_per_sec = 10.0
        self.snap_grid_m = 5.0

    def set_selection(self, obj):
        self.selection = obj

    def request_repaint(self):
        self.repaints += 1

    def snap(self, v: float) -> float:
        return round(v / self.snap_grid_m) * self.snap_grid_m


def test_base_tool_default_noop():
    class Dummy(BaseTool):
        name = "dummy"

    tool = Dummy()
    m = IronCoreMap(name="T", half_width_m=100, half_height_m=100)
    ctx = FakeCanvas(m)
    tool.activate(ctx)
    tool.on_press(ctx, (0.0, 0.0), Modifiers.none())
    tool.on_move(ctx, (10.0, 10.0), Modifiers.none())
    tool.on_release(ctx, (20.0, 20.0), Modifiers.none())
    tool.deactivate(ctx)


def test_tool_manager_register_and_activate():
    class A(BaseTool):
        name = "a"
    class B(BaseTool):
        name = "b"

    mgr = ToolManager()
    mgr.register("a", A())
    mgr.register("b", B())

    m = IronCoreMap(name="T", half_width_m=100, half_height_m=100)
    ctx = FakeCanvas(m)
    mgr.set_active("a", ctx)
    assert mgr.active_key == "a"
    mgr.set_active("b", ctx)
    assert mgr.active_key == "b"


def test_tool_manager_duplicate_key_raises():
    class A(BaseTool):
        name = "a"
    mgr = ToolManager()
    mgr.register("x", A())
    with pytest.raises(ValueError, match="already registered"):
        mgr.register("x", A())


def test_tool_manager_unknown_tool_raises():
    mgr = ToolManager()
    m = IronCoreMap(name="T", half_width_m=100, half_height_m=100)
    ctx = FakeCanvas(m)
    with pytest.raises(KeyError):
        mgr.set_active("nonexistent", ctx)


def test_obstacle_place_tool_creates_obstacle():
    from ui.tools.obstacle import ObstaclePlaceTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    ObstaclePlaceTool().on_press(ctx, (102.0, 47.0), Modifiers.none())
    assert len(m.obstacles) == 1
    obs = m.obstacles[0]
    assert obs.asset_id == "brick_house"
    assert obs.center_x_m == 100.0
    assert obs.center_y_m == 45.0
    assert ctx.selection is obs
    assert len(ctx.undo_stack) == 1


def test_select_tool_click_selects_and_drag_moves():
    from core.domain.layers import ObstacleBox
    from ui.tools.select import SelectTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    obs = ObstacleBox("brick_house", 0.0, 0.0, 14, 22, 8, 0.0)
    m.obstacles.append(obs)
    ctx = FakeCanvas(m)
    tool = SelectTool()

    tool.on_press(ctx, (0.0, 0.0), Modifiers.none())
    assert ctx.selection is obs
    tool.on_move(ctx, (100.0, 100.0), Modifiers.none())
    assert obs.center_x_m == 100.0
    assert obs.center_y_m == 100.0
    tool.on_release(ctx, (100.0, 100.0), Modifiers.none())
    assert len(ctx.undo_stack) == 1
    ctx.undo_stack.undo()
    assert obs.center_x_m == 0.0


def test_select_tool_click_empty_clears_selection():
    from ui.tools.select import SelectTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    ctx.selection = "previous"
    SelectTool().on_press(ctx, (10_000.0, 10_000.0), Modifiers.none())
    assert ctx.selection is None


def test_select_tool_delete_removes_via_undo():
    from PySide6.QtCore import Qt
    from core.domain.layers import ObstacleBox
    from ui.tools.select import SelectTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    obs = ObstacleBox("brick_house", 0.0, 0.0, 14, 22, 8, 0.0)
    m.obstacles.append(obs)
    ctx = FakeCanvas(m)
    ctx.selection = obs
    tool = SelectTool()
    assert tool.on_key(ctx, Qt.Key_Delete, Modifiers.none()) is True
    assert len(m.obstacles) == 0
    ctx.undo_stack.undo()
    assert len(m.obstacles) == 1


def test_surface_line_tool_splits_into_segments():
    from ui.tools.surface import SurfaceLineTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    tool = SurfaceLineTool()
    tool.on_press(ctx, (-100.0, 0.0), Modifiers.none())
    for x in range(-95, 101, 5):
        tool.on_move(ctx, (float(x), 0.0), Modifiers.none())
    tool.on_release(ctx, (100.0, 0.0), Modifiers.none())
    assert len(m.surfaces) >= 5
    assert all(s.surface_type == 2 for s in m.surfaces)


def test_surface_rect_tool_creates_zone():
    from ui.tools.surface import SurfaceRectTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    tool = SurfaceRectTool()
    tool.on_press(ctx, (-50.0, -30.0), Modifiers.none())
    tool.on_move(ctx, (50.0, 30.0), Modifiers.none())
    tool.on_release(ctx, (50.0, 30.0), Modifiers.none())
    assert len(m.surfaces) == 1
    z = m.surfaces[0]
    assert z.min_x_m == -50.0
    assert z.max_x_m == 50.0


def test_vegetation_circle_click_creates_default_radius():
    from ui.tools.vegetation import VegetationCircleTool, DEFAULT_RADIUS_M
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    tool = VegetationCircleTool()
    tool.on_press(ctx, (0.0, 0.0), Modifiers.none())
    tool.on_release(ctx, (0.0, 0.0), Modifiers.none())
    assert len(m.vegetation) == 1
    assert m.vegetation[0].radius_m == DEFAULT_RADIUS_M


def test_vegetation_circle_drag_sets_radius():
    from ui.tools.vegetation import VegetationCircleTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    tool = VegetationCircleTool()
    tool.on_press(ctx, (0.0, 0.0), Modifiers.none())
    tool.on_move(ctx, (80.0, 0.0), Modifiers.none())
    tool.on_release(ctx, (80.0, 0.0), Modifiers.none())
    assert m.vegetation[0].radius_m == 80.0


def test_height_brush_tool_single_undo_per_stroke():
    from ui.tools.height_brush import HeightBrushTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    ctx = FakeCanvas(m)
    tool = HeightBrushTool()
    tool.activate(ctx)

    tool.on_press(ctx, (0.0, 0.0), Modifiers.none())
    tool.on_move(ctx, (50.0, 0.0), Modifiers.none())
    tool.on_move(ctx, (100.0, 0.0), Modifiers.none())
    tool.on_release(ctx, (100.0, 0.0), Modifiers.none())

    assert len(ctx.undo_stack) == 1
    assert m.heightmap.max() > 0
    ctx.undo_stack.undo()
    assert m.heightmap.max() == 0.0


def test_height_brush_tool_visible_effect():
    from ui.tools.height_brush import HeightBrushTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    ctx = FakeCanvas(m)
    ctx.brush_strength_per_sec = 90.0
    tool = HeightBrushTool()
    tool.activate(ctx)

    tool.on_press(ctx, (0.0, 0.0), Modifiers.none())
    for x in range(10, 101, 10):
        tool.on_move(ctx, (float(x), 0.0), Modifiers.none())
    tool.on_release(ctx, (100.0, 0.0), Modifiers.none())

    assert m.heightmap.max() > 2.0


def test_symbol_place_tool_creates_symbol():
    from ui.tools.symbol import SymbolPlaceTool
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    ctx = FakeCanvas(m)
    ctx.active_symbol_id = "minefield_at"
    tool = SymbolPlaceTool()
    tool.on_press(ctx, (50.0, 50.0), Modifiers.none())
    assert len(m.tactical_symbols) == 1
    sym = m.tactical_symbols[0]
    assert sym.symbol_id == "minefield_at"
    assert sym.radius_m == 30.0
