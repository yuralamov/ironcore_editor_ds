"""Модель карты IronCoreMap (v2.0).

Ключевые отличия от старой реализации:
  * НЕТ метода export_bundle — экспорт через core.pipeline.map_compiler;
  * НЕТ прямых вызовов кистей/контуров — ответственность core.terrain;
  * create_winter_frozen_clone НЕ мутирует heightmap;
  * v2.0: time_of_day, ambient_temp_c, ice_thickness_mm, wind_*, slope_*,
    sky_asset, base_surface_type, base_bundle_key, surfaces_winter;
  * [OBSTACLES] 13 колонок (state, health_pct, ruins_spawn_delay_sec);
  * [VEGETATION] 6 колонок (seed);
  * строгая версия: format_version читается, но экспорт всегда пишет
    ICMAP_FORMAT_VERSION (см. icmap_writer).
"""
import copy
import warnings
from dataclasses import dataclass, field
from typing import List

import numpy as np

from core.domain.constants import ICMAP_FORMAT_VERSION
from core.domain.layers import ObstacleBox, SurfaceZone, VegetationZone
from core.domain.tactical import CapturePoint, TacticalBase, TacticalSpawn
from core.domain.tactical_symbol import TacticalSymbol
from core.domain.units import ic_yaw_to_deg, mm_to_m


@dataclass
class IronCoreMap:
    # [META] v2.0
    name: str = "New_Sector"
    half_width_m: int = 1000
    half_height_m: int = 1000
    season: str = "SUMMER"
    default_weather: str = "CLEAR"
    time_of_day: str = "NOON"
    ambient_temp_c: int = 20
    ice_thickness_mm: int = 0
    wind_speed_mm_s: int = 1000
    wind_direction_u16: int = 0
    ground_wetness_pct: int = 0
    fog_density_pct: int = 5
    slope_max_drivable_deg: int = 30
    slope_rollover_deg: int = 45
    slope_slip_deg: int = 20
    height_step_m: int = 25
    format_version: int = ICMAP_FORMAT_VERSION
    sky_asset: str = ""
    base_surface_type: int = 1
    base_bundle_key: str = ""

    # Слои
    heightmap: np.ndarray = field(init=False)
    surfaces: List[SurfaceZone] = field(default_factory=list)
    surfaces_winter: List[SurfaceZone] = field(default_factory=list)
    obstacles: List[ObstacleBox] = field(default_factory=list)
    vegetation: List[VegetationZone] = field(default_factory=list)
    bases: List[TacticalBase] = field(default_factory=list)
    spawns: List[TacticalSpawn] = field(default_factory=list)
    capture_points: List[CapturePoint] = field(default_factory=list)
    tactical_symbols: List[TacticalSymbol] = field(default_factory=list)

    def __post_init__(self):
        self.reset_heightmap()
        self._init_default_tactical()

    # ---- Сетка высот ----

    def reset_heightmap(self) -> None:
        cols = (self.half_width_m * 2) // self.height_step_m + 1
        rows = (self.half_height_m * 2) // self.height_step_m + 1
        self.heightmap = np.zeros((rows, cols), dtype=np.float32)

    def world_to_grid(self, x_m: float, y_m: float):
        """Метровые координаты -> (col_f, row_f) в heightmap (float)."""
        return (
            (x_m + self.half_width_m) / self.height_step_m,
            (y_m + self.half_height_m) / self.height_step_m,
        )

    def grid_to_world(self, col_f: float, row_f: float):
        """Обратное к world_to_grid."""
        return (
            col_f * self.height_step_m - self.half_width_m,
            row_f * self.height_step_m - self.half_height_m,
        )

    # ---- Тактика по умолчанию ----

    def _init_default_tactical(self) -> None:
        hw = self.half_width_m
        self.bases = [
            TacticalBase("ALPHA", -hw + 40, -80, -hw + 140, 80),
            TacticalBase("BRAVO", hw - 140, -80, hw - 40, 80),
        ]
        self.spawns = [
            TacticalSpawn("ALPHA", -hw + 160, 0, 0.0),
            TacticalSpawn("BRAVO", hw - 160, 0, 180.0),
        ]
        self.capture_points = []

    # ---- Зимний клон ----

    def create_winter_frozen_clone(self, new_name: str = None) -> "IronCoreMap":
        """Зимний клон. heightmap НЕ модифицируется.

        Зимний режим полностью определяется полем season:
          * surface_mask: z < 0 → SURFACE_ICE (9);
          * tactical_2d / splat_map: рисуют лёд по season == "WINTER";
          * surfaces типов 5/6 остаются как есть в данных, маска их перекроет.
        """
        clone = copy.deepcopy(self)
        clone.name = new_name or f"{self.name}_Winter"
        clone.season = "WINTER"
        clone.default_weather = "SNOW"
        return clone

    # ---- Загрузка .icmap ----

    @classmethod
    def load_icmap(cls, filepath: str) -> "IronCoreMap":
        with open(filepath, "r", encoding="utf-8") as f:
            return cls.load_icmap_from_text(f.read())

    @classmethod
    def load_icmap_from_text(cls, text: str) -> "IronCoreMap":
        lines = [
            line.strip() for line in text.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        obj = cls()
        obj.bases.clear()
        obj.spawns.clear()
        obj.capture_points.clear()
        obj.surfaces.clear()
        obj.surfaces_winter.clear()
        obj.obstacles.clear()
        obj.vegetation.clear()
        obj.tactical_symbols.clear()

        section = None
        hm_rows = []
        hm_step_m = None

        for line in lines:
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
                continue
            if section == "META":
                obj._parse_meta_line(line)
            elif section == "TACTICAL":
                obj._parse_tactical_line(line)
            elif section == "SURFACES":
                obj._parse_surfaces_line(line, target=obj.surfaces)
            elif section == "SURFACES_WINTER":
                obj._parse_surfaces_line(line, target=obj.surfaces_winter)
            elif section == "OBSTACLES":
                obj._parse_obstacles_line(line)
            elif section == "VEGETATION":
                obj._parse_vegetation_line(line)
            elif section == "TACTICAL_SYMBOLS":
                obj._parse_tactical_symbols_line(line)
            elif section == "HEIGHTMAP":
                if "=" in line:
                    k, v = line.split("=", 1)
                    if k == "step_mm":
                        hm_step_m = int(round(mm_to_m(int(v))))
                else:
                    hm_rows.append([mm_to_m(int(x)) for x in line.split()])

        if hm_rows:
            arr = np.array(hm_rows, dtype=np.float32)
            expected_cols = (obj.half_width_m * 2) // obj.height_step_m + 1
            expected_rows = (obj.half_height_m * 2) // obj.height_step_m + 1
            if arr.shape != (expected_rows, expected_cols):
                warnings.warn(
                    f"HEIGHTMAP shape {arr.shape} != expected "
                    f"({expected_rows}, {expected_cols}). Heightmap will be reset.",
                    RuntimeWarning,
                )
                obj.reset_heightmap()
            else:
                obj.heightmap = arr
            if hm_step_m is not None and hm_step_m != obj.height_step_m:
                warnings.warn(
                    f"HEIGHTMAP step_mm={hm_step_m} != height_step_m={obj.height_step_m}",
                    RuntimeWarning,
                )
        return obj

    # ---- Парсеры ----

    def _parse_meta_line(self, line: str) -> None:
        k, v = line.split("=", 1)
        if k == "name":
            self.name = v
        elif k == "half_width_mm":
            self.half_width_m = int(round(mm_to_m(int(v))))
        elif k == "half_height_mm":
            self.half_height_m = int(round(mm_to_m(int(v))))
        elif k == "season":
            self.season = v
        elif k == "default_weather":
            self.default_weather = v
        elif k == "time_of_day":
            self.time_of_day = v
        elif k == "ambient_temp_c":
            self.ambient_temp_c = int(v)
        elif k == "ice_thickness_mm":
            self.ice_thickness_mm = int(v)
        elif k == "wind_speed_mm_s":
            self.wind_speed_mm_s = int(v)
        elif k == "wind_direction_u16":
            self.wind_direction_u16 = int(v)
        elif k == "ground_wetness_pct":
            self.ground_wetness_pct = int(v)
        elif k == "fog_density_pct":
            self.fog_density_pct = int(v)
        elif k == "slope_max_drivable_deg":
            self.slope_max_drivable_deg = int(v)
        elif k == "slope_rollover_deg":
            self.slope_rollover_deg = int(v)
        elif k == "slope_slip_deg":
            self.slope_slip_deg = int(v)
        elif k == "sky_asset":
            self.sky_asset = v
        elif k == "base_surface_type":
            self.base_surface_type = int(v)
        elif k == "base_bundle_key":
            self.base_bundle_key = v
        elif k == "default_bundle_key":
            # Совместимость со старыми картами
            self.base_bundle_key = v
        elif k == "format_version":
            self.format_version = int(v)
        # sector_grid игнорируем — константа

    def _parse_tactical_line(self, line: str) -> None:
        k, v = line.split("=", 1)
        parts = [int(x) for x in v.split(",")]
        if k.startswith("BASE_"):
            self.bases.append(TacticalBase(
                k.replace("BASE_", ""),
                mm_to_m(parts[0]), mm_to_m(parts[1]),
                mm_to_m(parts[2]), mm_to_m(parts[3]),
            ))
        elif k.startswith("SPAWN_"):
            self.spawns.append(TacticalSpawn(
                k.replace("SPAWN_", ""),
                mm_to_m(parts[0]), mm_to_m(parts[1]),
                ic_yaw_to_deg(parts[2]),
            ))
        elif k == "CAPTURE_POINT":
            self.capture_points.append(CapturePoint(
                parts[0], mm_to_m(parts[1]), mm_to_m(parts[2]), mm_to_m(parts[3]),
            ))

    def _parse_surfaces_line(self, line: str, target=None) -> None:
        p = [int(x) for x in line.split(",")]
        zone = SurfaceZone(
            p[0], mm_to_m(p[1]), mm_to_m(p[2]), mm_to_m(p[3]), mm_to_m(p[4]),
        )
        (target if target is not None else self.surfaces).append(zone)

    def _parse_obstacles_line(self, line: str) -> None:
        p = line.split(",")
        # v2.0: 13 колонок (sector_id + 12 полей). v1: 7-10 полей.
        off = 1 if p[0].isdigit() and len(p) >= 10 else 0
        armor = int(p[off + 7]) if len(p) > off + 7 else 180
        destr = int(p[off + 8]) if len(p) > off + 8 else 1
        state = int(p[off + 9]) if len(p) > off + 9 else 0
        hp = int(p[off + 10]) if len(p) > off + 10 else 100
        ruins_delay = int(p[off + 11]) if len(p) > off + 11 else 2
        self.obstacles.append(ObstacleBox(
            p[off],
            mm_to_m(int(p[off + 1])),
            mm_to_m(int(p[off + 2])),
            mm_to_m(int(p[off + 3])),
            mm_to_m(int(p[off + 4])),
            mm_to_m(int(p[off + 5])),
            ic_yaw_to_deg(int(p[off + 6])),
            armor, destr,
            state=state, health_pct=hp, ruins_spawn_delay_sec=ruins_delay,
        ))

    def _parse_vegetation_line(self, line: str) -> None:
        # v2: asset_id, cx_mm, cy_mm, radius_mm, density_pct, seed
        p = line.split(",")
        density = float(int(p[4])) / 100.0 if len(p) > 4 else 0.75
        seed = int(p[5]) if len(p) > 5 else 0
        self.vegetation.append(VegetationZone(
            p[0],
            mm_to_m(int(p[1])), mm_to_m(int(p[2])), mm_to_m(int(p[3])),
            0,              # concealment_pct — из env_objects.json (C-клиент)
            density,
            seed,
        ))

    def _parse_tactical_symbols_line(self, line: str) -> None:
        p = line.split(",")
        if len(p) < 6:
            return
        team = p[6] if len(p) > 6 else ""
        self.tactical_symbols.append(TacticalSymbol(
            symbol_id=p[1],
            center_x_m=mm_to_m(int(p[2])),
            center_y_m=mm_to_m(int(p[3])),
            radius_m=mm_to_m(int(p[4])),
            yaw_deg=ic_yaw_to_deg(int(p[5])),
            team=team,
        ))
