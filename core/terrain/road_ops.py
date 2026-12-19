"""Операции над сегментами дорог. copy-on-write по умолчанию."""
import copy
import math


def smooth_roads(surfaces: list, passes: int = 2, in_place: bool = False) -> list:
    """Сглаживает резкие изломы последовательных сегментов дорог.

    По умолчанию возвращает НОВЫЙ список (copy-on-write).
    in_place=True — старый API (мутирует входной список).
    """
    result = surfaces if in_place else copy.deepcopy(surfaces)

    for _ in range(passes):
        for i in range(1, len(result) - 1):
            s_prev, s_curr, s_next = result[i - 1], result[i], result[i + 1]
            if s_curr.surface_type not in (2, 3):
                continue
            if s_prev.surface_type != s_curr.surface_type:
                continue
            if s_next.surface_type != s_curr.surface_type:
                continue
            cx_p = (s_prev.min_x_m + s_prev.max_x_m) * 0.5
            cy_p = (s_prev.min_y_m + s_prev.max_y_m) * 0.5
            cx_c = (s_curr.min_x_m + s_curr.max_x_m) * 0.5
            cy_c = (s_curr.min_y_m + s_curr.max_y_m) * 0.5
            cx_n = (s_next.min_x_m + s_next.max_x_m) * 0.5
            cy_n = (s_next.min_y_m + s_next.max_y_m) * 0.5

            if math.hypot(cx_c - cx_p, cy_c - cy_p) > 45.0:
                continue
            if math.hypot(cx_n - cx_c, cy_n - cy_c) > 45.0:
                continue

            target_x = (cx_p + cx_c + cx_n) / 3.0
            target_y = (cy_p + cy_c + cy_n) / 3.0
            dx, dy = target_x - cx_c, target_y - cy_c
            s_curr.min_x_m += dx
            s_curr.max_x_m += dx
            s_curr.min_y_m += dy
            s_curr.max_y_m += dy

    return result
