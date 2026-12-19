"""Тактический слой: базы, спавны, точки захвата."""
from dataclasses import dataclass


@dataclass
class TacticalBase:
    team: str
    min_x_m: float
    min_y_m: float
    max_x_m: float
    max_y_m: float


@dataclass
class TacticalSpawn:
    team: str
    x_m: float
    y_m: float
    yaw_deg: float


@dataclass
class CapturePoint:
    point_id: int
    x_m: float
    y_m: float
    radius_m: float
