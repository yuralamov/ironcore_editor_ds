"""Проверка конверсий мм/м и yaw u16 — фундаментальный контракт с C."""
import pytest

from core.domain.units import (
    m_to_mm, mm_to_m, deg_to_ic_yaw, ic_yaw_to_deg,
    IC_YAW_FULL_CIRCLE,
)


@pytest.mark.parametrize("meters,mm", [
    (0.0, 0), (1.0, 1000), (1.5, 1500), (-2.25, -2250), (1000.0, 1_000_000),
])
def test_m_to_mm(meters, mm):
    assert m_to_mm(meters) == mm


@pytest.mark.parametrize("mm,meters", [
    (0, 0.0), (1000, 1.0), (1500, 1.5), (-2250, -2.25), (1_000_000, 1000.0),
])
def test_mm_to_m(mm, meters):
    assert mm_to_m(mm) == meters


def test_mm_roundtrip():
    for m in (0.0, 1.0, 12.345, -7.89, 500.0):
        assert mm_to_m(m_to_mm(m)) == pytest.approx(m, abs=1e-3)


@pytest.mark.parametrize("deg,units", [
    (0.0, 0), (90.0, 16384), (180.0, 32768), (270.0, 49152),
    (360.0, 0), (450.0, 16384), (-90.0, 49152),
])
def test_deg_to_ic_yaw(deg, units):
    assert deg_to_ic_yaw(deg) == units


def test_yaw_roundtrip_approx():
    for deg in (0.0, 45.0, 90.0, 123.456, 359.0):
        units = deg_to_ic_yaw(deg)
        back = ic_yaw_to_deg(units)
        assert back == pytest.approx(deg % 360.0, abs=360.0 / IC_YAW_FULL_CIRCLE)


def test_yaw_units_in_range():
    for deg in range(0, 360, 7):
        units = deg_to_ic_yaw(float(deg))
        assert 0 <= units < IC_YAW_FULL_CIRCLE
