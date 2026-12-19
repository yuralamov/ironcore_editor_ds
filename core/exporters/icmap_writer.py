"""Запись map.icmap v2.0. Формат версионирован.

КРИТИЧНО (гарантии экспорта):
  * format_version ВСЕГДА = ICMAP_FORMAT_VERSION (= 2), независимо от
    map_obj.format_version. Редактор — Offline Compiler ТЕКУЩЕГО контракта,
    а не «сохранение того, что было в исходнике».
  * [OBSTACLES] — 13 колонок (state, health_pct, ruins_spawn_delay_sec).
  * [VEGETATION] — 6 колонок (seed).
  * [SURFACES_WINTER] — всегда присутствует (даже пустая).
  * [META] — все 20 полей v2.0 (дефолты, если не заданы).
  * legacy asset_id в [VEGETATION] (pine_forest, oak_forest, bushes,
    tall_grass) мэппится на реальные из env_objects.json.
  * seed в [VEGETATION] — ненулевой (FNV-1a хэш от asset_id + coords),
    если в модели seed=0.

ВНИМАНИЕ: [SURFACES] обязателен (в старом проекте writer его не писал —
грунты терялись при roundtrip).
"""
from core.domain.constants import ICMAP_FORMAT_VERSION, SECTOR_GRID_SIZE
from core.domain.units import deg_to_ic_yaw, m_to_mm
from core.exporters.sector_id import calc_sector_id


# Мэппинг legacy asset_id из OSM-импорта на актуальные паспорта
# из env_objects.json. Только реально существующие значения.
_LEGACY_VEGETATION_ASSET = {
    "pine_forest": "pine_tree_thick",
    "oak_forest": "pine_tree_thick",   # временно: oak в env_objects пока нет
    "bushes": "bush_dense",
    "tall_grass": "bush_dense",
}


def _legacy_vegetation_asset(asset_id: str) -> str:
    """Заменить legacy asset_id на реальный из env_objects.json."""
    return _LEGACY_VEGETATION_ASSET.get(asset_id, asset_id)


def _vegetation_seed(asset_id: str, cx_mm: int, cy_mm: int, explicit_seed: int) -> int:
    """Детерминированный ненулевой seed для [VEGETATION].

    Если в модели seed задан (>0) — возвращаем как есть.
    Иначе — FNV-1a хэш от (asset_id, cx_mm, cy_mm). C-сервер и C-клиент
    по этому seed разворачивают одинаковые позиции стволов.
    """
    if explicit_seed:
        return explicit_seed & 0xFFFFFFFF
    h = 2166136261
    for b in asset_id.encode("utf-8"):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    h ^= (cx_mm & 0xFFFFFFFF)
    h = (h * 16777619) & 0xFFFFFFFF
    h ^= (cy_mm & 0xFFFFFFFF)
    h = (h * 16777619) & 0xFFFFFFFF
    if h == 0:
        h = 1
    return h


def format_icmap(map_obj, smoothed_hm) -> str:
    """Возвращает текст .icmap (без записи в файл).

    format_version — всегда ICMAP_FORMAT_VERSION (не map_obj.format_version).
    """
    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)

    lines = [
        "[META]",
        f"format_version={ICMAP_FORMAT_VERSION}",
        f"name={map_obj.name}",
        f"half_width_mm={m_to_mm(map_obj.half_width_m)}",
        f"half_height_mm={m_to_mm(map_obj.half_height_m)}",
        f"season={map_obj.season}",
        f"default_weather={map_obj.default_weather}",
        f"time_of_day={map_obj.time_of_day}",
        f"ambient_temp_c={map_obj.ambient_temp_c}",
        f"ice_thickness_mm={map_obj.ice_thickness_mm}",
        f"wind_speed_mm_s={map_obj.wind_speed_mm_s}",
        f"wind_direction_u16={map_obj.wind_direction_u16}",
        f"ground_wetness_pct={map_obj.ground_wetness_pct}",
        f"fog_density_pct={map_obj.fog_density_pct}",
        f"slope_max_drivable_deg={map_obj.slope_max_drivable_deg}",
        f"slope_rollover_deg={map_obj.slope_rollover_deg}",
        f"slope_slip_deg={map_obj.slope_slip_deg}",
        f"sky_asset={map_obj.sky_asset}",
        f"base_surface_type={map_obj.base_surface_type}",
        f"base_bundle_key={map_obj.base_bundle_key}",
        f"sector_grid={SECTOR_GRID_SIZE}",
        "",
        "[TACTICAL]",
    ]
    for b in map_obj.bases:
        lines.append(
            f"BASE_{b.team}={m_to_mm(b.min_x_m)},{m_to_mm(b.min_y_m)},"
            f"{m_to_mm(b.max_x_m)},{m_to_mm(b.max_y_m)}"
        )
    for s in map_obj.spawns:
        lines.append(
            f"SPAWN_{s.team}={m_to_mm(s.x_m)},{m_to_mm(s.y_m)},{deg_to_ic_yaw(s.yaw_deg)}"
        )
    for cp in map_obj.capture_points:
        lines.append(
            f"CAPTURE_POINT={cp.point_id},{m_to_mm(cp.x_m)},{m_to_mm(cp.y_m)},"
            f"{m_to_mm(cp.radius_m)}"
        )
    lines.append("")

    lines.append("[SURFACES]")
    lines.append("# surface_type, min_x_mm, min_y_mm, max_x_mm, max_y_mm")
    for s in map_obj.surfaces:
        lines.append(
            f"{s.surface_type},{m_to_mm(s.min_x_m)},{m_to_mm(s.min_y_m)},"
            f"{m_to_mm(s.max_x_m)},{m_to_mm(s.max_y_m)}"
        )
    lines.append("")

    lines.append("[SURFACES_WINTER]")
    lines.append("# surface_type, min_x_mm, min_y_mm, max_x_mm, max_y_mm")
    for s in getattr(map_obj, "surfaces_winter", []):
        lines.append(
            f"{s.surface_type},{m_to_mm(s.min_x_m)},{m_to_mm(s.min_y_m)},"
            f"{m_to_mm(s.max_x_m)},{m_to_mm(s.max_y_m)}"
        )
    lines.append("")

    indexed = sorted(
        [(calc_sector_id(o.center_x_m, o.center_y_m, hw, hh), o)
         for o in map_obj.obstacles],
        key=lambda pair: pair[0],
    )
    lines.append("[OBSTACLES]")
    lines.append(
        "# sector_id, asset_id, center_x_mm, center_y_mm, width_mm, length_mm, "
        "height_mm, yaw_u16, wall_armor_mm, destructible, state, health_pct, "
        "ruins_spawn_delay_sec"
    )
    for sec_id, obs in indexed:
        lines.append(
            f"{sec_id},{obs.asset_id},{m_to_mm(obs.center_x_m)},{m_to_mm(obs.center_y_m)},"
            f"{m_to_mm(obs.width_m)},{m_to_mm(obs.length_m)},{m_to_mm(obs.height_m)},"
            f"{deg_to_ic_yaw(obs.yaw_deg)},{obs.wall_armor_mm},{obs.destructible},"
            f"{getattr(obs, 'state', 0)},{getattr(obs, 'health_pct', 100)},"
            f"{getattr(obs, 'ruins_spawn_delay_sec', 2)}"
        )
    lines.append("")

    lines.append("[VEGETATION]")
    lines.append(
        "# asset_id, center_x_mm, center_y_mm, radius_mm, density_pct, seed"
    )
    for veg in map_obj.vegetation:
        asset_id = _legacy_vegetation_asset(veg.asset_id)
        cx_mm = m_to_mm(veg.center_x_m)
        cy_mm = m_to_mm(veg.center_y_m)
        seed = _vegetation_seed(asset_id, cx_mm, cy_mm, getattr(veg, "seed", 0))
        lines.append(
            f"{asset_id},{cx_mm},{cy_mm},"
            f"{m_to_mm(veg.radius_m)},{int(round(veg.tree_density * 100))},{seed}"
        )
    lines.append("")

    indexed_syms = sorted(
        [(calc_sector_id(s.center_x_m, s.center_y_m, hw, hh), s)
         for s in getattr(map_obj, "tactical_symbols", [])],
        key=lambda pair: pair[0],
    )
    lines.append("[TACTICAL_SYMBOLS]")
    lines.append(
        "# sector_id, symbol_id, center_x_mm, center_y_mm, radius_mm, yaw_u16, team"
    )
    for sec_id, sym in indexed_syms:
        lines.append(
            f"{sec_id},{sym.symbol_id},{m_to_mm(sym.center_x_m)},"
            f"{m_to_mm(sym.center_y_m)},{m_to_mm(sym.radius_m)},"
            f"{deg_to_ic_yaw(sym.yaw_deg)},{sym.team}"
        )
    lines.append("")

    rows, cols = smoothed_hm.shape
    lines.append("[HEIGHTMAP]")
    lines.append(f"step_mm={m_to_mm(map_obj.height_step_m)}")
    lines.append(f"cols={cols}")
    lines.append(f"rows={rows}")
    for r in range(rows):
        lines.append(" ".join(str(m_to_mm(float(v))) for v in smoothed_hm[r]))

    return "\n".join(lines) + "\n"


def write_icmap(filepath: str, map_obj, smoothed_hm) -> None:
    """Пишет map.icmap. smoothed_hm — из pipeline.map_compiler (единый источник)."""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(format_icmap(map_obj, smoothed_hm))
