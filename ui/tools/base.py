"""Базовые типы для инструментов редактора.

Инструменты работают с WORLD-координатами (метры), не с пикселями.
Canvas конвертирует screen → world перед вызовом on_press/on_move/on_release.

Протокол контекста (ToolContext) — duck typing, без явного наследования:
    ctx.map_data                 : IronCoreMap
    ctx.undo_stack               : UndoStack
    ctx.zoom                     : float (px/m)
    ctx.selection                : Any | None
    ctx.set_selection(obj)       : None
    ctx.request_repaint()        : None
    ctx.active_surface_type      : int
    ctx.active_bundle_key        : str
    ctx.active_obstacle_asset    : str
    ctx.active_veg_asset         : str
    ctx.active_symbol_id         : str
    ctx.brush_mode               : str
    ctx.brush_radius_m           : float
    ctx.brush_strength_per_sec   : float
    ctx.snap_grid_m              : float
    ctx.world_to_screen(x, y)    : QPointF (для draw_preview)
"""
from abc import ABC
from dataclasses import dataclass
from typing import Tuple

from PySide6.QtGui import QPainter

WorldXY = Tuple[float, float]


@dataclass
class Modifiers:
    """Модификаторы клавиатуры на момент события."""
    shift: bool = False
    ctrl: bool = False
    alt: bool = False

    @classmethod
    def none(cls) -> "Modifiers":
        return cls()


class BaseTool(ABC):
    """Абстрактный инструмент. Наследники реализуют логику события.

    Все методы имеют дефолтные no-op реализации — наследник переопределяет
    только нужные.
    """

    name: str = "tool"
    display_name: str = "Инструмент"
    tooltip: str = ""

    # Жизненный цикл
    def activate(self, ctx) -> None:
        pass

    def deactivate(self, ctx) -> None:
        pass

    # События мыши (world-координаты в метрах)
    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        pass

    def on_move(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        pass

    def on_release(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        pass

    # Колесо мыши
    def on_wheel(self, ctx, world: WorldXY, delta: int, mods: Modifiers) -> bool:
        """True — инструмент обработал; False — canvas сам сделает zoom."""
        return False

    # Клавиатура
    def on_key(self, ctx, key: int, mods: Modifiers) -> bool:
        """True — обработано; False — пропустить наверх."""
        return False

    # Отрисовка (вызывается из canvas.paintEvent)
    def draw_preview(self, painter: QPainter, ctx) -> None:
        pass


class ToolError(RuntimeError):
    """Ошибка валидации инструмента."""
