"""Единый реестр ключей слоёв карты.

Используется в UI (canvas_2d, main_window) и в рендере (tactical_2d).
Ключи не должны расходиться между слоями.
"""

BASE_SURFACE = "BASE_SURFACE"

HEIGHTMAP = "HEIGHTMAP"
CONTOURS = "CONTOURS"
SURFACES = "SURFACES"
OBSTACLES = "OBSTACLES"
VEGETATION = "VEGETATION"
TACTICAL = "TACTICAL"
TACTICAL_SYMBOLS = "TACTICAL_SYMBOLS"

ALL_LAYERS = (
    BASE_SURFACE,
    HEIGHTMAP, CONTOURS, SURFACES, OBSTACLES, VEGETATION,
    TACTICAL, TACTICAL_SYMBOLS,
)

LAYER_TITLES = {
    BASE_SURFACE:       "Базовая поверхность (под рельефом)",
    HEIGHTMAP:          "Рельеф и водоёмы [HEIGHTMAP]",
    CONTOURS:           "Топографические изогипсы (2.5 м)",
    SURFACES:           "Грунты и дороги [SURFACES]",
    OBSTACLES:          "Здания и укрытия [OBSTACLES]",
    VEGETATION:         "Леса и кустарник [VEGETATION]",
    TACTICAL:           "Базы, спавны, точки [TACTICAL]",
    TACTICAL_SYMBOLS:   "Условные знаки (СССР/РФ)",
}


def default_layer_visibility() -> dict:
    """Все слои включены по умолчанию."""
    return {k: True for k in ALL_LAYERS}
