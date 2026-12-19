"""Тонкая обёртка для совместимости со старым API.

Вся логика — в core.pipeline.map_compiler.
"""
from core.pipeline.map_compiler import compile_map_bundle


def export_map_bundle(map_obj, base_dir: str = "./data/maps") -> str:
    """Экспорт Map Bundle. Возвращает путь к каталогу."""
    return compile_map_bundle(map_obj, base_dir=base_dir)
