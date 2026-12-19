"""Чистые функции Canvas: screen ↔ world, snap, sample_height."""
import numpy as np
import pytest

from ui.canvas_math import ViewTransform, sample_height_bilinear, snap_to_grid


def test_world_to_screen_origin_at_widget_center():
    vt = ViewTransform(zoom=1.0, widget_w=800, widget_h=600)
    sx, sy = vt.world_to_screen(0.0, 0.0)
    assert sx == 400.0
    assert sy == 300.0


def test_world_to_screen_y_inverted():
    vt = ViewTransform(zoom=1.0, widget_w=800, widget_h=600)
    _, sy_north = vt.world_to_screen(0.0, 100.0)
    _, sy_south = vt.world_to_screen(0.0, -100.0)
    assert sy_north < sy_south


def test_screen_to_world_roundtrip():
    vt = ViewTransform(zoom=0.5, pan_x=30.0, pan_y=-20.0, widget_w=800, widget_h=600)
    for x_m, y_m in ((0.0, 0.0), (100.0, 200.0), (-150.0, 80.0)):
        sx, sy = vt.world_to_screen(x_m, y_m)
        bx, by = vt.screen_to_world(sx, sy)
        assert bx == pytest.approx(x_m)
        assert by == pytest.approx(y_m)


def test_snap_to_grid_rounds_to_nearest():
    assert snap_to_grid(102.0, 5.0) == 100.0
    assert snap_to_grid(103.0, 5.0) == 105.0
    assert snap_to_grid(-102.0, 5.0) == -100.0
    assert snap_to_grid(0.0, 5.0) == 0.0


def test_snap_to_grid_zero_grid_is_identity():
    assert snap_to_grid(102.0, 0.0) == 102.0


def test_sample_height_bilinear_flat():
    hm = np.full((10, 10), 3.5, dtype=np.float32)
    z = sample_height_bilinear(hm, 100.0, 100.0, 25.0, 0.0, 0.0)
    assert z == pytest.approx(3.5)


def test_sample_height_bilinear_corners():
    hm = np.array([[0.0, 2.0], [4.0, 6.0]], dtype=np.float32)
    assert sample_height_bilinear(hm, 10.0, 10.0, 20.0, -10.0, -10.0) == pytest.approx(0.0)
    assert sample_height_bilinear(hm, 10.0, 10.0, 20.0, 10.0, 10.0) == pytest.approx(6.0)


def test_sample_height_bilinear_center_average():
    hm = np.array([[0.0, 2.0], [4.0, 6.0]], dtype=np.float32)
    assert sample_height_bilinear(hm, 10.0, 10.0, 20.0, 0.0, 0.0) == pytest.approx(3.0)


def test_sample_height_out_of_bounds_clamps():
    hm = np.full((5, 5), 1.0, dtype=np.float32)
    z = sample_height_bilinear(hm, 50.0, 50.0, 25.0, 1000.0, 1000.0)
    assert z == pytest.approx(1.0)
