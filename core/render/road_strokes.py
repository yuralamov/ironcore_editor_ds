"""Одна реализация рисования дорог и больших SURFACES.

Используется в:
  * core/render/splat_png.py
  * core/render/tactical_2d.py

Устраняет тройное дублирование из старого проекта.
"""
import math
from typing import Callable, Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen


def stroke_roads(
    painter: QPainter,
    surfaces: list,
    world_to_px: Callable[[float, float], QPointF],
    scale_px_per_m: float,
    palette: Dict[int, QColor],
    short_segment_max_m: float = 45.0,
    connect_max_gap_m: float = 40.0,
    asphalt_width_m: float = 7.0,
    dirt_width_m: float = 4.5,
    composition_mode: Optional[QPainter.CompositionMode] = None,
) -> None:
    """Рисует SURFACES: короткие сегменты — линией, длинные — прямоугольником."""
    if composition_mode is not None:
        painter.setCompositionMode(composition_mode)

    prev_pt: Optional[QPointF] = None
    prev_type: Optional[int] = None

    for s in surfaces:
        color = palette.get(s.surface_type)
        if color is None:
            prev_pt = None
            prev_type = None
            continue

        w_m = abs(s.max_x_m - s.min_x_m)
        h_m = abs(s.max_y_m - s.min_y_m)
        is_short = s.surface_type in (2, 3) and max(w_m, h_m) <= short_segment_max_m

        if is_short:
            cx = (s.min_x_m + s.max_x_m) * 0.5
            cy = (s.min_y_m + s.max_y_m) * 0.5
            curr_pt = world_to_px(cx, cy)
            width_m = asphalt_width_m if s.surface_type == 2 else dirt_width_m
            width_px = max(2.0, width_m * scale_px_per_m)
            painter.setPen(QPen(color, width_px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

            if prev_pt is not None and prev_type == s.surface_type:
                dist_m = math.hypot(
                    curr_pt.x() - prev_pt.x(), curr_pt.y() - prev_pt.y()
                ) / max(scale_px_per_m, 1e-5)
                if dist_m <= connect_max_gap_m:
                    painter.drawLine(prev_pt, curr_pt)
                else:
                    painter.drawPoint(curr_pt)
            else:
                painter.drawPoint(curr_pt)
            prev_pt = curr_pt
            prev_type = s.surface_type
        else:
            prev_pt = None
            prev_type = None
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(color))
            p1 = world_to_px(s.min_x_m, s.max_y_m)
            p2 = world_to_px(s.max_x_m, s.min_y_m)
            painter.drawRect(QRectF(p1, p2).normalized())

    if composition_mode is not None:
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)


# Палитры для рендереров

# В splat_map каналы: R=трава, G=грунт, B=асфальт, A=вода/влага.
SPLAT_PALETTE = {
    2: QColor(0, 0, 255, 0),      # ASPHALT:  B=255, A=0
    3: QColor(0, 200, 0, 0),      # DIRT_ROAD: G=200
    4: QColor(0, 120, 0, 128),    # SWAMP:    G=120, A=128
    5: QColor(0, 0, 0, 180),      # SHALLOW_FORD: A=180
    6: QColor(0, 0, 0, 255),      # DEEP_WATER:   A=255
    7: QColor(0, 0, 200, 0),      # CONCRETE: B=200
    8: QColor(0, 160, 0, 0),      # GRAVEL:   G=160
    9: QColor(128, 128, 255, 128),# ICE:      R/G/B+ A=128 (лёд)
}

# В tactical_2d — обычные цвета с alpha (SourceOver)
TACTICAL_PALETTE = {
    2: QColor(52, 54, 58, 240),      # Шоссе
    3: QColor(148, 108, 62, 225),    # Просёлок
    4: QColor(98, 115, 76, 190),     # Болото
    7: QColor(150, 150, 155, 240),   # Бетон
    8: QColor(110, 100, 90, 230),    # Щебень
    9: QColor(200, 220, 240, 240),   # Лёд
}
