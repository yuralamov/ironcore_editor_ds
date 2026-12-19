"""Индекс сектора 8x8 для быстрого поиска препятствий на C-сервере."""
import numpy as np

from core.domain.constants import SECTOR_GRID_SIZE


def calc_sector_id(x_m: float, y_m: float, half_w_m: float, half_h_m: float) -> int:
    """Индекс 0..63 (row * 8 + col). Края карты попадают в последний сектор."""
    nx = np.clip((x_m + half_w_m) / max(1e-5, 2.0 * half_w_m), 0.0, 0.9999)
    ny = np.clip((y_m + half_h_m) / max(1e-5, 2.0 * half_h_m), 0.0, 0.9999)
    col = int(nx * SECTOR_GRID_SIZE)
    row = int(ny * SECTOR_GRID_SIZE)
    return row * SECTOR_GRID_SIZE + col
