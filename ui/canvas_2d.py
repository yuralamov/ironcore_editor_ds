"""MapCanvas2D: 2D-холст с инструментами и undo.

Ключевые улучшения против старого проекта:
  * world_to_screen определён ОДИН раз (в старом был дубликат с _override_center);
  * инструменты тестируются через handle_press/move/release (без QMouseEvent);
  * ToolManager вместо if/elif по active_tool;
  * layers_keys вместо локального словаря;
  * mapModified эмитится только когда undo_stack действительно изменился;
  * setMinimumSize(500, 400) — для QScrollArea.
"""
from typing import Optional

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core.domain.layers import ObstacleBox, VegetationZone
from core.domain.layers_keys import default_layer_visibility
from core.render.tactical_2d import draw_tactical_map_layers
from core.undo.stack import UndoStack
from ui.canvas_math import ViewTransform, sample_height_bilinear, snap_to_grid
from ui.tools.base import Modifiers
from ui.tools.manager import ToolManager
from ui.tools.obstacle import ObstaclePlaceTool
from ui.tools.height_brush import HeightBrushTool
from ui.tools.select import SelectTool
from ui.tools.surface import SurfaceLineTool, SurfaceRectTool
from ui.tools.symbol import SymbolPlaceTool
from ui.tools.texture_brush import TextureBrushTool
from ui.tools.vegetation import VegetationCircleTool


class MapCanvas2D(QWidget):
    cursorMoved = Signal(float, float, float)
    selectionChanged = Signal(object)
    mapModified = Signal()
    toolChanged = Signal(str)

    def __init__(self, map_data, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(500, 400)

        self.map_data = map_data
        self.undo_stack = UndoStack()

        self._view = ViewTransform()
        self._selection = None
        self._last_pan_pos: Optional[QPointF] = None

        # Настройки активных инструментов (свойства ToolContext)
        self.snap_grid_m = 5.0
        self.active_surface_type = 2
        self.active_bundle_key: str = ""
        self.active_obstacle_asset = "brick_house"
        self.active_veg_asset = "pine_forest"
        self.active_symbol_id = "at_hedgehog"
        self.brush_mode = "RAISE"
        self.brush_radius_m = 100.0
        self.brush_strength_per_sec = 90.0

        self.visible_layers = default_layer_visibility()

        self.tool_manager = ToolManager()
        self.tool_manager.register("select", SelectTool())
        self.tool_manager.register("height_brush", HeightBrushTool())
        self.tool_manager.register("texture_brush", TextureBrushTool())
        self.tool_manager.register("surface_rect", SurfaceRectTool())
        self.tool_manager.register("surface_line", SurfaceLineTool())
        self.tool_manager.register("vegetation_circle", VegetationCircleTool())
        self.tool_manager.register("obstacle_place", ObstaclePlaceTool())
        self.tool_manager.register("symbol_place", SymbolPlaceTool())
        self.tool_manager.set_active("select", self)

    # ---- ToolContext API ----

    @property
    def selection(self):
        return self._selection

    def set_selection(self, obj) -> None:
        if self._selection is not obj:
            self._selection = obj
            self.selectionChanged.emit(obj)
            self.update()

    def request_repaint(self) -> None:
        self.update()

    def snap(self, v: float) -> float:
        return snap_to_grid(v, self.snap_grid_m)

    def world_to_screen(self, x_m: float, y_m: float) -> QPointF:
        sx, sy = self._view.world_to_screen(x_m, y_m)
        return QPointF(sx, sy)

    def screen_to_world(self, sx: float, sy: float) -> tuple:
        return self._view.screen_to_world(sx, sy)

    def sample_height(self, x_m: float, y_m: float) -> float:
        return sample_height_bilinear(
            self.map_data.heightmap,
            float(self.map_data.half_width_m),
            float(self.map_data.half_height_m),
            float(self.map_data.height_step_m),
            x_m, y_m,
        )

    # ---- Zoom / tool selection ----

    @property
    def zoom(self) -> float:
        return self._view.zoom

    @zoom.setter
    def zoom(self, value: float) -> None:
        self._view.zoom = float(value)
        self.update()

    def set_tool(self, key: str) -> None:
        self.tool_manager.set_active(key, self)
        self.toolChanged.emit(key)
        self.update()

    @property
    def active_tool(self) -> str:
        return self.tool_manager.active_key

    @active_tool.setter
    def active_tool(self, key: str) -> None:
        self.set_tool(key)

    # ---- Undo/Redo ----

    def undo(self) -> None:
        if self.undo_stack.undo() is not None:
            self.mapModified.emit()
            self.update()

    def redo(self) -> None:
        if self.undo_stack.redo() is not None:
            self.mapModified.emit()
            self.update()

    # ---- События инструмента (для тестов, без QMouseEvent) ----

    def handle_press(self, world: tuple, mods: Optional[Modifiers] = None) -> None:
        prev = len(self.undo_stack)
        self.tool_manager.active.on_press(self, world, mods or Modifiers.none())
        if len(self.undo_stack) != prev:
            self.mapModified.emit()

    def handle_move(self, world: tuple, mods: Optional[Modifiers] = None) -> None:
        prev = len(self.undo_stack)
        self.tool_manager.active.on_move(self, world, mods or Modifiers.none())
        if len(self.undo_stack) != prev:
            self.mapModified.emit()

    def handle_release(self, world: tuple, mods: Optional[Modifiers] = None) -> None:
        prev = len(self.undo_stack)
        self.tool_manager.active.on_release(self, world, mods or Modifiers.none())
        if len(self.undo_stack) != prev:
            self.mapModified.emit()

    # ---- Qt events ----

    def _mods(self, event) -> Modifiers:
        m = event.modifiers()
        return Modifiers(
            shift=bool(m & Qt.ShiftModifier),
            ctrl=bool(m & Qt.ControlModifier),
            alt=bool(m & Qt.AltModifier),
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MiddleButton or (
            event.button() == Qt.LeftButton and event.modifiers() & Qt.AltModifier
        ):
            self._last_pan_pos = event.position()
            self.setCursor(Qt.ClosedHandCursor)
            return
        if event.button() == Qt.LeftButton:
            p = event.position()
            self.handle_press(self.screen_to_world(p.x(), p.y()), self._mods(event))

    def mouseMoveEvent(self, event):
        p = event.position()
        world = self.screen_to_world(p.x(), p.y())
        self.cursorMoved.emit(world[0], world[1], self.sample_height(*world))

        if self._last_pan_pos is not None:
            delta = p - self._last_pan_pos
            self._view.pan_x += delta.x()
            self._view.pan_y += delta.y()
            self._last_pan_pos = p
            self.update()
            return

        self.handle_move(world, self._mods(event))

    def mouseReleaseEvent(self, event):
        if self._last_pan_pos is not None:
            self._last_pan_pos = None
            self.setCursor(Qt.ArrowCursor)
            return
        if event.button() == Qt.LeftButton:
            p = event.position()
            self.handle_release(self.screen_to_world(p.x(), p.y()), self._mods(event))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        p = event.position()
        world = self.screen_to_world(p.x(), p.y())
        mods = self._mods(event)

        if self.tool_manager.active.on_wheel(self, world, delta, mods):
            return

        factor = 1.15 if delta > 0 else 1.0 / 1.15
        self._view.zoom = float(np.clip(self._view.zoom * factor, 0.05, 8.0))
        self.update()

    def keyPressEvent(self, event):
        if self.tool_manager.active.on_key(self, event.key(), self._mods(event)):
            self.update()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        self._view.widget_w = self.width()
        self._view.widget_h = self.height()
        super().resizeEvent(event)

    # ---- Отрисовка ----

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(36, 39, 43))

        hw = float(self.map_data.half_width_m)
        hh = float(self.map_data.half_height_m)
        top_left = self.world_to_screen(-hw, hh)
        bot_right = self.world_to_screen(hw, -hh)
        map_rect = QRectF(top_left, bot_right).normalized()

        painter.save()
        painter.setClipRect(map_rect)

        draw_tactical_map_layers(
            painter, self.map_data, self.map_data.heightmap,
            self.world_to_screen, self.zoom, self.visible_layers,
        )
        self._draw_grid(painter, hw, hh)
        self._draw_selection_highlight(painter)
        self.tool_manager.active.draw_preview(painter, self)

        painter.restore()

        painter.setPen(QPen(QColor(60, 50, 40), 2.5))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(map_rect)
        painter.end()

    def _draw_grid(self, painter: QPainter, hw: float, hh: float) -> None:
        if self.zoom * 100 < 20:
            return
        painter.setPen(QPen(QColor(165, 120, 80, 55), 1.0))
        step = 100
        for x in range(-int(hw), int(hw) + 1, step):
            painter.drawLine(self.world_to_screen(x, -hh), self.world_to_screen(x, hh))
        for y in range(-int(hh), int(hh) + 1, step):
            painter.drawLine(self.world_to_screen(-hw, y), self.world_to_screen(hw, y))

        painter.setPen(QPen(QColor(180, 60, 50, 120), 1.5, Qt.DashLine))
        painter.drawLine(self.world_to_screen(0, -hh), self.world_to_screen(0, hh))
        painter.drawLine(self.world_to_screen(-hw, 0), self.world_to_screen(hw, 0))

    def _draw_selection_highlight(self, painter: QPainter) -> None:
        sel = self._selection
        if sel is None:
            return
        painter.setPen(QPen(QColor(255, 195, 0), 2.5, Qt.DashLine))
        painter.setBrush(Qt.NoBrush)

        if isinstance(sel, ObstacleBox):
            painter.save()
            painter.translate(self.world_to_screen(sel.center_x_m, sel.center_y_m))
            painter.rotate(-sel.yaw_deg)
            w_px = sel.width_m * self.zoom + 6
            l_px = sel.length_m * self.zoom + 6
            painter.drawRect(QRectF(-w_px / 2, -l_px / 2, w_px, l_px))
            painter.restore()
        elif isinstance(sel, VegetationZone):
            c = self.world_to_screen(sel.center_x_m, sel.center_y_m)
            r_px = sel.radius_m * self.zoom + 4
            painter.drawEllipse(c, r_px, r_px)
        elif hasattr(sel, "min_x_m"):
            p1 = self.world_to_screen(sel.min_x_m, sel.max_y_m)
            p2 = self.world_to_screen(sel.max_x_m, sel.min_y_m)
            painter.drawRect(QRectF(p1, p2).normalized().adjusted(-3, -3, 3, 3))
        elif hasattr(sel, "x_m"):
            painter.drawEllipse(self.world_to_screen(sel.x_m, sel.y_m), 14, 14)
