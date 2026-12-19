"""PrimitivePalette: единая палитра примитивов редактора."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class PaletteItem:
    key: str
    label: str
    data: object = None


@dataclass
class PrimitivePalette:
    """Палитра для UI: группы → элементы."""
    surfaces: List[PaletteItem] = field(default_factory=list)
    obstacles: List[PaletteItem] = field(default_factory=list)
    vegetation: List[PaletteItem] = field(default_factory=list)
    symbols: List[PaletteItem] = field(default_factory=list)
    brush_modes: List[PaletteItem] = field(default_factory=list)

    @classmethod
    def default(cls) -> "PrimitivePalette":
        from core.domain.presets import (
            OBSTACLE_PRESETS, SURFACE_PRESETS, SYMBOL_PRESETS, VEGETATION_PRESETS,
        )
        from core.terrain.brush import BRUSH_MODES
        from core.i18n import t

        return cls(
            surfaces=[
                PaletteItem(f"surf_{code}", t(f"surface.{code}"), code)
                for code in SURFACE_PRESETS
            ],
            obstacles=[
                PaletteItem(f"obs_{asset}", t(f"obstacle.{asset}"), asset)
                for asset in OBSTACLE_PRESETS
            ],
            vegetation=[
                PaletteItem(f"veg_{asset}", t(f"vegetation.{asset}"), asset)
                for asset in VEGETATION_PRESETS
            ],
            symbols=[
                PaletteItem(f"sym_{sid}", t(f"symbol.{sid}"), sid)
                for sid in SYMBOL_PRESETS
            ],
            brush_modes=[
                PaletteItem(f"brush_{m}", t(f"brush_mode.{m}"), m)
                for m in BRUSH_MODES
            ],
        )


def find_item(items: List[PaletteItem], data) -> Optional[PaletteItem]:
    for item in items:
        if item.data == data:
            return item
    return None
