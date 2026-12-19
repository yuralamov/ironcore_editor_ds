"""Границы сетки 8x8: sector_id в 0..63, углы и центр."""
import pytest

from core.exporters.sector_id import calc_sector_id

HW, HH = 1000.0, 1000.0


@pytest.mark.parametrize("x,y,expected", [
    (-1000.0, -1000.0, 0),
    (1000.0, 1000.0, 63),
    (-999.9, 999.9, 56),
    (999.9, -999.9, 7),
    (0.0, 0.0, 36),
])
def test_sector_id_positions(x, y, expected):
    assert calc_sector_id(x, y, HW, HH) == expected


def test_sector_id_in_range():
    for x in range(-1000, 1001, 125):
        for y in range(-1000, 1001, 125):
            sid = calc_sector_id(float(x), float(y), HW, HH)
            assert 0 <= sid < 64
