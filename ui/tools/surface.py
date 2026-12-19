"""SurfaceRectTool + SurfaceLineTool — грунты прямоугольником и линией."""
import math
from typing import List, Optional

from core.domain.layers import SurfaceZone
from core.domain.presets import SURFACE_PRESETS
from core.terrain.road_ops import smooth_roads
from core.undo.commands import AddObjectCommand
from ui.tools.base import BaseTool, Modifiers, WorldXY


class SurfaceRectTool(BaseTool):
    name = "surface_rect"
    display_name = "Зона грунта (прямоугольник)"
    tooltip = "ЛКМ: нажать | drag: растянуть | release: создать"

    def __init__(self):
        self._start: Optional[WorldXY] = None
        self._current: Optional[WorldXY] = None

    def activate(self, ctx) -> None:
        self._start = None
        self._current = None

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        self._start = (ctx.snap(world[0]), ctx.snap(world[1]))

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._start is not None:
            self._current = (ctx.snap(world[0]), ctx.snap(world[1]))
            ctx.request_repaint()

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._start is None or self._current is None:
            self._start = self._current = None
            return
        x1, y1 = self._start
        x2, y2 = self._current
        self._start = self._current = None

        if abs(x2 - x1) < 5 or abs(y2 - y1) < 5:
            return

        zone = SurfaceZone(
            ctx.active_surface_type,
            min(x1, x2), min(y1, y2),
            max(x1, x2), max(y1, y2),
        )
        cmd = AddObjectCommand(ctx.map_data, "surfaces", zone)
        ctx.undo_stack.push(cmd)
        ctx.set_selection(zone)
        ctx.request_repaint()


class SurfaceLineTool(BaseTool):
    """Рисование дорог линией: нажимаешь, ведёшь, отпускаешь → нарезка на 20-м сегменты."""
    name = "surface_line"
    display_name = "Дорога (линия)"
    tooltip = "ЛКМ: нажать | drag: вести | release: создать нарезанные сегменты"

    def __init__(self):
        self._points: List[WorldXY] = []

    def activate(self, ctx) -> None:
        self._points = []

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        self._points = [(ctx.snap(world[0]), ctx.snap(world[1]))]

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if not self._points:
            return
        x, y = ctx.snap(world[0]), ctx.snap(world[1])
        last_x, last_y = self._points[-1]
        if math.hypot(x - last_x, y - last_y) >= 5.0:
            self._points.append((x, y))
            ctx.request_repaint()

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if len(self._points) < 2:
            self._points = []
            return

        surface_type = ctx.active_surface_type
        _, seg_len = SURFACE_PRESETS.get(surface_type, ("", 20.0))
        half_w = 5.0 if surface_type == 2 else 3.5
        hw = ctx.map_data.half_width_m
        hh = ctx.map_data.half_height_m

        new_zones = []
        for i in range(len(self._points) - 1):
            x1, y1 = self._points[i]
            x2, y2 = self._points[i + 1]
            seg = math.hypot(x2 - x1, y2 - y1)
            n_sub = max(1, int(seg // seg_len))
            for k in range(n_sub):
                t0, t1 = k / n_sub, (k + 1) / n_sub
                sx1 = x1 + (x2 - x1) * t0
                sy1 = y1 + (y2 - y1) * t0
                sx2 = x1 + (x2 - x1) * t1
                sy2 = y1 + (y2 - y1) * t1
                x_min = max(-hw, min(sx1, sx2) - half_w)
                y_min = max(-hh, min(sy1, sy2) - half_w)
                x_max = min(hw, max(sx1, sx2) + half_w)
                y_max = min(hh, max(sy1, sy2) + half_w)
                if x_min >= x_max or y_min >= y_max:
                    continue
                new_zones.append(SurfaceZone(surface_type, x_min, y_min, x_max, y_max))

        self._points = []
        if not new_zones:
            return

        map_data = ctx.map_data
        first_new_idx = len(map_data.surfaces)
        for z in new_zones:
            map_data.surfaces.append(z)
        smoothed = smooth_roads(
            map_data.surfaces[first_new_idx:], passes=2, in_place=False
        )
        for i, z in enumerate(smoothed):
            map_data.surfaces[first_new_idx + i] = z

        for z in smoothed:
            ctx.undo_stack.push_applied(
                AddObjectCommand(ctx.map_data, "surfaces", z)
            )
        if smoothed:
            ctx.set_selection(smoothed[-1])
        ctx.request_repaint()

    def draw_preview(self, painter, ctx) -> None:
        if len(self._points) < 2:
            return
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPen
        pen = QPen(QColor(20, 120, 220, 200), 1.5, Qt.DashLine)
        painter.setPen(pen)
        w2s = getattr(ctx, "world_to_screen", None)
        if w2s is None:
            return
        for i in range(len(self._points) - 1):
            p1 = w2s(*self._points[i])
            p2 = w2s(*self._points[i + 1])
            painter.drawLine(QPointF(p1), QPointF(p2))
