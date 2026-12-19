"""Бинарная маска проходимости. ЕДИНСТВЕННЫЙ источник высот — smoothed_hm.

Формат surface_mask.bin:
  Заголовок 16 байт (little-endian):
    * 4 байта magic 'ICSM'
    * 4 байта cols (uint32)
    * 4 байта rows (uint32)
    * 4 байта step_mm (uint32)
  Тело: rows * cols байт (uint8_t).

Зимой: вода → SURFACE_ICE (9). [SURFACES_WINTER] переопределяет зоны.
Приоритет: [SURFACES] накладываются поверх воды (мосты/гати).
"""
import struct

import numpy as np

from core.domain.constants import (
    FORD_DEPTH_LIMIT_M,
    ICSM_MAGIC,
    SURFACE_DEEP_WATER,
    SURFACE_ICE,
    SURFACE_PLOWED_FIELD,
    SURFACE_SHALLOW_FORD,
)
from core.domain.units import m_to_mm

MASK_HEADER_SIZE = 16
MASK_HEADER_FMT = "<4sIII"


def build_surface_mask(map_obj, smoothed_hm: np.ndarray, step_m: int = 5):
    """Запекает типы грунтов в uint8-сетку. Источник высот — smoothed_hm.

    КРИТИЧНО: не читает map_obj.heightmap — иначе река видна в маске,
    но её не видно в PNG. Единый источник правды.
    """
    hw, hh = map_obj.half_width_m, map_obj.half_height_m
    cols = (hw * 2) // step_m
    rows = (hh * 2) // step_m
    mask = np.ones((rows, cols), dtype=np.uint8)  # 1: PLOWED_FIELD

    hm_rows, hm_cols = smoothed_hm.shape
    ys_src = np.linspace(0.0, 1.0, hm_rows)
    xs_src = np.linspace(0.0, 1.0, hm_cols)
    ys_dst = np.linspace(0.0, 1.0, rows)
    xs_dst = np.linspace(0.0, 1.0, cols)
    interp_r = np.array(
        [np.interp(xs_dst, xs_src, smoothed_hm[r]) for r in range(hm_rows)]
    )
    full_z = np.array(
        [np.interp(ys_dst, ys_src, interp_r[:, c]) for c in range(cols)]
    ).T

    if map_obj.season == "WINTER":
        mask[full_z < 0.0] = SURFACE_ICE
    else:
        mask[(full_z < 0.0) & (full_z >= FORD_DEPTH_LIMIT_M)] = SURFACE_SHALLOW_FORD
        mask[full_z < FORD_DEPTH_LIMIT_M] = SURFACE_DEEP_WATER

    scale = 1.0 / float(step_m)
    for s in map_obj.surfaces:
        c0 = int(np.clip((s.min_x_m + hw) * scale, 0, cols - 1))
        c1 = int(np.clip((s.max_x_m + hw) * scale, 0, cols - 1))
        r0 = int(np.clip((s.min_y_m + hh) * scale, 0, rows - 1))
        r1 = int(np.clip((s.max_y_m + hh) * scale, 0, rows - 1))
        mask[min(r0, r1):max(r0, r1) + 1, min(c0, c1):max(c0, c1) + 1] = np.uint8(
            s.surface_type
        )

    if map_obj.season == "WINTER":
        for s in getattr(map_obj, "surfaces_winter", []):
            c0 = int(np.clip((s.min_x_m + hw) * scale, 0, cols - 1))
            c1 = int(np.clip((s.max_x_m + hw) * scale, 0, cols - 1))
            r0 = int(np.clip((s.min_y_m + hh) * scale, 0, rows - 1))
            r1 = int(np.clip((s.max_y_m + hh) * scale, 0, rows - 1))
            mask[min(r0, r1):max(r0, r1) + 1, min(c0, c1):max(c0, c1) + 1] = np.uint8(
                s.surface_type
            )

    return mask, step_m


def save_surface_mask_bin(filepath: str, mask: np.ndarray, step_m: int) -> None:
    """Заголовок 16 байт + тело (rows*cols байт uint8).

    КРИТИЧНО: заголовок содержит step_mm — иначе C-парсер не сможет
    определить размер ячейки в метрах (баг: 12 байт вместо 16).
    """
    rows, cols = mask.shape
    header = struct.pack(
        MASK_HEADER_FMT,
        ICSM_MAGIC,
        int(cols),
        int(rows),
        int(m_to_mm(step_m)),
    )
    assert len(header) == MASK_HEADER_SIZE, (
        f"surface_mask.bin header must be {MASK_HEADER_SIZE} bytes, got {len(header)}"
    )
    with open(filepath, "wb") as f:
        f.write(header)
        f.write(mask.tobytes())
