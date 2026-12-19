"""Изогипсы (Marching Squares) — только для рендера tactical_2d."""
import numpy as np

# Таблица рёбер Marching Squares (внешняя — не пересоздаётся на каждый вызов)
EDGE_TABLE = {
    1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)],
    5: [(3, 0), (1, 2)], 6: [(0, 2)], 7: [(3, 2)], 8: [(2, 3)],
    9: [(2, 0)], 10: [(0, 1), (2, 3)], 11: [(2, 1)], 12: [(1, 3)],
    13: [(1, 0)], 14: [(0, 3)],
}


def extract_contours(
    heightmap: np.ndarray,
    half_w: float,
    half_h: float,
    step_m: float,
    interval_m: float = 2.5,
):
    """Генерирует отрезки изогипс: [(level, x1, y1, x2, y2), ...].

    Возвращает список сегментов. Используется только в tactical_2d рендере.
    Тяжёлая операция — кэшировать результат в UI.
    """
    rows, cols = heightmap.shape
    if rows < 2 or cols < 2:
        return []

    z_min, z_max = float(np.min(heightmap)), float(np.max(heightmap))
    start_lvl = max(interval_m, np.ceil(z_min / interval_m) * interval_m)
    levels = np.arange(start_lvl, z_max + 0.01, interval_m)
    segments = []

    def _interp(edge_id, x0, y0, v0, v1, v2, v3, lvl):
        if edge_id == 0:
            return x0 + ((lvl - v0) / (v1 - v0 + 1e-6)) * step_m, y0
        if edge_id == 1:
            return x0 + step_m, y0 + ((lvl - v1) / (v2 - v1 + 1e-6)) * step_m
        if edge_id == 2:
            return x0 + ((lvl - v3) / (v2 - v3 + 1e-6)) * step_m, y0 + step_m
        return x0, y0 + ((lvl - v0) / (v3 - v0 + 1e-6)) * step_m

    for lvl in levels:
        above = heightmap >= lvl
        for r in range(rows - 1):
            y0 = -half_h + r * step_m
            for c in range(cols - 1):
                idx = (
                    (1 if above[r, c] else 0)
                    | (2 if above[r, c + 1] else 0)
                    | (4 if above[r + 1, c + 1] else 0)
                    | (8 if above[r + 1, c] else 0)
                )
                if idx == 0 or idx == 15:
                    continue
                x0 = -half_w + c * step_m
                v0, v1 = float(heightmap[r, c]), float(heightmap[r, c + 1])
                v2, v3 = float(heightmap[r + 1, c + 1]), float(heightmap[r + 1, c])
                for e1, e2 in EDGE_TABLE[idx]:
                    px1, py1 = _interp(e1, x0, y0, v0, v1, v2, v3, lvl)
                    px2, py2 = _interp(e2, x0, y0, v0, v1, v2, v3, lvl)
                    segments.append((float(lvl), px1, py1, px2, py2))
    return segments
