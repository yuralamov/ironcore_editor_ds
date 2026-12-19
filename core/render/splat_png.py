"""RGBA-маска для PBR-шейдера C-клиента (1024x1024).

Каналы строго по спецификации (doc/01_SPECIFICATION.md §5):
  R = трава / лесная подстилка
  G = пашня / просёлок / грязь / щебень
  B = асфальт / щебень / каменистые склоны / бетон
  A = влажность / прибрежная отмель / вода / лёд

СПОСОБ РЕНДЕРА (важно):
  splat_map — 4 НЕЗАВИСИМЫХ весовых канала, а не RGBA-картинка с прозрачностью.
  QPainter с QColor(R, G, B, A=0) теряет RGB из-за premultiplied ARGB в Qt.
  Поэтому каждый тип грунта рендерится в ОТДЕЛЬНУЮ alpha-маску, затем
  маска записывается в целевой канал через numpy.
"""
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage, QPainter

from core.render.road_strokes import stroke_roads
from core.terrain.smoothing import build_smooth_z_grid

# surface_type -> (target_channel, intensity_at_full)
# Каналы: 0=R, 1=G, 2=B, 3=A
SURFACE_CHANNELS = {
    2: (2, 255),   # ASPHALT → B=255
    3: (1, 200),   # DIRT_ROAD → G=200
    4: (1, 120),   # SWAMP → G=120
    5: (3, 180),   # SHALLOW_FORD → A=180
    6: (3, 255),   # DEEP_WATER → A=255
    7: (2, 200),   # CONCRETE → B=200
    8: (1, 160),   # GRAVEL → G=160
    9: (3, 128),   # ICE → A=128
}


def _render_surfaces_alpha(map_obj, size_px: int, surface_types: tuple):
    """Рендерит указанные типы грунтов в alpha-маску (0..255).

    Возвращает ndarray (size_px, size_px) uint8 или None, если подходящих нет.
    """
    subset = [s for s in map_obj.surfaces if s.surface_type in surface_types]
    if not subset:
        return None

    img = QImage(size_px, size_px, QImage.Format_RGBA8888)
    img.fill(QColor(0, 0, 0, 0))
    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)

    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)
    scale = size_px / (2.0 * hw)

    def world_to_px(x_m: float, y_m: float) -> QPointF:
        return QPointF((x_m + hw) * scale, (y_m + hh) * scale)

    white_palette = {t: QColor(255, 255, 255, 255) for t in surface_types}
    stroke_roads(painter, subset, world_to_px, scale, white_palette)
    painter.end()

    arr = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(
        (size_px, size_px, 4)
    )
    return arr[:, :, 3].copy()


def save_splat_map_png(
    filepath: str, map_obj, smoothed_hm: np.ndarray, size_px: int = 1024
) -> None:
    """Сохраняет splat_map.png. Источник высот — smoothed_hm (единый с маской)."""
    full_z = build_smooth_z_grid(smoothed_hm, res=size_px)

    rgba = np.zeros((size_px, size_px, 4), dtype=np.uint8)
    # База: суша (трава + грунт, не вода)
    rgba[:, :, 0] = 200   # R: трава
    rgba[:, :, 1] = 60    # G: грунт
    rgba[:, :, 2] = 0     # B: асфальт
    rgba[:, :, 3] = 0     # A: вода

    # Вода из heightmap (A=255)
    water = full_z < 0.0
    if map_obj.season == "WINTER":
        rgba[water] = [40, 100, 0, 255]  # лёд: голубоватый, A=255
    else:
        rgba[water] = [0, 0, 0, 255]

    # SURFACES: каждый тип — в свой канал, через alpha-маску
    for surf_type, (channel, intensity) in SURFACE_CHANNELS.items():
        mask = _render_surfaces_alpha(map_obj, size_px, (surf_type,))
        if mask is None:
            continue
        weighted = (mask.astype(np.uint16) * intensity // 255).astype(np.uint8)
        rgba[:, :, channel] = np.maximum(rgba[:, :, channel], weighted)

    img = QImage(
        rgba.data, size_px, size_px, size_px * 4, QImage.Format_RGBA8888
    ).copy()
    img.save(filepath, "PNG")
