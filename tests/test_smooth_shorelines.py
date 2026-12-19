"""Регрессия бага 'на карте реки нет, а танк утонул'."""
import numpy as np

from core.terrain.smoothing import smooth_shorelines


def test_river_not_filled_by_smoothing():
    hm = np.full((21, 21), 5.0, dtype=np.float32)
    hm[9:12, :] = -2.5

    original_min = float(np.min(hm))
    original_water_count = int(np.sum(hm < 0))

    smoothed = smooth_shorelines(hm, step_m=25.0, iterations=4)

    assert float(np.min(smoothed)) <= original_min + 1e-3
    assert int(np.sum(smoothed < 0)) >= original_water_count
    assert float(smoothed[10, 10]) < 0
    edge_diff_before = float(abs(hm[9, 5] - hm[8, 5]))
    edge_diff_after = float(abs(smoothed[9, 5] - smoothed[8, 5]))
    assert edge_diff_after < edge_diff_before


def test_smoothing_does_not_mutate_input():
    hm = np.full((10, 10), 3.0, dtype=np.float32)
    hm[4:6, :] = -1.0
    before = hm.copy()
    _ = smooth_shorelines(hm, step_m=25.0)
    assert np.array_equal(hm, before)


def test_winter_clone_preserves_heightmap():
    from core.domain.map_model import IronCoreMap

    m = IronCoreMap(name="River", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[10, :] = -3.0
    original = m.heightmap.copy()

    winter = m.create_winter_frozen_clone()

    assert np.array_equal(winter.heightmap, original)
    assert winter.season == "WINTER"
    assert winter.default_weather == "SNOW"
    assert m.season == "SUMMER"
