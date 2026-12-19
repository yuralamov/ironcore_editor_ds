"""Чистые функции координатных преобразований. Без Qt-зависимостей.

Canvas вызывает их, а тесты могут проверять изолированно — без QWidget/QApplication.
"""
import math
from dataclasses import dataclass

import numpy as np


@dataclass
class ViewTransform:
    """Состояние world ↔ screen. zoom — пикселей на метр."""
    zoom: float = 0.35
    pan_x: float = 0.0
    pan_y: float = 0.0
    widget_w: int = 800
    widget_h: int = 600

    def world_to_screen(self, x_m: float, y_m: float) -> tuple:
        cx = self.widget_w / 2.0 + self.pan_x
        cy = self.widget_h / 2.0 + self.pan_y
        return cx + x_m * self.zoom, cy - y_m * self.zoom

    def screen_to_world(self, sx: float, sy: float) -> tuple:
        cx = self.widget_w / 2.0 + self.pan_x
        cy = self.widget_h / 2.0 + self.pan_y
        return (sx - cx) / self.zoom, -(sy - cy) / self.zoom


def snap_to_grid(value: float, grid: float) -> float:
    if grid <= 0:
        return value
    return round(value / grid) * grid


def sample_height_bilinear(
    heightmap: np.ndarray, hw: float, hh: float, step: float,
    x_m: float, y_m: float,
) -> float:
    rows, cols = heightmap.shape
    col_f = (x_m + hw) / step
    row_f = (y_m + hh) / step
    c0 = int(np.clip(math.floor(col_f), 0, cols - 2))
    r0 = int(np.clip(math.floor(row_f), 0, rows - 2))
    tx = float(np.clip(col_f - c0, 0.0, 1.0))
    ty = float(np.clip(row_f - r0, 0.0, 1.0))
    z00 = float(heightmap[r0, c0])
    z10 = float(heightmap[r0, c0 + 1])
    z01 = float(heightmap[r0 + 1, c0])
    z11 = float(heightmap[r0 + 1, c0 + 1])
    return (z00 * (1 - tx) + z10 * tx) * (1 - ty) + (z01 * (1 - tx) + z11 * tx) * ty
