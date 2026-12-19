"""Пресеты объектов, биомов, грунтов и кистей рельефа.

"""
from typing import Dict, Tuple

# asset_id -> (width_m, length_m, height_m, wall_armor_mm, destructible)
OBSTACLE_PRESETS: Dict[str, Tuple[float, float, float, int, int]] = {
    "barn_wood":       (12.0, 20.0,  6.0,  15, 1),
    "brick_house":     (14.0, 22.0,  8.0, 180, 1),
    "ruins_wall":      ( 4.0, 18.0,  3.5, 160, 1),
    "factory_hangar":  (28.0, 50.0, 11.0, 120, 1),
    "concrete_bunker": (10.0, 12.0,  3.5, 999, 0),
    "granite_rock":    (12.0, 14.0,  5.0, 999, 0),
}

# asset_id -> (concealment_pct, tree_density)
VEGETATION_PRESETS: Dict[str, Tuple[int, float]] = {
    "pine_forest": (50, 0.80),
    "oak_forest":  (55, 0.75),
    "bushes":      (35, 0.90),
    "tall_grass":  (25, 0.95),
}

# surface_type -> (title, default_segment_length_m)
SURFACE_PRESETS: Dict[int, Tuple[str, float]] = {
    1: ("Трава", 0.0),
    2: ("Шоссе (ASPHALT)", 20.0),
    3: ("Грунт (DIRT)", 20.0),
    4: ("Болото (SWAMP)", 25.0),
    5: ("Брод (SHALLOW_FORD)", 15.0),
    6: ("Глубокая вода (DEEP_WATER)", 15.0),
    7: ("Бетон (CONCRETE)", 18.0),
    8: ("Щебень (GRAVEL)", 18.0),
    9: ("Лёд (ICE)", 15.0),
}

# symbol_id -> {is_area, size_m|radius_m, display_name}
SYMBOL_PRESETS = {
    "at_hedgehog":  {"is_area": False, "size_m":    8.0, "display_name": "Противотанковый ёж"},
    "dragon_teeth": {"is_area": False, "size_m":   12.0, "display_name": "Надолбы"},
    "minefield_at": {"is_area": True,  "radius_m": 30.0, "display_name": "Минное поле ПТМ"},
    "minefield_ap": {"is_area": True,  "radius_m": 30.0, "display_name": "Минное поле ППМ"},
    "abatis":       {"is_area": True,  "radius_m": 20.0, "display_name": "Завал"},
}

# name -> (mode, radius_m, strength_per_sec)
TERRAIN_PRESETS: Dict[str, Tuple[str, float, float]] = {
    "hills":   ("RAISE",   150.0, 1.5),
    "valley":  ("LOWER",   200.0, 1.0),
    "plateau": ("PLATEAU", 100.0, 1.0),
    "river":   ("RIVER",    45.0, 1.0),
    "ford":    ("FORD",     25.0, 0.8),
    "flatten": ("SMOOTH",   80.0, 1.0),
}
