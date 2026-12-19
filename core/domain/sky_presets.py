"""Пресеты неба: data/assets/sky/<bundle>/panorama.png + preset.json.

Структура:
    data/assets/sky/
        preset.json                    ← {"type": "equirectangular", "items": {...}}
        <bundle>/panorama.png          ← equirectangular PNG/JPG

Fallback:
  * нет preset.json → первый каталог с panorama.png становится bundle;
  * нет panorama.png в bundle → bundle игнорируется.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class SkyBundle:
    folder_name: str
    display_name: str
    display_name_en: str
    url: str
    panorama_path: Path


_bundles: Dict[str, SkyBundle] = {}


def _load_preset(tool_dir: Path) -> dict:
    p = tool_dir / "preset.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def load_all(root: Optional[Path] = None) -> None:
    global _bundles
    if root is None:
        root = Path(__file__).parent.parent.parent / "data" / "assets" / "sky"
    _bundles = {}
    if not root.exists():
        return

    meta = _load_preset(root)
    items = meta.get("items", {})

    for sub in sorted(root.iterdir()):
        if not sub.is_dir() or sub.name.startswith("_"):
            continue
        pano = None
        for ext in ("png", "jpg", "jpeg"):
            candidate = sub / f"panorama.{ext}"
            if candidate.exists():
                pano = candidate
                break
        if pano is None:
            continue
        info = items.get(sub.name, {})
        _bundles[sub.name] = SkyBundle(
            folder_name=sub.name,
            display_name=info.get("display_name", sub.name),
            display_name_en=info.get("display_name_en", sub.name),
            url=info.get("url", ""),
            panorama_path=pano,
        )


def list_bundles() -> List[SkyBundle]:
    return sorted(_bundles.values(), key=lambda b: b.folder_name)


def get_bundle(name: str) -> Optional[SkyBundle]:
    return _bundles.get(name)


def first_bundle() -> Optional[SkyBundle]:
    b = list_bundles()
    return b[0] if b else None
