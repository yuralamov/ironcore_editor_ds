"""SelectTool: клик/выделение, drag, shift+wheel = поворот, Del = удалить."""
import math
from typing import Optional

from core.undo.commands import (
    MoveObjectCommand, RemoveObjectCommand,
    position_fields, snapshot,
)
from ui.tools.base import BaseTool, Modifiers, WorldXY


def _hit_test(map_data, x_m: float, y_m: float) -> Optional[object]:
    """Поиск объекта под курсором."""
    for s in map_data.spawns:
        if math.hypot(x_m - s.x_m, y_m - s.y_m) <= 22.0:
            return s
    for cp in map_data.capture_points:
        if math.hypot(x_m - cp.x_m, y_m - cp.y_m) <= cp.radius_m:
            return cp
    for o in reversed(map_data.obstacles):
        rad = math.radians(-o.yaw_deg)
        dx, dy = x_m - o.center_x_m, y_m - o.center_y_m
        lx = dx * math.cos(rad) - dy * math.sin(rad)
        ly = dx * math.sin(rad) + dy * math.cos(rad)
        if abs(lx) <= o.width_m / 2.0 + 3.0 and abs(ly) <= o.length_m / 2.0 + 3.0:
            return o
    for v in reversed(map_data.vegetation):
        if math.hypot(x_m - v.center_x_m, y_m - v.center_y_m) <= v.radius_m:
            return v
    for b in map_data.bases:
        if b.min_x_m <= x_m <= b.max_x_m and b.min_y_m <= y_m <= b.max_y_m:
            return b
    for surf in reversed(map_data.surfaces):
        if surf.min_x_m <= x_m <= surf.max_x_m and surf.min_y_m <= y_m <= surf.max_y_m:
            return surf
    return None


def _collection_name_for(obj) -> Optional[str]:
    from core.domain.layers import ObstacleBox, SurfaceZone, VegetationZone
    from core.domain.tactical import CapturePoint, TacticalBase, TacticalSpawn
    from core.domain.tactical_symbol import TacticalSymbol

    if isinstance(obj, ObstacleBox):
        return "obstacles"
    if isinstance(obj, VegetationZone):
        return "vegetation"
    if isinstance(obj, SurfaceZone):
        return "surfaces"
    if isinstance(obj, TacticalSpawn):
        return "spawns"
    if isinstance(obj, CapturePoint):
        return "capture_points"
    if isinstance(obj, TacticalBase):
        return "bases"
    if isinstance(obj, TacticalSymbol):
        return "tactical_symbols"
    return None


class SelectTool(BaseTool):
    name = "select"
    display_name = "Выделение / Перемещение"
    tooltip = "ЛКМ: выбор | drag: перемещение | Shift+Wheel: поворот | Del: удалить"

    def __init__(self):
        self._dragging = False
        self._drag_target: Optional[object] = None
        self._drag_offset = (0.0, 0.0)
        self._drag_before: Optional[dict] = None

    def activate(self, ctx) -> None:
        self._dragging = False
        self._drag_target = None
        self._drag_before = None

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if mods.shift:
            return
        x, y = world
        hit = _hit_test(ctx.map_data, x, y)
        ctx.set_selection(hit)

        if hit is not None:
            self._dragging = True
            self._drag_target = hit
            self._drag_before = snapshot(hit, position_fields(hit))

            if hasattr(hit, "center_x_m"):
                self._drag_offset = (hit.center_x_m - x, hit.center_y_m - y)
            elif hasattr(hit, "x_m"):
                self._drag_offset = (hit.x_m - x, hit.y_m - y)
            elif hasattr(hit, "min_x_m"):
                self._drag_offset = (hit.min_x_m - x, hit.min_y_m - y)
            else:
                self._drag_offset = (0.0, 0.0)
        ctx.request_repaint()

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if not self._dragging or self._drag_target is None:
            return
        x, y = world
        nx = ctx.snap(x + self._drag_offset[0])
        ny = ctx.snap(y + self._drag_offset[1])
        obj = self._drag_target

        if hasattr(obj, "center_x_m"):
            obj.center_x_m = nx
            obj.center_y_m = ny
        elif hasattr(obj, "x_m"):
            obj.x_m = nx
            obj.y_m = ny
        elif hasattr(obj, "min_x_m"):
            w = obj.max_x_m - obj.min_x_m
            h = obj.max_y_m - obj.min_y_m
            obj.min_x_m = nx
            obj.min_y_m = ny
            obj.max_x_m = nx + w
            obj.max_y_m = ny + h
        ctx.set_selection(obj)
        ctx.request_repaint()

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if not self._dragging or self._drag_target is None or self._drag_before is None:
            self._dragging = False
            return

        after = snapshot(self._drag_target, position_fields(self._drag_target))
        if after != self._drag_before:
            cmd = MoveObjectCommand(self._drag_target, self._drag_before, after)
            ctx.undo_stack.push_applied(cmd)

        self._dragging = False
        self._drag_target = None
        self._drag_before = None
        ctx.request_repaint()

    def on_wheel(self, ctx, world: WorldXY, delta: int, mods: Modifiers) -> bool:
        if not mods.shift:
            return False
        sel = ctx.selection
        if sel is None or not hasattr(sel, "yaw_deg"):
            return False
        step = 5.0 if delta > 0 else -5.0
        before = {"yaw_deg": sel.yaw_deg}
        sel.yaw_deg = (sel.yaw_deg + step) % 360.0
        after = {"yaw_deg": sel.yaw_deg}
        ctx.undo_stack.push_applied(MoveObjectCommand(sel, before, after))
        ctx.set_selection(sel)
        ctx.request_repaint()
        return True

    def on_key(self, ctx, key: int, mods: Modifiers) -> bool:
        from PySide6.QtCore import Qt
        if key != Qt.Key_Delete:
            return False
        sel = ctx.selection
        if sel is None:
            return True
        col = _collection_name_for(sel)
        if col is None:
            return True
        cmd = RemoveObjectCommand(ctx.map_data, col, sel)
        ctx.undo_stack.push(cmd)
        ctx.set_selection(None)
        ctx.request_repaint()
        return True
