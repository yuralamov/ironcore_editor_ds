"""Штабная топографическая карта (2048x2048) — планшет C-клиента.

Порядок слоёв (снизу вверх):
  1. BASE_SURFACE (если включён) — цвет базовой поверхности
  2. Гипсометрический фон высот и градация глубин (полупрозрачный при базе)
  3. Леса (органические полигоны, обрезка по воде)
  4. Изогипсы + бергштрихи + отметки вершин/глубин
  5. Дороги и грунты (через road_strokes)
  6. Здания и укрытия
  7. Координатная сетка
  8. [опционально] Тактический оверлей (базы, спавны, CP)
"""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QImage, QPainter, QPainterPath, QPen,
)

from core.domain.layers_keys import (
    ALL_LAYERS, BASE_SURFACE, CONTOURS, HEIGHTMAP, OBSTACLES,
    SURFACES, TACTICAL, TACTICAL_SYMBOLS, VEGETATION,
)
from core.render.road_strokes import TACTICAL_PALETTE, stroke_roads
from core.render.tactical_symbols import draw_tactical_symbol
from core.terrain.contours import extract_contours
from core.terrain.smoothing import build_smooth_z_grid


def _sample_grad_down(hm, hw, hh, step, xm, ym):
    rows, cols = hm.shape
    c = int(np.clip(round((xm + hw) / step), 1, cols - 2))
    r = int(np.clip(round((ym + hh) / step), 1, rows - 2))
    dz_dx = float(hm[r, c + 1] - hm[r, c - 1])
    dz_dy = float(hm[r + 1, c] - hm[r - 1, c])
    vx, vy = -dz_dx, dz_dy
    length = math.hypot(vx, vy)
    return (vx / length, vy / length) if length > 1e-5 else (0.0, 0.0)


def _render_base_surface(painter, map_obj, map_rect):
    """Залить прямоугольник карты цветом базовой поверхности."""
    surf_type = getattr(map_obj, "base_surface_type", 1)
    color = TACTICAL_PALETTE.get(surf_type)
    if color is None:
        # fallback: для типа 1 (трава) — бежевый, для остальных — серый
        color = QColor(180, 175, 140) if surf_type == 1 else QColor(120, 120, 120)
    painter.fillRect(map_rect, color)


def _render_hypsometric(painter, full_z, is_winter, target_rect, land_alpha=255):
    res = full_z.shape[0]
    rgba = np.zeros((res, res, 4), dtype=np.uint8)
    z_max = max(5.0, float(np.max(full_z)))

    land = full_z >= 0.0
    t_land = np.clip(full_z[land] / z_max, 0.0, 1.0)
    if is_winter:
        rgba[land, 0] = (232 - t_land * 28).astype(np.uint8)
        rgba[land, 1] = (238 - t_land * 24).astype(np.uint8)
        rgba[land, 2] = (244 - t_land * 18).astype(np.uint8)
    else:
        rgba[land, 0] = (236 - t_land * 32).astype(np.uint8)
        rgba[land, 1] = (230 - t_land * 48).astype(np.uint8)
        rgba[land, 2] = (212 - t_land * 62).astype(np.uint8)
    rgba[land, 3] = land_alpha

    water = full_z < 0.0
    if is_winter:
        rgba[water] = [182, 220, 242, 255]
    else:
        depth = np.clip(-full_z[water], 0.0, 3.5) / 3.5
        rgba[water, 0] = (128 - depth * 95).astype(np.uint8)
        rgba[water, 1] = (205 - depth * 108).astype(np.uint8)
        rgba[water, 2] = (240 - depth * 65).astype(np.uint8)
        rgba[water, 3] = 255

    img = QImage(rgba.data, res, res, res * 4, QImage.Format_RGBA8888)
    painter.drawImage(target_rect, img)


def _render_forests(painter, map_obj, full_z, is_winter, map_rect):
    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)
    res = full_z.shape[0]

    forest_img = QImage(res, res, QImage.Format_ARGB32)
    forest_img.fill(Qt.transparent)
    fp = QPainter(forest_img)
    fp.setRenderHint(QPainter.Antialiasing)
    f_scale = res / (2.0 * hw)
    rng = np.random.default_rng(101)

    for v in map_obj.vegetation:
        cx_f = (v.center_x_m + hw) * f_scale
        cy_f = (hh - v.center_y_m) * f_scale
        r_f = v.radius_m * f_scale
        alpha = int(np.clip(65 + v.tree_density * 75, 60, 145))
        if is_winter:
            fill_col = QColor(145, 185, 165, alpha)
            border_col = QColor(85, 125, 110, 210)
        else:
            fill_col = QColor(68, 148, 74, alpha)
            border_col = QColor(42, 102, 48, 220)

        poly = QPainterPath()
        n_pts = 18
        for i in range(n_pts):
            ang = (2.0 * math.pi * i) / n_pts
            wobble = (
                0.78
                + 0.32
                * math.sin(ang * 3.0 + v.center_x_m * 0.01)
                * math.cos(ang * 2.0 + v.center_y_m * 0.01)
            )
            px = cx_f + math.cos(ang) * r_f * wobble
            py = cy_f + math.sin(ang) * r_f * wobble
            if i == 0:
                poly.moveTo(px, py)
            else:
                poly.lineTo(px, py)
        poly.closeSubpath()

        fp.setPen(QPen(border_col, 1.2))
        fp.setBrush(QBrush(fill_col))
        fp.drawPath(poly)

        n_marks = int(np.clip(v.radius_m * 0.14 * v.tree_density, 5, 30))
        fp.setBrush(Qt.NoBrush)
        for _ in range(n_marks):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0, r_f * 0.68)
            fp.drawEllipse(
                QPointF(cx_f + math.cos(ang) * dist, cy_f + math.sin(ang) * dist),
                1.5, 1.5,
            )
    fp.end()

    ptr = forest_img.bits()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape((res, res, 4)).copy()
    # Обрезка по воде (только где z<0; пустые карты имеют z=0 — не обрезаются)
    arr[full_z < 0.0, 3] = 0
    clean = QImage(arr.data, res, res, res * 4, QImage.Format_ARGB32)
    painter.drawImage(map_rect, clean)


def _render_contours(painter, map_obj, hm, w2s, scale):
    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)
    step = float(map_obj.height_step_m)
    contours = extract_contours(hm, hw, hh, step, interval_m=2.5)

    pen_minor = QPen(QColor(155, 110, 70, 145), max(0.8, 0.55 * scale))
    pen_major = QPen(QColor(125, 78, 40, 230), max(1.5, 1.1 * scale))
    font_sz = max(7, int(round(5.5 * scale)))
    painter.setFont(QFont("Sans", font_sz, QFont.Bold))

    major_idx = 0
    for lvl, x1, y1, x2, y2 in contours:
        is_major = abs(lvl % 10.0) < 0.05
        painter.setPen(pen_major if is_major else pen_minor)
        painter.drawLine(w2s(x1, y1), w2s(x2, y2))
        if is_major:
            major_idx += 1
            mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
            pm = w2s(mx, my)
            if major_idx % 10 == 0:
                dx, dy = _sample_grad_down(hm, hw, hh, step, mx, my)
                if dx != 0.0 or dy != 0.0:
                    tick = max(4.0, 3.5 * scale)
                    painter.drawLine(
                        pm, QPointF(pm.x() + dx * tick, pm.y() + dy * tick)
                    )
            if major_idx % 28 == 0:
                txt = f"{int(round(lvl))}"
                box = QRectF(pm.x() - 14, pm.y() - 8, 28, 16)
                painter.fillRect(box, QColor(245, 240, 228, 200))
                painter.setPen(QPen(QColor(95, 55, 25), 1.0))
                painter.drawText(box, Qt.AlignCenter, txt)


def _render_obstacles(painter, map_obj, w2s, scale):
    for o in map_obj.obstacles:
        painter.save()
        painter.translate(w2s(o.center_x_m, o.center_y_m))
        painter.rotate(-o.yaw_deg)
        w_px, l_px = o.width_m * scale, o.length_m * scale
        painter.setPen(QPen(QColor(20, 20, 20), max(0.8, 0.7 * scale)))
        painter.setBrush(QColor(48, 50, 54, 240))
        painter.drawRect(QRectF(-w_px / 2, -l_px / 2, w_px, l_px))
        painter.restore()


def _render_symbols(painter, map_obj, w2s, scale):
    for sym in getattr(map_obj, "tactical_symbols", []):
        draw_tactical_symbol(painter, w2s, sym, scale)


def _render_peaks_depths(painter, map_obj, hm, w2s, scale):
    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)
    step = float(map_obj.height_step_m)
    painter.setFont(QFont("Sans", max(7, int(round(6.0 * scale))), QFont.Bold))
    rows, cols = hm.shape
    for r in range(2, rows - 2, 4):
        for c in range(2, cols - 2, 4):
            patch = hm[r - 2:r + 3, c - 2:c + 3]
            val = float(hm[r, c])
            xm = -hw + c * step
            ym = -hh + r * step
            pm = w2s(xm, ym)
            if val > 12.0 and val >= float(np.max(patch)) - 0.01:
                painter.setPen(QPen(QColor(40, 25, 15), 1.5))
                painter.setBrush(QColor(40, 25, 15))
                painter.drawEllipse(pm, 2.5, 2.5)
                box = QRectF(pm.x() + 4, pm.y() - 9, 36, 16)
                painter.fillRect(box, QColor(245, 240, 228, 210))
                painter.drawText(box, Qt.AlignCenter, f"{val:.1f}")
            elif val < -1.2 and val <= float(np.min(patch)) + 0.01:
                painter.setPen(QPen(QColor(15, 55, 115), 1.0))
                box = QRectF(pm.x() - 16, pm.y() - 8, 32, 15)
                painter.drawText(box, Qt.AlignCenter, f"{val:.1f}")


def _render_grid(painter, w2s, hw):
    painter.setPen(QPen(QColor(120, 90, 60, 75), 1.2))
    for x in range(-int(hw), int(hw) + 1, 200):
        painter.drawLine(w2s(x, -hw), w2s(x, hw))
        painter.drawLine(w2s(-hw, x), w2s(hw, x))


def _render_tactical_overlay(painter, map_obj, w2s, scale, include_spawns: bool = False):
    """Тактический оверлей для tactical_2d.png.

    BASE (ангары) и CAPTURE_POINT — оставляем (статические зоны).
    """
    painter.setFont(QFont("Sans", max(8, int(round(6.0 * scale))), QFont.Bold))
    for b in map_obj.bases:
        color = (
            QColor(40, 130, 75, 180) if b.team == "ALPHA"
            else QColor(185, 55, 55, 180)
        )
        rect = QRectF(
            w2s(b.min_x_m, b.max_y_m), w2s(b.max_x_m, b.min_y_m)
        ).normalized()
        painter.setPen(QPen(color, 2.0, Qt.DashDotLine))
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), 45))
        painter.drawRect(rect)
        painter.drawText(rect, Qt.AlignCenter, f"АНГАР {b.team}")

    if include_spawns:
        for s in map_obj.spawns:
            c = w2s(s.x_m, s.y_m)
            color = (
                QColor(40, 130, 75) if s.team == "ALPHA"
                else QColor(185, 55, 55)
            )
            painter.setPen(QPen(color, 2.0))
            painter.setBrush(color)
            painter.drawEllipse(c, 8, 8)
            painter.drawLine(c, w2s(s.x_m + 15, s.y_m))

    for cp in map_obj.capture_points:
        c = w2s(cp.x_m, cp.y_m)
        r_px = cp.radius_m * scale
        painter.setPen(QPen(QColor(220, 170, 30), 2.0, Qt.DashLine))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(c, r_px, r_px)
        painter.drawText(
            QRectF(c.x() - 20, c.y() - 10, 40, 20),
            Qt.AlignCenter,
            f"CP-{cp.point_id}",
        )


def draw_tactical_map_layers(painter, map_obj, hm, w2s, scale, layers=None):
    """Оркестратор слоёв. layers — dict {layer_key: bool} из layers_keys."""
    if layers is None:
        layers = {k: True for k in ALL_LAYERS}

    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)
    is_winter = map_obj.season == "WINTER"
    map_rect = QRectF(w2s(-hw, hh), w2s(hw, -hh))
    full_z = build_smooth_z_grid(hm, res=512)

    # 1. BASE_SURFACE — самый нижний слой
    if layers.get(BASE_SURFACE, True):
        _render_base_surface(painter, map_obj, map_rect)

    # 2. Гипсометрия (полупрозрачная при включённой базе)
    if layers.get(HEIGHTMAP, True):
        base_visible = layers.get(BASE_SURFACE, True)
        _render_hypsometric(
            painter, full_z, is_winter, map_rect,
            land_alpha=180 if base_visible else 255,
        )
    else:
        painter.fillRect(
            map_rect,
            QColor("#E4EBF0") if is_winter else QColor("#EBE6D7"),
        )

    # 3. Леса
    if layers.get(VEGETATION, True):
        _render_forests(painter, map_obj, full_z, is_winter, map_rect)

    # 4. Изогипсы
    if layers.get(CONTOURS, True):
        _render_contours(painter, map_obj, hm, w2s, scale)

    # 5. Дороги
    if layers.get(SURFACES, True):
        stroke_roads(
            painter, map_obj.surfaces, w2s, scale,
            TACTICAL_PALETTE, composition_mode=None,
        )

    # 6. Здания
    if layers.get(OBSTACLES, True):
        _render_obstacles(painter, map_obj, w2s, scale)

    # 7. Тактические знаки (поверх зданий)
    if layers.get(TACTICAL_SYMBOLS, True):
        _render_symbols(painter, map_obj, w2s, scale)

    # 8. Отметки вершин/глубин
    if layers.get(CONTOURS, True):
        _render_peaks_depths(painter, map_obj, hm, w2s, scale)


def render_tactical_2d_png(
    filepath: str,
    map_obj,
    smoothed_hm: np.ndarray,
    size_px: int = 2048,
    include_tactical_overlay: bool = True,
) -> None:
    """Финальный рендер tactical_2d.png."""
    img = QImage(size_px, size_px, QImage.Format_ARGB32)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)

    hw = float(map_obj.half_width_m)
    scale = size_px / (2.0 * hw)
    cx = cy = size_px / 2.0

    def w2s(xm, ym):
        return QPointF(cx + xm * scale, cy - ym * scale)

    draw_tactical_map_layers(painter, map_obj, smoothed_hm, w2s, scale)
    _render_grid(painter, w2s, hw)

    if include_tactical_overlay:
        _render_tactical_overlay(painter, map_obj, w2s, scale)

    painter.end()
    img.save(filepath, "PNG")
