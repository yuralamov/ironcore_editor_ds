"""StrokeRecorder: один stroke = одна команда, undo восстанавливает всё."""
import numpy as np

from core.domain.map_model import IronCoreMap
from core.terrain.brush import BrushContext, TerrainBrush
from core.undo.stack import UndoStack
from ui.tools.stroke_recorder import StrokeRecorder


def _setup():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500, height_step_m=25)
    ctx = BrushContext(m.heightmap, 500.0, 500.0, 25.0)
    brush = TerrainBrush(ctx, mode="RAISE", radius_m=80.0, spacing_m=0.0)
    stack = UndoStack()
    return m, ctx, brush, stack


def test_single_stroke_is_one_undo():
    m, ctx, brush, stack = _setup()
    rec = StrokeRecorder(m.heightmap, stack)
    rec.begin()
    for x in (0, 50, 100, 150):
        rs, cs = ctx.bbox_indices(x, 0, brush.radius_m)
        brush.stroke(float(x), 0.0, dt_sec=0.1, strength_per_sec=10.0)
        rec.expand((rs, cs))
    assert rec.end() is True
    assert len(stack) == 1
    assert m.heightmap.max() > 0


def test_undo_restores_original():
    m, ctx, brush, stack = _setup()
    original = m.heightmap.copy()
    rec = StrokeRecorder(m.heightmap, stack)
    rec.begin()
    rs, cs = ctx.bbox_indices(0, 0, brush.radius_m)
    brush.apply_at(0, 0, strength=5.0)
    rec.expand((rs, cs))
    rec.end()
    assert not np.array_equal(m.heightmap, original)
    stack.undo()
    assert np.array_equal(m.heightmap, original)


def test_empty_stroke_no_undo():
    m, ctx, brush, stack = _setup()
    rec = StrokeRecorder(m.heightmap, stack)
    rec.begin()
    rec.end()
    assert len(stack) == 0


def test_stroke_noop_strength_zero_no_undo():
    m, ctx, brush, stack = _setup()
    rec = StrokeRecorder(m.heightmap, stack)
    rec.begin()
    rs, cs = ctx.bbox_indices(0, 0, brush.radius_m)
    brush.apply_at(0, 0, strength=0.0)
    rec.expand((rs, cs))
    assert rec.end() is False
    assert len(stack) == 0


def test_cancel_restores_snapshot():
    m, ctx, brush, stack = _setup()
    original = m.heightmap.copy()
    rec = StrokeRecorder(m.heightmap, stack)
    rec.begin()
    rs, cs = ctx.bbox_indices(0, 0, brush.radius_m)
    brush.apply_at(0, 0, strength=5.0)
    rec.expand((rs, cs))
    rec.cancel()
    assert np.array_equal(m.heightmap, original)
    assert len(stack) == 0
