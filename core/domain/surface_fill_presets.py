"""Пресеты для «Поверхность (заливка всей карты)».

Структура:
    data/assets/textures/surface_fill/
        preset.json         ← список того, чем можно залить всю карту
        <bundle>/albedo.png ← уникальные комплекты (опционально)

preset.json:
    {
      "items": {
        "<key>": {
          "display_name": "Луг",
          "display_name_en": "Meadow",
          "bundle_path": "terrain_grass/grass_ground_2k",
          "surface_type": 1,
          "tile_size_m": 8.0,
          "url": "..."
        }
      }
    }

`bundle_path` — относительно `data/assets/textures/`.
Может ссылаться на существующий `terrain_*/*` (избранное) ИЛИ
на локальный `surface_fill/*` (уникальное).

Fallback: если папка не содержит `albedo.png` — пресет пропускается.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class FillPreset:
    key: str
    display_name: str
    display_name_en: str
    surface_type: int
    bundle_path: Path
    tile_size_m: float
    url: str = ""


_presets: Dict[str, FillPreset] = {}


def load_all(root: Optional[Path] = None) -> None:
    global _presets
    _presets = {}
    if root is None:
        root = (Path(__file__).parent.parent.parent
                / "data" / "assets" / "textures" / "surface_fill")
    if not root.exists():
        return
    preset_file = root / "preset.json"
    if not preset_file.exists():
        return
    try:
        data = json.loads(preset_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return

    items = data.get("items", {})
    textures_root = root.parent

    for key, info in items.items():
        bundle_rel = info.get("bundle_path", "")
        if not bundle_rel:
            continue
        bundle_dir = textures_root / bundle_rel
        if not (bundle_dir / "albedo.png").exists():
            continue
        surface_type = info.get("surface_type")
        if surface_type is None:
            continue
        _presets[key] = FillPreset(
            key=key,
            display_name=info.get("display_name", key),
            display_name_en=info.get("display_name_en", key),
            surface_type=int(surface_type),
            bundle_path=bundle_dir,
            tile_size_m=float(info.get("tile_size_m", 8.0)),
            url=info.get("url", ""),
        )


def list_presets() -> List[FillPreset]:
    return list(_presets.values())


def get_preset(key: str) -> Optional[FillPreset]:
    return _presets.get(key)


def first_preset() -> Optional[FillPreset]:
    p = list_presets()
    return p[0] if p else None
