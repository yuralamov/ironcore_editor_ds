"""Пресеты карт (META + sky). data/presets/map_presets.json."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class MapPreset:
    key: str
    display_name: str
    display_name_en: str
    season: str
    time_of_day: str
    weather: str
    ambient_temp_c: int
    ice_thickness_mm: int
    wind_speed_mm_s: int
    wind_direction_u16: int
    ground_wetness_pct: int
    fog_density_pct: int
    sky_asset: str


_presets: Dict[str, MapPreset] = {}


def load_all(root: Optional[Path] = None) -> None:
    global _presets
    _presets = {}
    if root is None:
        root = Path(__file__).parent.parent.parent / "data" / "presets"
    f = root / "map_presets.json"
    if not f.exists():
        return
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    for key, info in data.get("items", {}).items():
        _presets[key] = MapPreset(
            key=key,
            display_name=info.get("display_name", key),
            display_name_en=info.get("display_name_en", key),
            season=info.get("season", "SUMMER"),
            time_of_day=info.get("time_of_day", "NOON"),
            weather=info.get("weather", "CLEAR"),
            ambient_temp_c=int(info.get("ambient_temp_c", 20)),
            ice_thickness_mm=int(info.get("ice_thickness_mm", 0)),
            wind_speed_mm_s=int(info.get("wind_speed_mm_s", 1000)),
            wind_direction_u16=int(info.get("wind_direction_u16", 0)),
            ground_wetness_pct=int(info.get("ground_wetness_pct", 0)),
            fog_density_pct=int(info.get("fog_density_pct", 5)),
            sky_asset=info.get("sky_asset", ""),
        )


def list_presets() -> List[MapPreset]:
    return list(_presets.values())


def get_preset(key: str) -> Optional[MapPreset]:
    return _presets.get(key)


def apply_preset(map_obj, preset: MapPreset) -> None:
    """Применить пресет к карте (META + sky)."""
    map_obj.season = preset.season
    map_obj.default_weather = preset.weather
    map_obj.time_of_day = preset.time_of_day
    map_obj.ambient_temp_c = preset.ambient_temp_c
    map_obj.ice_thickness_mm = preset.ice_thickness_mm
    map_obj.wind_speed_mm_s = preset.wind_speed_mm_s
    map_obj.wind_direction_u16 = preset.wind_direction_u16
    map_obj.ground_wetness_pct = preset.ground_wetness_pct
    map_obj.fog_density_pct = preset.fog_density_pct
    map_obj.sky_asset = preset.sky_asset
