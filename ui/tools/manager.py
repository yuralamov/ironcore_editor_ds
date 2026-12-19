"""ToolManager: активный инструмент + переключение."""
from typing import Dict

from ui.tools.base import BaseTool


class ToolManager:
    """Хранит зарегистрированные инструменты и переключает активный."""

    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._active_key: str = ""

    def register(self, key: str, tool: BaseTool) -> None:
        if not key:
            raise ValueError("tool key must be non-empty")
        if key in self._tools:
            raise ValueError(f"tool '{key}' already registered")
        self._tools[key] = tool

    @property
    def keys(self) -> list:
        return list(self._tools.keys())

    @property
    def active(self) -> BaseTool:
        if not self._active_key:
            raise RuntimeError("no active tool")
        return self._tools[self._active_key]

    @property
    def active_key(self) -> str:
        return self._active_key

    def set_active(self, key: str, ctx) -> None:
        if key not in self._tools:
            raise KeyError(f"unknown tool '{key}'")
        if key == self._active_key:
            return
        if self._active_key:
            self._tools[self._active_key].deactivate(ctx)
        self._active_key = key
        self._tools[key].activate(ctx)

    def get(self, key: str) -> BaseTool:
        return self._tools[key]
