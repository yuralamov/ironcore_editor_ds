"""Команды Undo/Redo. Command pattern вместо deepcopy всей карты.

  * PaintHeightmapCommand хранит только bbox (start_row, end_row, start_col, end_col)
    и два снимка before/after для этого bbox;
  * Add/Remove/MoveObjectCommand работают с одним объектом;
  * ReplaceBaseSurfaceCommand — смена base_surface_type + base_bundle_key +
    очистка surfaces (кнопка «Залить всю карту»).

Восстановление heightmap НЕ подменяет массив целиком (ломает BrushContext),
а пишет значения в существующий через срез [rs, cs] = ...
"""
from abc import ABC, abstractmethod
from typing import Any, Optional, Tuple

import numpy as np

Bbox = Tuple[slice, slice]


class BaseCommand(ABC):
    """Команда Undo/Redo. apply() — выполнить, revert() — откатить."""

    @abstractmethod
    def apply(self) -> None:
        ...

    @abstractmethod
    def revert(self) -> None:
        ...

    @property
    def name(self) -> str:
        return self.__class__.__name__


# ---------- Работа с heightmap ----------------------------------------------

class PaintHeightmapCommand(BaseCommand):
    """Один штрих кисти — только bbox, не вся карта."""

    def __init__(
        self,
        heightmap: np.ndarray,
        bbox: Bbox,
        before: np.ndarray,
        after: np.ndarray,
    ):
        self._heightmap = heightmap
        self._bbox = bbox
        self._before = before.copy()
        self._after = after.copy()

    def apply(self) -> None:
        self._heightmap[self._bbox] = self._after

    def revert(self) -> None:
        self._heightmap[self._bbox] = self._before

    @property
    def name(self) -> str:
        return "Кисть рельефа"


# ---------- Работа с коллекциями объектов -----------------------------------

def _get_collection(map_obj, collection_name: str) -> list:
    if not hasattr(map_obj, collection_name):
        raise AttributeError(f"IronCoreMap has no collection '{collection_name}'")
    return getattr(map_obj, collection_name)


class AddObjectCommand(BaseCommand):
    """Добавление объекта в коллекцию."""

    def __init__(self, map_obj, collection_name: str, obj: Any):
        self._map = map_obj
        self._col = collection_name
        self._obj = obj

    def apply(self) -> None:
        _get_collection(self._map, self._col).append(self._obj)

    def revert(self) -> None:
        col = _get_collection(self._map, self._col)
        try:
            col.remove(self._obj)
        except ValueError:
            pass

    @property
    def name(self) -> str:
        return f"Добавить {self._col}"


class RemoveObjectCommand(BaseCommand):
    """Удаление объекта. Хранит index — восстанавливает на том же месте."""

    def __init__(self, map_obj, collection_name: str, obj: Any):
        self._map = map_obj
        self._col = collection_name
        self._obj = obj
        self._index: Optional[int] = None

    def apply(self) -> None:
        col = _get_collection(self._map, self._col)
        try:
            self._index = col.index(self._obj)
            col.pop(self._index)
        except ValueError:
            self._index = None

    def revert(self) -> None:
        if self._index is None:
            return
        col = _get_collection(self._map, self._col)
        col.insert(self._index, self._obj)

    @property
    def name(self) -> str:
        return f"Удалить {self._col}"


class MoveObjectCommand(BaseCommand):
    """Перемещение/поворот объекта. before/after — словари полей."""

    def __init__(self, obj: Any, before: dict, after: dict):
        self._obj = obj
        self._before = dict(before)
        self._after = dict(after)

    def _set(self, values: dict) -> None:
        for key, val in values.items():
            setattr(self._obj, key, val)

    def apply(self) -> None:
        self._set(self._after)

    def revert(self) -> None:
        self._set(self._before)

    @property
    def name(self) -> str:
        return "Перемещение"


# ---------- Заливка всей карты базовой поверхностью -------------------------

class ReplaceBaseSurfaceCommand(BaseCommand):
    """Сменить базовую поверхность карты (стирает все surfaces).

    Используется кнопкой «Залить всю карту». Откатывает:
    base_surface_type, base_bundle_key, surfaces.
    """

    def __init__(self, map_obj, new_surface_type: int, new_bundle_key: str):
        self._map = map_obj
        self._new_type = new_surface_type
        self._new_bundle = new_bundle_key
        self._old = None

    def apply(self) -> None:
        self._old = (
            self._map.base_surface_type,
            self._map.base_bundle_key,
            list(self._map.surfaces),
        )
        self._map.base_surface_type = self._new_type
        self._map.base_bundle_key = self._new_bundle
        self._map.surfaces = []

    def revert(self) -> None:
        if self._old is None:
            return
        (
            self._map.base_surface_type,
            self._map.base_bundle_key,
            self._map.surfaces,
        ) = self._old

    @property
    def name(self) -> str:
        return "Заливка поверхности"


# ---------- Снимок полей объекта ---------------------------------------------

POSITION_FIELDS_OBSTACLE = ("center_x_m", "center_y_m", "yaw_deg")
POSITION_FIELDS_SPAWN = ("x_m", "y_m", "yaw_deg")
POSITION_FIELDS_BASE = ("min_x_m", "min_y_m", "max_x_m", "max_y_m")


def snapshot(obj: Any, fields: tuple) -> dict:
    """Снимок указанных полей объекта в словарь для MoveObjectCommand."""
    return {f: getattr(obj, f) for f in fields if hasattr(obj, f)}


def position_fields(obj: Any) -> tuple:
    """Автовыбор полей позиции по типу объекта."""
    if hasattr(obj, "center_x_m"):
        return POSITION_FIELDS_OBSTACLE
    if hasattr(obj, "min_x_m"):
        return POSITION_FIELDS_BASE
    if hasattr(obj, "x_m"):
        return POSITION_FIELDS_SPAWN
    return ()
