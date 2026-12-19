"""Условный тактический знак на планшете (СССР/РФ)."""
from dataclasses import dataclass


@dataclass
class TacticalSymbol:
    """Один знак. symbol_id: см. presets.SYMBOL_PRESETS.

    Для точечных знаков (at_hedgehog, dragon_teeth) radius_m = 0,
    размер задаётся пресетом. Для площадных (minefield_*, abatis) radius_m > 0.
    team — опционально (пусто для нейтральных знаков).
    """
    symbol_id: str
    center_x_m: float
    center_y_m: float
    radius_m: float = 0.0
    yaw_deg: float = 0.0
    team: str = ""
