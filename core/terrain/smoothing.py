"""Сглаживание рельефа. Критично: НЕ заливает русла рек.

Согласовано в Phase 1:
  * smooth_shorelines сезонно-нейтрален (работает одинаково для всех сезонов);
  * сохраняет водные клетки (z < 0) через np.minimum с оригиналом;
  * build_smooth_z_grid — только для визуального рендера PNG,
    для экспорта использовать НЕЛЬЗЯ (не сохраняет водные клетки).
"""
import numpy as np

WATER_ZERO = 0.0
SHORE_BAND_MIN = -4.0
SHORE_BAND_MAX = 6.0


def smooth_shorelines(
    heightmap: np.ndarray,
    step_m: float,
    max_slope_tan: float = 0.45,
    iterations: int = 4,
) -> np.ndarray:
    """Сглаживает крутые берега, НЕ заливая русла рек.

    Русло может только углубляться, но никогда не заполняется сушей.
    Возвращает НОВЫЙ массив — исходный heightmap не модифицируется.
    """
    original = np.asarray(heightmap, dtype=np.float32).copy()
    water_mask = original < WATER_ZERO
    hm = original.copy()
    max_delta = float(step_m) * float(max_slope_tan)

    for _ in range(iterations):
        padded = np.pad(hm, 1, mode="edge")
        neighbors = np.stack([
            padded[:-2, 1:-1],
            padded[2:, 1:-1],
            padded[1:-1, :-2],
            padded[1:-1, 2:],
        ])
        avg_4 = neighbors.mean(axis=0)
        max_diff = np.max(np.abs(neighbors - hm), axis=0)

        near_water = (hm >= SHORE_BAND_MIN) & (hm <= SHORE_BAND_MAX)
        steep = (max_diff > max_delta) | (near_water & (max_diff > max_delta * 0.6))
        hm[steep] = hm[steep] * 0.45 + avg_4[steep] * 0.55

        # КРИТИЧНО: не заливаем русла
        hm[water_mask] = np.minimum(hm[water_mask], original[water_mask])

    return hm


def build_smooth_z_grid(hm: np.ndarray, res: int = 512) -> np.ndarray:
    """Сглаженная сетка высокого разрешения для береговой линии PNG.

    ВНИМАНИЕ: это визуальное сглаживание для рендера, НЕ для экспорта.
    Не сохраняет водные клетки — для map_compiler использовать smooth_shorelines.
    """
    hm_rows, hm_cols = hm.shape
    ys_src = np.linspace(0.0, 1.0, hm_rows)
    xs_src = np.linspace(0.0, 1.0, hm_cols)
    ys_dst = np.linspace(0.0, 1.0, res)
    xs_dst = np.linspace(0.0, 1.0, res)

    interp_r = np.array([np.interp(xs_dst, xs_src, hm[r]) for r in range(hm_rows)])
    full_z = np.flipud(
        np.array([np.interp(ys_dst, ys_src, interp_r[:, c]) for c in range(res)]).T
    )

    for _ in range(4):
        p = np.pad(full_z, 1, mode="edge")
        full_z = (
            p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:]
            + p[1:-1, :-2] + p[1:-1, 1:-1] * 2.0 + p[1:-1, 2:]
            + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
        ) / 10.0
    return full_z
