"""Кисть текстуры: рисует surface_type по карте маленькими зонами.

Один stroke = одна команда undo (все зоны группируются).
"""
import math
from typing import Optional

from core.domain.layers import SurfaceZone
from core.undo.commands import BaseCommand
from ui.tools.base import BaseTool, Modifiers, WorldXY

STEP_M = 5.0
SPACING_M = 3.0


class _MultiAddSurfaces(BaseCommand):
    """Undo-команда для группы зон (один stroke кисти)."""

    def __init__(self, map_obj, zones):
        self._map = map_obj
        self._zones = list(zones)

    def apply(self):
        for z in self._zones:
            self._map.surfaces.append(z)

    def revert(self):
        for z in self._zones:
            try:
                self._map.surfaces.remove(z)
            except ValueError:
                pass

    @property
    def name(self):
        return f"Кисть текстуры ({len(self._zones)} сегм.)"


class TextureBrushTool(BaseTool):
    name = "texture_brush"
    display_name = "Кисть текстуры"
    tooltip = "ЛКМ: рисовать выбранный материал поверхности"

    def __init__(self):
        self._last_pos: Optional[WorldXY] = None
        self._zones: list = []
        self._surface_type = 1

    def activate(self, ctx) -> None:
        self._last_pos = None
        self._zones = []

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        self._surface_type = ctx.active_surface_type
        self._zones = []
        self._last_pos = None
        self._paint(ctx, world)
        ctx.request_repaint()

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._last_pos is None:
            return
        dx = world[0] - self._last_pos[0]
        dy = world[1] - self._last_pos[1]
        if math.hypot(dx, dy) < SPACING_M:
            return
        self._paint(ctx, world)
        ctx.request_repaint()

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if not self._zones:
            return
        cmd = _MultiAddSurfaces(ctx.map_data, self._zones)
        ctx.undo_stack.push_applied(cmd)
        self._zones = []
        self._last_pos = None

    def _paint(self, ctx, world: WorldXY):
        x, y = world
        half = STEP_M / 2.0
        zone = SurfaceZone(
            self._surface_type,
            x - half, y - half,
            x + half, y + half,
        )
        ctx.map_data.surfaces.append(zone)
        self._zones.append(zone)
        self._last_pos = world
