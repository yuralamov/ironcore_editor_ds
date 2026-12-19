"""Кисть по локальному bbox == кисть по всей сетке (оптимизация не меняет поведение)."""
import numpy as np

from core.terrain.brush import BrushContext, TerrainBrush


def _reference_brush(hm, half_w, half_h, x_m, y_m, radius_m, strength):
    rows, cols = hm.shape
    ys = np.linspace(-half_h, half_h, rows)
    xs = np.linspace(-half_w, half_w, cols)
    gx, gy = np.meshgrid(xs, ys)
    dist = np.sqrt((gx - x_m) ** 2 + (gy - y_m) ** 2)
    mask = dist <= radius_m
    falloff = np.cos((dist[mask] / radius_m) * (np.pi / 2.0)) ** 2
    hm[mask] += strength * falloff


def test_bbox_equals_full_grid():
    hm = np.zeros((50, 50), dtype=np.float32)
    ctx = BrushContext(hm, half_width_m=500.0, half_height_m=500.0, height_step_m=20.0)
    brush = TerrainBrush(ctx, mode="RAISE", radius_m=60.0, falloff="COS2")
    brush.apply_at(0.0, 0.0, strength=1.0)
    result_bbox = hm.copy()

    hm_ref = np.zeros((50, 50), dtype=np.float32)
    _reference_brush(hm_ref, 500.0, 500.0, 0.0, 0.0, 60.0, 1.0)

    assert np.allclose(result_bbox, hm_ref, atol=1e-5)


def test_bbox_spacing_skips_short_moves():
    hm = np.zeros((30, 30), dtype=np.float32)
    ctx = BrushContext(hm, 300.0, 300.0, 20.0)
    brush = TerrainBrush(ctx, mode="RAISE", radius_m=40.0, spacing_m=10.0)
    brush.reset_stroke()

    assert brush.stroke(0.0, 0.0, dt_sec=0.1, strength_per_sec=10.0) is True
    assert brush.stroke(5.0, 0.0, dt_sec=0.1, strength_per_sec=10.0) is False
    assert brush.stroke(15.0, 0.0, dt_sec=0.1, strength_per_sec=10.0) is True


def test_river_brush_edge_is_below_zero():
    hm = np.full((21, 21), 5.0, dtype=np.float32)
    ctx = BrushContext(hm, half_width_m=250.0, half_height_m=250.0, height_step_m=25.0)
    brush = TerrainBrush(ctx, mode="RIVER", radius_m=100.0, falloff="COS2")
    brush.apply_at(0.0, 0.0, strength=1.0)

    rows, cols = hm.shape
    ys = np.linspace(-250, 250, rows)
    xs = np.linspace(-250, 250, cols)
    gx, gy = np.meshgrid(xs, ys)
    inside = (gx**2 + gy**2) <= 100.0**2
    touched = inside & (hm < 5.0 - 1e-6)

    assert touched.any()
    assert np.all(hm[touched] < 0.0)


def test_river_brush_two_overlapping_strokes_continuous():
    hm = np.full((21, 21), 5.0, dtype=np.float32)
    ctx = BrushContext(hm, half_width_m=250.0, half_height_m=250.0, height_step_m=25.0)
    brush = TerrainBrush(ctx, mode="RIVER", radius_m=45.0, falloff="COS2")

    for x in (-30.0, -15.0, 0.0, 15.0, 30.0):
        brush.apply_at(x, 0.0, strength=1.0)

    rows, cols = hm.shape
    xs = np.linspace(-250, 250, cols)
    ys = np.linspace(-250, 250, rows)
    gx, gy = np.meshgrid(xs, ys)
    corridor = (np.abs(gy) <= 10.0) & (gx >= -30) & (gx <= 30)

    assert corridor.any()
    assert np.all(hm[corridor] < 0.0)
