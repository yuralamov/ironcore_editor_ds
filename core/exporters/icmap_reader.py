"""Загрузка map.icmap. Делегирует IronCoreMap.load_icmap (обратная совместимость)."""
from core.domain.map_model import IronCoreMap


def read_icmap(filepath: str) -> IronCoreMap:
    """Читает .icmap. Поддерживает старые карты без format_version."""
    return IronCoreMap.load_icmap(filepath)
