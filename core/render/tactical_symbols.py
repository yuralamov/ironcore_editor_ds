"""Отрисовка условных знаков (СССР/РФ) на tactical_2d.png."""
import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF,
)

SYMBOL_COLOR = QColor(30, 30, 30, 230)
SYMBOL_FILL = QColor(30, 30, 30, 80)


def _draw_at_hedgehog(painter, w2s, cx, cy, scale, size_m, yaw_deg):
    r = size_m * scale * 0.5
    pt = w2s(cx, cy)
    pen_w = max(1.2, 0.55 * scale)
    painter.setPen(QPen(SYMBOL_COLOR, pen_w))
    painter.setBrush(Qt.NoBrush)
    painter.drawLine(QPointF(pt.x() - r, pt.y() - r), QPointF(pt.x() + r, pt.y() + r))
    painter.drawLine(QPointF(pt.x() - r, pt.y() + r), QPointF(pt.x() + r, pt.y() - r))
    h = r * 0.35
    pen_w2 = max(1.0, 0.45 * scale)
    painter.setPen(QPen(SYMBOL_COLOR, pen_w2))
    for dx, dy, sx, sy in (
        (-r, -r, +h, 0), (-r, -r, 0, +h),
        (+r, -r, -h, 0), (+r, -r, 0, +h),
        (-r, +r, +h, 0), (-r, +r, 0, -h),
        (+r, +r, -h, 0), (+r, +r, 0, -h),
    ):
        painter.drawLine(
            QPointF(pt.x() + dx, pt.y() + dy),
            QPointF(pt.x() + dx + sx, pt.y() + dy + sy),
        )


def _draw_dragon_teeth(painter, w2s, cx, cy, scale, size_m, yaw_deg):
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(lx, ly):
        return cx + lx * ca - ly * sa, cy + lx * sa + ly * ca

    step = size_m / 3.0
    tooth_w = size_m / 6.0
    painter.setPen(QPen(SYMBOL_COLOR, max(0.9, 0.4 * scale)))
    painter.setBrush(QBrush(SYMBOL_FILL))

    for i in range(3):
        x_off = (i - 1) * step
        pts_local = [
            (x_off - tooth_w * 0.5, -step * 0.35),
            (x_off + tooth_w * 0.5, -step * 0.35),
            (x_off + tooth_w * 0.8,  step * 0.35),
            (x_off - tooth_w * 0.8,  step * 0.35),
        ]
        poly = QPolygonF([w2s(*rot(lx, ly)) for lx, ly in pts_local])
        painter.drawPolygon(poly)


def _draw_minefield(painter, w2s, cx, cy, radius_m, scale, label):
    r_px = max(4.0, radius_m * scale)
    pt = w2s(cx, cy)
    painter.setPen(QPen(SYMBOL_COLOR, max(1.0, 0.5 * scale), Qt.DashLine))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(pt, r_px, r_px)

    font_sz = max(8, int(min(12.0, 10.0 * scale)))
    painter.setFont(QFont("Sans", font_sz, QFont.Bold))
    painter.setPen(QPen(SYMBOL_COLOR, 1.0))
    box = QRectF(pt.x() - r_px, pt.y() - font_sz * 0.8, 2 * r_px, font_sz * 1.6)
    painter.drawText(box, Qt.AlignCenter, label)


def _draw_abatis(painter, w2s, cx, cy, radius_m, scale, yaw_deg):
    r_px = max(4.0, radius_m * scale)
    pt = w2s(cx, cy)

    painter.save()
    path = QPainterPath()
    path.addEllipse(pt, r_px, r_px)
    painter.setClipPath(path)

    painter.setPen(QPen(SYMBOL_COLOR, max(0.7, 0.3 * scale)))
    painter.setBrush(QBrush(SYMBOL_FILL))
    painter.drawEllipse(pt, r_px, r_px)
    painter.setBrush(Qt.NoBrush)

    step = max(3.0, r_px / 3.0)
    n = int(2 * r_px / step) + 2
    for i in range(-n, n + 1):
        x_off = i * step
        painter.drawLine(
            QPointF(pt.x() + x_off - r_px, pt.y() - r_px),
            QPointF(pt.x() + x_off + r_px, pt.y() + r_px),
        )
    painter.restore()

    painter.setPen(QPen(SYMBOL_COLOR, max(1.0, 0.5 * scale)))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(pt, r_px, r_px)


WorldToPx = Callable[[float, float], QPointF]


def draw_tactical_symbol(painter: QPainter, w2s: WorldToPx, sym, scale: float) -> None:
    """Рисует один знак. scale — пикселей на метр."""
    if sym.symbol_id == "at_hedgehog":
        _draw_at_hedgehog(painter, w2s, sym.center_x_m, sym.center_y_m, scale, 8.0, sym.yaw_deg)
    elif sym.symbol_id == "dragon_teeth":
        _draw_dragon_teeth(painter, w2s, sym.center_x_m, sym.center_y_m, scale, 12.0, sym.yaw_deg)
    elif sym.symbol_id == "minefield_at":
        _draw_minefield(painter, w2s, sym.center_x_m, sym.center_y_m, sym.radius_m or 30.0, scale, "ПТМ")
    elif sym.symbol_id == "minefield_ap":
        _draw_minefield(painter, w2s, sym.center_x_m, sym.center_y_m, sym.radius_m or 30.0, scale, "ППМ")
    elif sym.symbol_id == "abatis":
        _draw_abatis(painter, w2s, sym.center_x_m, sym.center_y_m, sym.radius_m or 20.0, scale, sym.yaw_deg)
    # неизвестные symbol_id — молча пропускаем (forward-compat)
