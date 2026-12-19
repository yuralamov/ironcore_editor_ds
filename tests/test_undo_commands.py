"""Команды Undo: изоляция, сохранение массива, работа с коллекциями."""
import numpy as np
import pytest

from core.domain.layers import ObstacleBox, VegetationZone
from core.domain.map_model import IronCoreMap
from core.undo.commands import (
    AddObjectCommand, MoveObjectCommand, PaintHeightmapCommand,
    RemoveObjectCommand, position_fields, snapshot,
)


def test_paint_only_touches_bbox():
    hm = np.zeros((10, 10), dtype=np.float32)
    bbox = (slice(3, 6), slice(4, 7))
    before = np.zeros((3, 3), dtype=np.float32)
    after = np.full((3, 3), 5.0, dtype=np.float32)
    hm[bbox] = after

    cmd = PaintHeightmapCommand(hm, bbox, before, after)
    cmd.revert()
    assert np.all(hm == 0.0)
    cmd.apply()
    assert np.array_equal(hm[bbox], after)
    mask = np.ones_like(hm, dtype=bool)
    mask[bbox] = False
    assert np.all(hm[mask] == 0.0)


def test_paint_does_not_replace_array():
    hm = np.zeros((10, 10), dtype=np.float32)
    original_id = id(hm)
    bbox = (slice(2, 4), slice(2, 4))
    before = np.zeros((2, 2), dtype=np.float32)
    after = np.full((2, 2), 1.0, dtype=np.float32)
    hm[bbox] = after

    cmd = PaintHeightmapCommand(hm, bbox, before, after)
    cmd.revert()
    cmd.apply()
    cmd.revert()
    assert id(hm) == original_id


def test_add_object():
    m = IronCoreMap(name="T", half_width_m=100, half_height_m=100)
    obs = ObstacleBox("brick_house", 0, 0, 14, 22, 8)
    cmd = AddObjectCommand(m, "obstacles", obs)
    assert len(m.obstacles) == 0
    cmd.apply()
    assert len(m.obstacles) == 1
    cmd.revert()
    assert len(m.obstacles) == 0


def test_add_object_unknown_collection_raises():
    m = IronCoreMap()
    with pytest.raises(AttributeError, match="no collection"):
        AddObjectCommand(m, "wrong_collection", object()).apply()


def test_remove_object_restores_index():
    m = IronCoreMap()
    a = ObstacleBox("a", 0, 0, 10, 10, 5)
    b = ObstacleBox("b", 1, 1, 10, 10, 5)
    c = ObstacleBox("c", 2, 2, 10, 10, 5)
    m.obstacles = [a, b, c]

    cmd = RemoveObjectCommand(m, "obstacles", b)
    cmd.apply()
    assert m.obstacles == [a, c]
    cmd.revert()
    assert m.obstacles == [a, b, c]
    assert m.obstacles[1] is b


def test_move_obstacle():
    obs = ObstacleBox("brick_house", 0.0, 0.0, 14, 22, 8, 0.0)
    before = {"center_x_m": 0.0, "center_y_m": 0.0, "yaw_deg": 0.0}
    after = {"center_x_m": 100.0, "center_y_m": 50.0, "yaw_deg": 45.0}
    cmd = MoveObjectCommand(obs, before, after)
    cmd.apply()
    assert obs.center_x_m == 100.0
    cmd.revert()
    assert obs.center_x_m == 0.0


def test_position_fields_auto_detect():
    obs = ObstacleBox("x", 0, 0, 10, 10, 5)
    assert position_fields(obs) == ("center_x_m", "center_y_m", "yaw_deg")
    veg = VegetationZone("pine", 0, 0, 50)
    assert position_fields(veg) == ("center_x_m", "center_y_m", "yaw_deg")


def test_snapshot_captures_only_existing_fields():
    obs = ObstacleBox("x", 1.0, 2.0, 10, 10, 5, 30.0)
    snap = snapshot(obs, position_fields(obs))
    assert snap == {"center_x_m": 1.0, "center_y_m": 2.0, "yaw_deg": 30.0}
