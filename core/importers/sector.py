"""Импорт сектора из OSM + DEM в IronCoreMap.

Ключевые отличия от старого проекта:
  * Реки «вырезаются» через TerrainBrush("RIVER") / ("FORD") с falloff;
  * _oriented_bbox_pca — PCA + snap, детерминированно для квадратов;
  * НЕ мутирует входной map_obj на повторных вызовах (создаётся новый);
  * asset_id леса — реальный из env_objects.json (pine_tree_thick), не "pine_forest";
  * seed в VegetationZone — детерминированный FNV-1a хэш от (asset_id, cx, cy).
"""
import math
from typing import Callable, Optional

import numpy as np

from core.domain.layers import ObstacleBox, SurfaceZone, VegetationZone
from core.domain.map_model import IronCoreMap
from core.domain.presets import (
    OBSTACLE_PRESETS, VEGETATION_PRESETS,
)
from core.importers import dem, osm
from core.terrain.brush import BrushContext, TerrainBrush

MAX_SECTOR_HALF_M = 5000


def latlon_to_local_m(
    lat: float, lon: float, center_lat: float, center_lon: float
) -> tuple:
    """Геокоординаты -> локальные метры (0,0 = center). +Y = Север."""
    m_per_deg_lat = 111320.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(center_lat))
    x_m = (lon - center_lon) * m_per_deg_lon
    y_m = (lat - center_lat) * m_per_deg_lat
    return x_m, y_m


def oriented_bbox_pca(pts_m: list) -> tuple:
    """Центр, width, length, yaw_deg по контуру здания через PCA.

    * yaw_deg — направление главной оси (длиннейшей стороны);
    * width_m — extent вдоль главной оси (>= length_m);
    * length_m — extent вдоль поперечной оси.
    """
    arr = np.asarray(pts_m, dtype=np.float64)
    if arr.shape[0] < 2:
        raise ValueError("Need at least 2 points for oriented bbox")

    cx, cy = float(arr[:, 0].mean()), float(arr[:, 1].mean())
    rel = arr - np.array([cx, cy])

    cov = rel.T @ rel / max(len(rel), 1)
    eigvals, eigvecs = np.linalg.eigh(cov)
    principal = eigvecs[:, np.argmax(eigvals)]

    angle_rad = math.atan2(float(principal[1]), float(principal[0]))
    if angle_rad < 0:
        angle_rad += math.pi
    if angle_rad >= math.pi:
        angle_rad -= math.pi
    yaw_deg = math.degrees(angle_rad)

    cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)
    proj_along = rel[:, 0] * cos_a + rel[:, 1] * sin_a
    proj_perp = -rel[:, 0] * sin_a + rel[:, 1] * cos_a

    extent_along = float(proj_along.max() - proj_along.min())
    extent_perp = float(proj_perp.max() - proj_perp.min())

    width_m = max(5.0, extent_along)
    length_m = max(5.0, extent_perp)
    return cx, cy, width_m, length_m, yaw_deg


def _carve_waterway(
    map_obj: IronCoreMap,
    brush: TerrainBrush,
    pts: list,
    radius_m: float,
    mode: str,
    step_m: float = 15.0,
):
    """Применяет кисть RIVER/FORD вдоль way с интервалом step_m метров."""
    if not pts:
        return
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        seg = math.hypot(x2 - x1, y2 - y1)
        n_steps = max(1, int(seg // step_m))
        for s in range(n_steps + 1):
            t = s / n_steps
            px = x1 + (x2 - x1) * t
            py = y1 + (y2 - y1) * t
            if abs(px) <= map_obj.half_width_m and abs(py) <= map_obj.half_height_m:
                brush.apply_at(px, py, strength=1.0)


def _build_road_segments(
    pts: list, surf_code: int, road_half_w: float, half_size_m: int
) -> list:
    """Нарезает way на 20-м сегменты, клиппует по bbox сектора."""
    out = []
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        seg = math.hypot(x2 - x1, y2 - y1)
        n_sub = max(1, int(seg // 20.0))
        for k in range(n_sub):
            t0, t1 = k / n_sub, (k + 1) / n_sub
            sx1 = x1 + (x2 - x1) * t0
            sy1 = y1 + (y2 - y1) * t0
            sx2 = x1 + (x2 - x1) * t1
            sy2 = y1 + (y2 - y1) * t1

            x_min = max(-half_size_m, min(sx1, sx2) - road_half_w)
            y_min = max(-half_size_m, min(sy1, sy2) - road_half_w)
            x_max = min(half_size_m, max(sx1, sx2) + road_half_w)
            y_max = min(half_size_m, max(sy1, sy2) + road_half_w)

            if x_min >= x_max or y_min >= y_max:
                continue
            out.append(SurfaceZone(surf_code, x_min, y_min, x_max, y_max))
    return out


def _forest_zones(pts: list, half_size_m: int) -> list:
    """Лес → список 1..N VegetationZone.

    asset_id — реальный из env_objects.json (pine_tree_thick).
    seed — детерминированный FNV-1a хэш от (asset_id, cx, cy).
    """
    arr = np.asarray(pts, dtype=np.float64)
    if len(arr) < 2:
        return []

    x_min = max(float(arr[:, 0].min()), -half_size_m)
    x_max = min(float(arr[:, 0].max()), half_size_m)
    y_min = max(float(arr[:, 1].min()), -half_size_m)
    y_max = min(float(arr[:, 1].max()), half_size_m)

    span_x = x_max - x_min
    span_y = y_max - y_min
    if span_x <= 0 or span_y <= 0:
        return []

    tree_asset = "pine_tree_thick"
    conceal, density = VEGETATION_PRESETS["pine_forest"]

    def _seed(cx: float, cy: float) -> int:
        h = 2166136261
        for b in tree_asset.encode("utf-8"):
            h ^= b
            h = (h * 16777619) & 0xFFFFFFFF
        h ^= int(round(cx * 1000.0)) & 0xFFFFFFFF
        h = (h * 16777619) & 0xFFFFFFFF
        h ^= int(round(cy * 1000.0)) & 0xFFFFFFFF
        h = (h * 16777619) & 0xFFFFFFFF
        return h or 1

    long_dim = max(span_x, span_y)
    short_dim = max(1.0, min(span_x, span_y))

    if long_dim / short_dim > 3.0:
        n = int(min(8, max(2, round(long_dim / (short_dim * 1.5)))))
        radius = max(20.0, min(short_dim * 0.7, 120.0))
        zones = []
        along_x = span_x >= span_y
        for i in range(n):
            t = (i + 0.5) / n
            if along_x:
                cx = x_min + span_x * t
                cy = (y_min + y_max) * 0.5
            else:
                cx = (x_min + x_max) * 0.5
                cy = y_min + span_y * t
            zones.append(VegetationZone(
                tree_asset, cx, cy, radius, conceal, density, _seed(cx, cy)
            ))
        return zones

    cx = (x_min + x_max) * 0.5
    cy = (y_min + y_max) * 0.5
    radius = max(25.0, min(long_dim * 0.45, 200.0))
    return [VegetationZone(
        tree_asset, cx, cy, radius, conceal, density, _seed(cx, cy)
    )]


def _building_asset(tags: dict) -> str:
    b_tag = tags.get("building", "")
    if b_tag in ("industrial", "warehouse", "hangar", "factory"):
        return "factory_hangar"
    if b_tag in ("ruins", "roofless", "collapsed"):
        return "ruins_wall"
    if b_tag in ("church", "cathedral", "chapel"):
        return "concrete_bunker"
    if b_tag in ("apartments", "residential", "terrace", "dormitory"):
        return "brick_house"
    return "brick_house"


def _building_height(tags: dict, default_h: float) -> float:
    levels = tags.get("building:levels")
    if levels is not None:
        try:
            n = int(levels)
            if 1 <= n <= 40:
                return max(3.0, n * 3.0)
        except ValueError:
            pass
    height = tags.get("height")
    if height is not None:
        try:
            h = float(height)
            if 2.0 <= h <= 200.0:
                return h
        except ValueError:
            pass
    return default_h


def _notify(cb: Optional[Callable[[str, int], None]], msg: str, pct: int) -> None:
    """Вызвать progress callback (если задан)."""
    if cb is not None:
        try:
            cb(msg, pct)
        except Exception:
            pass


def import_osm_sector(
    center_lat: float,
    center_lon: float,
    sector_code_name: str = "River_Salient",
    half_size_m: int = 1000,
    progress_cb: Optional[Callable[[str, int], None]] = None,
) -> IronCoreMap:
    """Импортирует квадрат местности из OSM + DEM в новую карту.

    progress_cb(message, percent) — опциональный callback для UI-прогресса.
    """
    if half_size_m > MAX_SECTOR_HALF_M:
        raise ValueError(
            f"half_size_m={half_size_m} > MAX_SECTOR_HALF_M={MAX_SECTOR_HALF_M}"
        )
    if abs(center_lat) >= 90 or abs(center_lon) >= 180:
        raise ValueError(f"Invalid coords: lat={center_lat}, lon={center_lon}")

    map_obj = IronCoreMap(
        name=sector_code_name,
        half_width_m=half_size_m,
        half_height_m=half_size_m,
        season="SUMMER",
        default_weather="CLEAR",
        height_step_m=25,
    )

    _notify(progress_cb, "Получение рельефа (DEM)...", 0)
    dem_used = dem.apply_dem_to_map(map_obj, center_lat, center_lon)
    map_obj._dem_used = dem_used  # type: ignore[attr-defined]
    _notify(
        progress_cb,
        "DEM загружен" if dem_used else "DEM недоступен (процедурный fallback)",
        25,
    )

    d_lat = half_size_m / 111320.0
    d_lon = half_size_m / (111320.0 * math.cos(math.radians(center_lat)))
    south, north = center_lat - d_lat, center_lat + d_lat
    west, east = center_lon - d_lon, center_lon + d_lon

    _notify(progress_cb, "Запрос к OpenStreetMap (Overpass)...", 35)
    query = osm.build_overpass_query(south, west, north, east)
    osm_data = osm.fetch_osm(query)
    _notify(progress_cb, "OSM получен, парсинг...", 55)
    nodes, ways = osm.parse_osm_response(osm_data)
    relations = osm.parse_osm_relations(osm_data)
    _notify(progress_cb, "Разбор объектов (дороги, реки, здания)...", 65)

    ctx = BrushContext(
        map_obj.heightmap,
        float(map_obj.half_width_m),
        float(map_obj.half_height_m),
        float(map_obj.height_step_m),
    )
    river_brush = TerrainBrush(ctx, mode="RIVER", radius_m=45.0, falloff="COS2")
    stream_brush = TerrainBrush(ctx, mode="FORD", radius_m=18.0, falloff="COS2")

    for w in ways:
        tags = w.get("tags", {})
        pts = [
            latlon_to_local_m(nodes[nid][0], nodes[nid][1], center_lat, center_lon)
            for nid in w.get("nodes", []) if nid in nodes
        ]
        if len(pts) < 2:
            continue

        if "highway" in tags:
            hw_type = tags["highway"]
            surf_code = (
                2 if hw_type in ("primary", "secondary", "tertiary", "residential")
                else 3
            )
            road_half_w = 5.0 if surf_code == 2 else 3.5
            map_obj.surfaces.extend(
                _build_road_segments(pts, surf_code, road_half_w, half_size_m)
            )

        elif (
            tags.get("waterway") in ("river", "canal", "stream")
            or tags.get("natural") == "water"
        ):
            is_big = (
                tags.get("waterway") == "river" or tags.get("natural") == "water"
            )
            brush = river_brush if is_big else stream_brush
            _carve_waterway(map_obj, brush, pts, brush.radius_m, brush.mode)

        elif tags.get("landuse") == "forest" or tags.get("natural") == "wood":
            map_obj.vegetation.extend(_forest_zones(pts, half_size_m))

        elif "building" in tags and len(pts) >= 4:
            if tags.get("building") in (
                "garage", "garages", "garage_boxes", "shed", "hut", "cabin",
                "carport", "greenhouse", "roof", "kiosk", "tent", "yes_shed",
            ):
                continue

            cx, cy, w_m, l_m, yaw = oriented_bbox_pca(pts)
            if abs(cx) > half_size_m or abs(cy) > half_size_m:
                continue
            if w_m * l_m < 40.0:
                continue

            asset = _building_asset(tags)
            _, _, default_h, armor, destr = OBSTACLE_PRESETS[asset]
            h_m = _building_height(tags, default_h)
            map_obj.obstacles.append(
                ObstacleBox(asset, cx, cy, w_m, l_m, h_m, yaw, armor, destr)
            )

    _notify(progress_cb, "Разбор лесов...", 90)

    for rel in relations:
        tags = rel.get("tags", {})
        if tags.get("landuse") == "forest" or tags.get("natural") == "wood":
            c = rel["center"]
            cx, cy = latlon_to_local_m(c["lat"], c["lon"], center_lat, center_lon)
            cx = max(-half_size_m + 50, min(half_size_m - 50, cx))
            cy = max(-half_size_m + 50, min(half_size_m - 50, cy))
            conceal, density = VEGETATION_PRESETS["pine_forest"]
            map_obj.vegetation.append(
                VegetationZone(
                    "pine_tree_thick", cx, cy, 140.0, conceal, density,
                    0,  # seed=0 → writer сгенерирует FNV-1a хэш
                )
            )

    _notify(progress_cb, "Готово", 100)
    return map_obj
