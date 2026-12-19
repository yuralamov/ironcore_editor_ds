"""Кисть рельефа: BrushContext (кэш сетки) + TerrainBrush (применение).

Отличия от старого apply_brush:
  * BrushContext создаётся ОДИН РАЗ при смене карты, кэширует meshgrid;
  * кисть работает по ЛОКАЛЬНОМУ bbox, а не по всей карте;
  * сила применяется через dt (strength_per_sec), а не per-event;
  * spacing_m отсекает слишком частые применения при медленном движении;
  * falloff настраивается: COS2 / SMOOTHSTEP / LINEAR;
  * SMOOTH расширяет bbox на 1 клетку, чтобы края окна были корректны.
"""
from dataclasses import dataclass, field
from typing import Optional, Tuple

import numpy as np

FALLOFF_MODES = ("COS2", "SMOOTHSTEP", "LINEAR")
BRUSH_MODES = ("RAISE", "LOWER", "SMOOTH", "PLATEAU", "RIVER", "FORD", "FLATTEN_TO")


@dataclass
class BrushContext:
    """Кэш координатной сетки. Создаётся при смене карты."""
    heightmap: np.ndarray
    half_width_m: float
    half_height_m: float
    height_step_m: float

    _gx: np.ndarray = field(init=False, repr=False)
    _gy: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        rows, cols = self.heightmap.shape
        xs = np.linspace(-self.half_width_m, self.half_width_m, cols)
        ys = np.linspace(-self.half_height_m, self.half_height_m, rows)
        self._gx, self._gy = np.meshgrid(xs, ys)

    def bbox_indices(
        self, x_m: float, y_m: float, radius_m: float, pad_cells: int = 0
    ) -> Tuple[slice, slice]:
        """Индексы локального окна heightmap, покрывающего [x±r, y±r]."""
        rows, cols = self.heightmap.shape
        pad = pad_cells * self.height_step_m
        r = radius_m + pad
        row_min = int(np.floor((y_m - r + self.half_height_m) / self.height_step_m))
        row_max = int(np.ceil((y_m + r + self.half_height_m) / self.height_step_m)) + 1
        col_min = int(np.floor((x_m - r + self.half_width_m) / self.height_step_m))
        col_max = int(np.ceil((x_m + r + self.half_width_m) / self.height_step_m)) + 1
        return (
            slice(max(0, row_min), min(rows, row_max)),
            slice(max(0, col_min), min(cols, col_max)),
        )

    def local_grid(self, rs: slice, cs: slice) -> Tuple[np.ndarray, np.ndarray]:
        return self._gx[rs, cs], self._gy[rs, cs]


def _compute_falloff(dist: np.ndarray, radius: float, mode: str) -> np.ndarray:
    if mode == "COS2":
        return np.cos((dist / radius) * (np.pi / 2.0)) ** 2
    if mode == "SMOOTHSTEP":
        t = np.clip(dist / radius, 0.0, 1.0)
        return 1.0 - (t * t * (3.0 - 2.0 * t))
    if mode == "LINEAR":
        return np.clip(1.0 - dist / radius, 0.0, 1.0)
    raise ValueError(f"Unknown falloff mode: {mode}")


@dataclass
class TerrainBrush:
    """Кисть рельефа. Один экземпляр на инструмент в UI."""
    ctx: BrushContext
    mode: str = "RAISE"
    radius_m: float = 100.0
    falloff: str = "COS2"
    spacing_m: float = 2.0

    _last_x: Optional[float] = field(default=None, init=False)
    _last_y: Optional[float] = field(default=None, init=False)

    def reset_stroke(self) -> None:
        """Вызывается на mousePress — начало нового штриха."""
        self._last_x = None
        self._last_y = None

    def stroke(self, x_m: float, y_m: float, dt_sec: float, strength_per_sec: float):
        """Применение в UI (mouseMove). Сила умножается на dt, spacing отсекает.

        Возвращает True, если кисть реально применилась.
        """
        if self._last_x is not None:
            dist = float(np.hypot(x_m - self._last_x, y_m - self._last_y))
            if dist < self.spacing_m:
                return False
        self._last_x, self._last_y = x_m, y_m
        strength = strength_per_sec * max(dt_sec, 0.0)
        if strength <= 0.0:
            return False
        self.apply_at(x_m, y_m, strength)
        return True

    def apply_at(self, x_m: float, y_m: float, strength: float, target_height: float = 0.0):
        """Одно применение кисти. Возвращает True, если что-то изменилось.

        strength >= 0. Для FLATTEN_TO target_height задаёт целевую высоту.
        """
        if self.mode not in BRUSH_MODES:
            raise ValueError(f"Unknown brush mode: {self.mode}")
        if self.falloff not in FALLOFF_MODES:
            raise ValueError(f"Unknown falloff: {self.falloff}")

        pad = 1 if self.mode == "SMOOTH" else 0
        rs, cs = self.ctx.bbox_indices(x_m, y_m, self.radius_m, pad_cells=pad)
        h = self.ctx.heightmap[rs, cs]
        gx, gy = self.ctx.local_grid(rs, cs)
        dist = np.sqrt((gx - x_m) ** 2 + (gy - y_m) ** 2)
        mask = dist <= self.radius_m
        if not np.any(mask):
            return False

        falloff = _compute_falloff(dist[mask], self.radius_m, self.falloff)

        if self.mode == "RAISE":
            h[mask] += strength * falloff
        elif self.mode == "LOWER":
            h[mask] -= strength * falloff
        elif self.mode == "RIVER":
            # ВАЖНО: край кисти должен быть ниже 0, иначе между штрихами — «перемычки».
            h[mask] = np.minimum(h[mask], -1.3 - 1.7 * falloff)
        elif self.mode == "FORD":
            h[mask] = np.minimum(h[mask], -0.15 - 0.85 * falloff)
        elif self.mode == "PLATEAU":
            target = float(np.max(h[mask]))
            h[mask] += (target - h[mask]) * 0.35 * falloff
        elif self.mode == "FLATTEN_TO":
            h[mask] += (target_height - h[mask]) * strength * falloff
        elif self.mode == "SMOOTH":
            full = self.ctx.heightmap
            r0 = rs.start
            c0 = cs.start
            padded = np.pad(full, 1, mode="edge")
            avg_full = (
                padded[:-2, :-2] + padded[:-2, 1:-1] + padded[:-2, 2:]
                + padded[1:-1, :-2] + padded[1:-1, 1:-1] + padded[1:-1, 2:]
                + padded[2:, :-2] + padded[2:, 1:-1] + padded[2:, 2:]
            ) / 9.0
            avg_local = avg_full[r0:r0 + h.shape[0], c0:c0 + h.shape[1]]
            h[mask] += (avg_local[mask] - h[mask]) * min(strength, 1.0) * falloff

        return True
