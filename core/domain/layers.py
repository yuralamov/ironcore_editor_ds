"""Слои карты: грунты, укрытия, растительность.

Простые value-объекты. Никакой логики сохранения/экспорта — только данные.
"""
from dataclasses import dataclass


@dataclass
class SurfaceZone:
    """Прямоугольная зона грунта. surface_type: 1..9."""
    surface_type: int
    min_x_m: float
    min_y_m: float
    max_x_m: float
    max_y_m: float


@dataclass
class ObstacleBox:
    """Ориентированный по yaw прямоугольник-укрытие.

    Расширенные поля v2.0:
      * state: 0 = intact, 1 = damaged, 2 = destroyed
      * health_pct: 0..100 (% от structural_hp из env_objects.json)
      * ruins_spawn_delay_sec: задержка спавна руины (сек, 0..10)
    """
    asset_id: str
    center_x_m: float
    center_y_m: float
    width_m: float
    length_m: float
    height_m: float
    yaw_deg: float = 0.0
    wall_armor_mm: int = 180
    destructible: int = 1
    state: int = 0
    health_pct: int = 100
    ruins_spawn_delay_sec: int = 2


@dataclass
class VegetationZone:
    """Лесной массив / кустарник (круг в плане).

    seed — xorshift32-семя для детерминированной расстановки стволов.
    Если seed=0 — writer сгенерирует его как хэш от (asset_id, cx, cy).
    """
    asset_id: str
    center_x_m: float
    center_y_m: float
    radius_m: float
    concealment_pct: int = 45
    tree_density: float = 0.7
    seed: int = 0
