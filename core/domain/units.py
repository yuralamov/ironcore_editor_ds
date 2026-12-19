"""Конверсии единиц: метры <-> миллиметры, градусы <-> ic-yaw (uint16).

Контракт с C-проектом:
  * Метры (float) — внутренние единицы редактора.
  * Миллиметры (int32) — единицы выходного формата map.icmap.
  * Yaw: 0..65535 (uint16). 0 = +X (Восток), 16384 = +Y (Север).
"""

IC_YAW_FULL_CIRCLE = 65536
IC_YAW_UNITS_PER_DEG = IC_YAW_FULL_CIRCLE / 360.0


def m_to_mm(meters: float) -> int:
    """Метры (float) -> целые миллиметры."""
    return int(round(float(meters) * 1000.0))


def mm_to_m(millimeters: int) -> float:
    """Миллиметры (int) -> метры (float)."""
    return float(millimeters) / 1000.0


def deg_to_ic_yaw(deg: float) -> int:
    """Градусы 0..360 -> uint16 0..65535 (с нормализацией)."""
    deg_norm = float(deg) % 360.0
    return int(round(deg_norm * IC_YAW_UNITS_PER_DEG)) & 0xFFFF


def ic_yaw_to_deg(yaw_u16: int) -> float:
    """uint16 0..65535 -> градусы 0..360."""
    return (int(yaw_u16) & 0xFFFF) * 360.0 / IC_YAW_FULL_CIRCLE
