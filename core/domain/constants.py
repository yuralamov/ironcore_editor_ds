"""Физические константы и форматные маркеры IronCore.

Единый источник истины для значений, которые разделяются между
редактором, C-сервером и C-клиентом. Не хардкодить в других модулях.
"""

# Порог брода: 0 > Z >= -1.2 м — SHALLOW_FORD; Z < -1.2 м — DEEP_WATER.
FORD_DEPTH_LIMIT_M: float = -1.2

# Пространственная сетка 8x8 для быстрого поиска препятствий на C-сервере.
SECTOR_GRID_SIZE: int = 8
SECTOR_COUNT: int = SECTOR_GRID_SIZE * SECTOR_GRID_SIZE  # 64

# Коды грунтов в surface_mask.bin (uint8_t) — контракт v2.0.
SURFACE_PLOWED_FIELD: int = 1     # Трава / пашня
SURFACE_ASPHALT: int = 2          # Асфальт
SURFACE_DIRT_ROAD: int = 3        # Грунтовка
SURFACE_SWAMP: int = 4            # Болото
SURFACE_SHALLOW_FORD: int = 5     # Брод
SURFACE_DEEP_WATER: int = 6       # Глубокая вода
SURFACE_CONCRETE: int = 7         # Бетон
SURFACE_GRAVEL: int = 8           # Щебень
SURFACE_ICE: int = 9              # Лёд

# Сезоны и погода (строки в [META] map.icmap).
SEASONS = ("SUMMER", "AUTUMN", "WINTER", "SPRING")
WEATHERS = ("CLEAR", "RAIN", "SNOW", "FOG")
TIMES_OF_DAY = ("MORNING", "NOON", "EVENING", "NIGHT")

# Форматы (версия повышается при несовместимых изменениях контракта).
ICMAP_FORMAT_VERSION: int = 2
ICSM_MAGIC: bytes = b"ICSM"
