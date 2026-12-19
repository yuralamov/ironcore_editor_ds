"""DEM (SRTM 90m) через OpenTopoData / Open-Elevation + процедурный fallback.

Два уровня ответственности:
  * fetch_elevation_grid(...) — сетка (elevs_2d, s_rows, s_cols) или None;
  * apply_dem_to_map(...)    — заполнение map_obj.heightmap с интерполяцией.
"""
import json
import math
from typing import Optional, Tuple

import numpy as np

from core.importers import net

SAMPLE_STEP_M = 250.0


def _coords_grid(center_lat, center_lon, half_w_m, half_h_m, sample_step_m):
    meters_per_deg_lat = 111320.0
    meters_per_deg_lon = 111320.0 * math.cos(math.radians(center_lat))

    s_cols = int(half_w_m * 2 // sample_step_m) + 1
    s_rows = int(half_h_m * 2 // sample_step_m) + 1

    coords = []
    for r in range(s_rows):
        y_m = -half_h_m + r * sample_step_m
        lat = center_lat + y_m / meters_per_deg_lat
        for c in range(s_cols):
            x_m = -half_w_m + c * sample_step_m
            lon = center_lon + x_m / meters_per_deg_lon
            coords.append((lat, lon))
    return coords, s_rows, s_cols


def _fetch_opentopo(coords) -> np.ndarray:
    loc = "|".join(f"{lat:.6f},{lon:.6f}" for lat, lon in coords)
    url = f"{net.OPENTOPO_SRTM90_URL}?locations={loc}"
    raw = net.http_get(url)
    data = json.loads(raw.decode("utf-8"))
    return np.array([p["elevation"] for p in data["results"]], dtype=np.float32)


def _fetch_open_elevation(coords) -> np.ndarray:
    payload = {
        "locations": [{"latitude": lat, "longitude": lon} for lat, lon in coords]
    }
    raw = net.http_post_json(net.OPEN_ELEVATION_URL, payload)
    data = json.loads(raw.decode("utf-8"))
    return np.array([p["elevation"] for p in data["results"]], dtype=np.float32)


def fetch_elevation_grid(
    center_lat, center_lon, half_w_m, half_h_m, sample_step_m=SAMPLE_STEP_M
) -> Optional[Tuple[np.ndarray, int, int]]:
    """Возвращает (elevs_2d, s_rows, s_cols) или None, если оба сервиса упали."""
    coords, s_rows, s_cols = _coords_grid(
        center_lat, center_lon, half_w_m, half_h_m, sample_step_m
    )
    elevs = None
    try:
        elevs = _fetch_opentopo(coords)
    except Exception:
        try:
            elevs = _fetch_open_elevation(coords)
        except Exception:
            return None
    return elevs.reshape((s_rows, s_cols)), s_rows, s_cols


def interpolate_to_heightmap(elevs_2d: np.ndarray, target_rows: int, target_cols: int) -> np.ndarray:
    """Билинейная интерполяция 2D-сетки высот к размеру heightmap."""
    s_rows, s_cols = elevs_2d.shape
    ys_src = np.linspace(0.0, 1.0, s_rows)
    xs_src = np.linspace(0.0, 1.0, s_cols)
    ys_dst = np.linspace(0.0, 1.0, target_rows)
    xs_dst = np.linspace(0.0, 1.0, target_cols)

    interp_r = np.array(
        [np.interp(xs_dst, xs_src, elevs_2d[r]) for r in range(s_rows)]
    )
    return np.array(
        [np.interp(ys_dst, ys_src, interp_r[:, c]) for c in range(target_cols)]
    ).T


def procedural_fallback(rows: int, cols: int, half_w: float, half_h: float) -> np.ndarray:
    """Процедурная долина — если DEM недоступен."""
    xs = np.linspace(-half_w, half_w, cols)
    ys = np.linspace(-half_h, half_h, rows)
    gx, gy = np.meshgrid(xs, ys)
    return (
        4.5
        + 3.5 * np.sin(gx / 380.0) * np.cos(gy / 420.0)
        + 2.0 * np.cos((gx + gy) / 260.0)
    ).astype(np.float32)


def apply_dem_to_map(map_obj, center_lat: float, center_lon: float) -> bool:
    """Заполняет map_obj.heightmap. True — реальный DEM, False — фоллбэк.

    Контракт сдвига высот:
        elevs_shifted = elevs - percentile(elevs, 15) + 2.0
    15-й перцентиль исходной сетки → 2.0 м над уровнем моря.
    ~85% рельефа — над водой, низины и русла могут быть ниже 0.
    После интерполяции к heightmap перцентили смещаются, min/max сохраняются.
    """
    dem = fetch_elevation_grid(
        center_lat, center_lon, map_obj.half_width_m, map_obj.half_height_m
    )
    rows, cols = map_obj.heightmap.shape
    if dem is None:
        map_obj.heightmap = procedural_fallback(
            rows, cols, map_obj.half_width_m, map_obj.half_height_m
        )
        return False
    elevs_2d, _, _ = dem
    base_z = float(np.percentile(elevs_2d, 15))
    elevs_2d = elevs_2d - base_z + 2.0
    map_obj.heightmap = interpolate_to_heightmap(elevs_2d, rows, cols).astype(np.float32)
    return True
