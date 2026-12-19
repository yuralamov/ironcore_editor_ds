"""HeightBrushTool: кисть рельефа. Один stroke = одна команда undo.

Контракт силы:
  ctx.brush_strength_per_sec — метры рельефа в секунду непрерывного нажатия.
  TerrainBrush.stroke сам умножает на dt_sec. НЕ умножать дважды.
"""
from typing import Optional

from core.terrain.brush import BrushContext, TerrainBrush
from ui.tools.base import BaseTool, Modifiers, WorldXY
from ui.tools.stroke_recorder import StrokeRecorder

_MOVE_STRENGTH_SCALE = 0.4
_PAINT_DT_SEC = 0.016


class HeightBrushTool(BaseTool):
    name = "height_brush"
    display_name = "Кисть рельефа"
    tooltip = "ЛКМ: применять | wheel: радиус | stroke = один undo"

    def __init__(self):
        self._ctx: Optional[BrushContext] = None
        self._brush: Optional[TerrainBrush] = None
        self._recorder: Optional[StrokeRecorder] = None

    def activate(self, ctx) -> None:
        self._bind_map(ctx)
        self._recorder = None

    def deactivate(self, ctx) -> None:
        self._ctx = None
        self._brush = None
        self._recorder = None

    def _bind_map(self, ctx) -> None:
        m = ctx.map_data
        self._ctx = BrushContext(
            m.heightmap,
            float(m.half_width_m),
            float(m.half_height_m),
            float(m.height_step_m),
        )
        self._brush = TerrainBrush(
            self._ctx,
            mode=ctx.brush_mode,
            radius_m=ctx.brush_radius_m,
            falloff="COS2",
        )

    def _sync_params(self, ctx) -> None:
        if self._brush is not None:
            self._brush.mode = ctx.brush_mode
            self._brush.radius_m = ctx.brush_radius_m

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._brush is None or self._ctx is None:
            self._bind_map(ctx)
        self._sync_params(ctx)

        self._recorder = StrokeRecorder(ctx.map_data.heightmap, ctx.undo_stack)
        self._recorder.begin()

        self._brush.reset_stroke()
        self._apply_once(ctx, world, dt_sec=_PAINT_DT_SEC, strength_scale=1.0)
        ctx.request_repaint()

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._recorder is None or not self._recorder.is_active:
            return
        self._sync_params(ctx)
        self._apply_once(
            ctx, world, dt_sec=_PAINT_DT_SEC, strength_scale=_MOVE_STRENGTH_SCALE
        )
        ctx.request_repaint()

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        if self._recorder is not None:
            self._recorder.end()
            self._recorder = None
        ctx.request_repaint()

    def _apply_once(self, ctx, world: WorldXY, dt_sec: float, strength_scale: float):
        """Одно применение кисти. Контракт силы — per-second rate.

        stroke() сам умножит на dt_sec. Передаём rate = base * strength_scale.
        НЕ умножать на dt дважды.
        """
        if self._brush is None or self._recorder is None or self._ctx is None:
            return
        x, y = world
        strength_per_sec = ctx.brush_strength_per_sec * strength_scale

        if not self._brush.stroke(x, y, dt_sec, strength_per_sec=strength_per_sec):
            return

        rs, cs = self._ctx.bbox_indices(x, y, self._brush.radius_m)
        self._recorder.expand((rs, cs))
