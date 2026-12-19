"""Сохранение / загрузка черновика (.icdraft).

Формат — JSON. Внутри — снимок карты (.icmap в строке) + UI-состояние.
Undo-история НЕ сохраняется (по договорённости).
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Tuple

from core.domain.map_model import IronCoreMap
from core.exporters.icmap_writer import format_icmap
from core.terrain.smoothing import smooth_shorelines

DRAFT_FORMAT_VERSION = 1


def save_draft(path: str, map_obj: IronCoreMap, ui_state: dict) -> None:
    """Сохранить черновик в файл."""
    smoothed = smooth_shorelines(map_obj.heightmap, float(map_obj.height_step_m))
    draft = {
        "format_version": DRAFT_FORMAT_VERSION,
        "type": "icdraft",
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "map_icmap": format_icmap(map_obj, smoothed),
        "ui": ui_state or {},
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)


def load_draft(path: str) -> Tuple[IronCoreMap, dict]:
    """Загрузить черновик. Возвращает (map_obj, ui_state)."""
    with open(path, "r", encoding="utf-8") as f:
        draft = json.load(f)
    if draft.get("type") != "icdraft":
        raise ValueError(f"Не .icdraft-файл: {path}")
    if draft.get("format_version") != DRAFT_FORMAT_VERSION:
        raise ValueError(
            f"Неподдерживаемая версия черновика: {draft.get('format_version')} "
            f"(ожидается {DRAFT_FORMAT_VERSION})"
        )
    map_obj = IronCoreMap.load_icmap_from_text(draft["map_icmap"])
    ui_state = draft.get("ui") or {}
    return map_obj, ui_state
