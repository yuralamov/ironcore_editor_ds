"""VegetationCircleTool: круг леса."""
import math
from typing import Optional

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QPen

from core.domain.layers import VegetationZone
from core.domain.presets import VEGETATION_PRESETS
from core.undo.commands import AddObjectCommand
from ui.tools.base import BaseTool, Modifiers, WorldXY

DEFAULT_RADIUS_M = 30.0


class VegetationCircleTool(BaseTool):
    name = "vegetation_circle"
    display_name = "Лесной массив (круг)"
    tooltip = "ЛКМ: клик — лес R=30 м | drag — радиус"

    def __init__(self):
        self._center: Optional[WorldXY] = None
        self._current: Optional[WorldXY] = None

    def activate(self, ctx) -> None:
        self._center = None
        self._current = None

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        self._center = (ctx.snap(world[0]), ctx.snap(world[1]))
        self._current = self._center
        ctx.request_repaint()

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._center is not None:
            self._current = (ctx.snap(world[0]), ctx.snap(world[1]))
            ctx.request_repaint()

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._center is None:
            return

        cx, cy = self._center
        cur = self._current or self._center
        radius = math.hypot(cur[0] - cx, cur[1] - cy)
        self._center = self._current = None

        if radius < 5.0:
            radius = DEFAULT_RADIUS_M

        conceal, density = VEGETATION_PRESETS.get(
            ctx.active_veg_asset, (45, 0.75)
        )
        zone = VegetationZone(
            ctx.active_veg_asset, cx, cy, radius, conceal, density
        )
        ctx.undo_stack.push(AddObjectCommand(ctx.map_data, "vegetation", zone))
        ctx.set_selection(zone)
        ctx.request_repaint()

    def draw_preview(self, painter, ctx) -> None:
        """Круг-превью при drag (и точка-превью при клике)."""
        if self._center is None:
            return
        w2s = getattr(ctx, "world_to_screen", None)
        if w2s is None:
            return

        cx, cy = self._center
        cur = self._current or self._center
        radius = math.hypot(cur[0] - cx, cur[1] - cy)
        if radius < 5.0:
            radius = DEFAULT_RADIUS_M

        center_px = w2s(cx, cy)
        r_px = radius * ctx.zoom

        painter.setPen(QPen(QColor(60, 180, 90, 220), 2.0, Qt.DashLine))
        painter.setBrush(QBrush(QColor(60, 180, 90, 40)))
        painter.drawEllipse(center_px, r_px, r_px)

        painter.setPen(QPen(QColor(60, 180, 90), 1.5))
        painter.setBrush(QColor(60, 180, 90))
        painter.drawEllipse(center_px, 3, 3)
