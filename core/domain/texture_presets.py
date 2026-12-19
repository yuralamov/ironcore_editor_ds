"""Пресеты текстур: инструмент → комплекты (bundles).

Структура:
    data/assets/textures/<tool_dir>/
        preset.json          ← {"surface_type": N, "items": {<folder>: {...}}}
        <bundle_folder>/     ← комплект (sparse_grass_2k, dirt_02, ...)
            albedo.png       ← обязательный
            normal.png       ← опционально
            roughness.png    ← опционально
            ao.png           ← опционально

Fallback:
  * комплект с albedo.png, но без записи в items → display_name = folder;
  * каталог без albedo.png → игнорируется;
  * preset.json без surface_type → весь tool_dir игнорируется;
  * каталоги, начинающиеся с "_" → игнорируются (архив/черновики).
"""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class TextureBundle:
    folder_name: str
    tool_name: str
    surface_type: int
    display_name: str
    display_name_en: str
    tile_size_m: float
    url: str
    albedo_path: Path
    normal_path: Path
    roughness_path: Path
    ao_path: Path

    def has_normal(self) -> bool:
        return self.normal_path.exists()

    def has_ao(self) -> bool:
        return self.ao_path.exists()

    def has_roughness(self) -> bool:
        return self.roughness_path.exists()


@dataclass
class ToolDir:
    name: str
    path: Path
    surface_type: int
    bundles: Dict[str, TextureBundle] = field(default_factory=dict)


_tools: Dict[str, ToolDir] = {}
_tools_by_surface: Dict[int, ToolDir] = {}


def _read_preset_json(tool_path: Path) -> dict:
    p = tool_path / "preset.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _scan_tool(tool_path: Path) -> Optional[ToolDir]:
    if not tool_path.is_dir() or tool_path.name.startswith("_"):
        return None
    meta = _read_preset_json(tool_path)
    surface_type = meta.get("surface_type")
    if surface_type is None:
        return None
    try:
        surface_type = int(surface_type)
    except (TypeError, ValueError):
        return None

    items = meta.get("items", {})
    tool = ToolDir(name=tool_path.name, path=tool_path, surface_type=surface_type)

    for sub in sorted(tool_path.iterdir()):
        if not sub.is_dir() or sub.name.startswith("_"):
            continue
        albedo = sub / "albedo.png"
        if not albedo.exists():
            continue
        info = items.get(sub.name, {})
        tool.bundles[sub.name] = TextureBundle(
            folder_name=sub.name,
            tool_name=tool.name,
            surface_type=surface_type,
            display_name=info.get("display_name", sub.name),
            display_name_en=info.get("display_name_en", sub.name),
            tile_size_m=float(info.get("tile_size_m", 8.0)),
            url=info.get("url", ""),
            albedo_path=albedo,
            normal_path=sub / "normal.png",
            roughness_path=sub / "roughness.png",
            ao_path=sub / "ao.png",
        )
    return tool


def load_all(root: Optional[Path] = None) -> None:
    """Сканирует все tool_dir. Вызывать при старте и в тестах."""
    global _tools, _tools_by_surface
    if root is None:
        root = Path(__file__).parent.parent.parent / "data" / "assets" / "textures"
    _tools = {}
    _tools_by_surface = {}
    if not root.exists():
        return
    for sub in sorted(root.iterdir()):
        if not sub.is_dir():
            continue
        tool = _scan_tool(sub)
        if tool is None:
            continue
        _tools[tool.name] = tool
        if tool.surface_type not in _tools_by_surface:
            _tools_by_surface[tool.surface_type] = tool


def list_tools() -> List[ToolDir]:
    return sorted(_tools.values(), key=lambda t: t.name)


def get_tool(name: str) -> Optional[ToolDir]:
    return _tools.get(name)


def get_tool_by_surface(surface_type: int) -> Optional[ToolDir]:
    return _tools_by_surface.get(surface_type)


def list_bundles(surface_type: int) -> List[TextureBundle]:
    tool = get_tool_by_surface(surface_type)
    if tool is None:
        return []
    return list(tool.bundles.values())


def get_bundle(surface_type: int, folder_name: str) -> Optional[TextureBundle]:
    tool = get_tool_by_surface(surface_type)
    if tool is None:
        return None
    return tool.bundles.get(folder_name)


def first_bundle(surface_type: int) -> Optional[TextureBundle]:
    bundles = list_bundles(surface_type)
    return bundles[0] if bundles else None
