"""Абстракция рендерера 3D-вьюпорта.

Позволяет в будущем добавить Vulkan-реализацию, не трогая UI-код.
Контракт: любой рендерер принимает IronCoreMap + камеру и рисует сцену.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class CameraState:
    """Орбитальная камера. Единая для всех бэкендов.

    view_mode:
      * "orbit"     — орбитальная (как раньше);
      * "commander" — вид из люка командира (F2);
      * "gunner"    — вид через прицел наводчика (F3).
    """
    target_x: float = 0.0
    target_z: float = 0.0
    distance: float = 850.0
    yaw_deg: float = 45.0
    pitch_deg: float = 38.0
    view_mode: str = "orbit"


class ViewportRenderer(ABC):
    """ABC для рендера 3D-сцены карты."""

    @abstractmethod
    def set_map(self, map_obj) -> None:
        """Установить карту. Приводит к пересборке мешей на следующем кадре."""

    @abstractmethod
    def mark_dirty(self) -> None:
        """Пометить сцену грязной (пересборка при следующем кадре)."""

    @abstractmethod
    def set_camera(self, camera: CameraState) -> None:
        """Установить состояние камеры."""

    @abstractmethod
    def shutdown(self) -> None:
        """Освободить GPU-ресурсы. Вызывать в closeEvent."""
