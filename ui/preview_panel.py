"""Панель предпросмотра. Показывает контент по активному инструменту."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from core.domain import texture_presets, surface_fill_presets
from core.i18n import t

BRUSH_MODE_DESCRIPTIONS = {
    "RAISE": "Поднять рельеф под курсором",
    "LOWER": "Опустить рельеф",
    "SMOOTH": "Сгладить склон",
    "PLATEAU": "Выровнять по максимуму в радиусе",
    "RIVER": "Прорезать русло (глубина -1.3 .. -3.0 м)",
    "FORD": "Мелководье (-0.15 .. -1.0 м)",
    "FLATTEN_TO": "Выровнять к целевой высоте",
}


class PreviewPanel(QWidget):
    """Панель предпросмотра (правая сторона, под инспектором)."""

    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self._canvas = canvas

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self._title = QLabel(t("panel.material"))
        self._title.setStyleSheet("font-weight: bold; color: #2B5B84;")
        layout.addWidget(self._title)

        self._image = QLabel()
        self._image.setFixedSize(180, 180)
        self._image.setAlignment(Qt.AlignCenter)
        self._image.setStyleSheet("background: #2a2a2a; border: 1px solid #555;")
        layout.addWidget(self._image, alignment=Qt.AlignCenter)

        self._name = QLabel("—")
        self._name.setAlignment(Qt.AlignCenter)
        self._name.setWordWrap(True)
        layout.addWidget(self._name)

        self._detail = QLabel("")
        self._detail.setAlignment(Qt.AlignCenter)
        self._detail.setStyleSheet("color: #888; font-size: 10px;")
        self._detail.setWordWrap(True)
        layout.addWidget(self._detail)

        self._url = QLabel("")
        self._url.setAlignment(Qt.AlignCenter)
        self._url.setWordWrap(True)
        self._url.setStyleSheet("color: #6a9; font-size: 10px;")
        self._url.setTextInteractionFlags(Qt.TextBrowserInteraction)
        layout.addWidget(self._url)

        layout.addStretch()
        self.update_from_tool()

    # --- Внешний API ---

    def update_from_tool(self) -> None:
        """Обновить содержимое по активному инструменту."""
        tool = self._canvas.active_tool
        if tool == "height_brush":
            self._show_brush_mode()
        elif tool in ("texture_brush", "surface_rect", "surface_line"):
            self._show_surface()
        elif tool == "vegetation_circle":
            self._show_vegetation()
        elif tool == "obstacle_place":
            self._show_obstacle()
        elif tool == "symbol_place":
            self._show_symbol()
        else:
            self._show_empty()

    def update_active(self) -> None:
        """Совместимость с прежним API."""
        self.update_from_tool()

    def show_fill_preset(self, key: str) -> None:
        """Показать пресет «Поверхность» (заливка всей карты)."""
        self._reset()
        self._title.setText("Поверхность")
        preset = surface_fill_presets.get_preset(key)
        if preset is None:
            self._image.setText(f"нет пресета\n{key}")
            self._name.setText("")
            return

        albedo = preset.bundle_path / "albedo.png"
        pix = QPixmap(str(albedo))
        if not pix.isNull():
            pix = pix.scaled(180, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._image.setPixmap(pix)
        else:
            self._image.setText("файл не найден")
        self._name.setText(preset.display_name)
        self._detail.setText(f"тип {preset.surface_type}, тайлинг {preset.tile_size_m:.1f} м")
        if preset.url:
            self._url.setText(f'<a href="{preset.url}">{preset.url}</a>')
            self._url.setOpenExternalLinks(True)

    # --- Режимы отображения ---

    def _reset(self):
        self._image.setPixmap(QPixmap())
        self._image.setText("")
        self._name.setText("")
        self._detail.setText("")
        self._url.setText("")

    def _show_empty(self):
        self._reset()
        self._title.setText(t("panel.material"))
        self._image.setText("Выделение\n/ Перемещение")
        self._name.setText("Активный инструмент не использует материал")

    def _show_brush_mode(self):
        self._reset()
        mode = self._canvas.brush_mode
        self._title.setText("Режим кисти")
        self._image.setText(mode)
        self._name.setText(BRUSH_MODE_DESCRIPTIONS.get(mode, mode))
        self._detail.setText(
            f"Радиус: {self._canvas.brush_radius_m:.0f} м · "
            f"Сила: {self._canvas.brush_strength_per_sec:.0f} м/сек"
        )

    def _show_surface(self):
        self._reset()
        self._title.setText(t("panel.material"))
        surf = getattr(self._canvas, "active_surface_type", 1)
        bundle_key = getattr(self._canvas, "active_bundle_key", "")

        preset = None
        if bundle_key:
            preset = texture_presets.get_bundle(surf, bundle_key)
        if preset is None:
            preset = texture_presets.first_bundle(surf)

        if preset is None:
            self._image.setText(f"тип {surf}\n(нет текстуры)")
            self._name.setText(t(f"surface.{surf}"))
            self._detail.setText(f"surface_type = {surf}")
            return

        pix = QPixmap(str(preset.albedo_path))
        if not pix.isNull():
            pix = pix.scaled(180, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._image.setPixmap(pix)
        else:
            self._image.setText("файл не найден")
        self._name.setText(preset.display_name)
        self._detail.setText(f"тип {surf}, тайлинг {preset.tile_size_m:.1f} м")
        if preset.url:
            self._url.setText(f'<a href="{preset.url}">{preset.url}</a>')
            self._url.setOpenExternalLinks(True)

    def _show_vegetation(self):
        self._reset()
        self._title.setText("Лесной биом")
        asset = self._canvas.active_veg_asset
        from core.domain.presets import VEGETATION_PRESETS
        info = VEGETATION_PRESETS.get(asset)
        self._image.setText(asset)
        self._name.setText(
            t(f"vegetation.{asset}") if f"vegetation.{asset}" in self._t_keys() else asset
        )
        if isinstance(info, tuple) and len(info) == 2:
            conceal, density = info
            self._detail.setText(f"скрытность {conceal}% · плотность {density}")
        elif isinstance(info, dict):
            self._detail.setText(
                f"скрытность {info.get('concealment_pct', '?')}% · "
                f"плотность {info.get('tree_density', '?')}"
            )

    def _show_obstacle(self):
        self._reset()
        self._title.setText("Укрытие")
        asset = self._canvas.active_obstacle_asset
        from core.domain.presets import OBSTACLE_PRESETS
        info = OBSTACLE_PRESETS.get(asset)
        self._image.setText(asset)
        self._name.setText(
            t(f"obstacle.{asset}") if f"obstacle.{asset}" in self._t_keys() else asset
        )
        if isinstance(info, tuple) and len(info) >= 5:
            w, l, h, armor, destr = info[:5]
            self._detail.setText(f"{w} × {l} × {h} м · броня {armor} мм")
        elif isinstance(info, dict):
            self._detail.setText(
                f"{info.get('width_m', '?')} × {info.get('length_m', '?')} × "
                f"{info.get('height_m', '?')} м"
            )

    def _show_symbol(self):
        self._reset()
        self._title.setText("Тактический знак")
        sid = self._canvas.active_symbol_id
        from core.domain.presets import SYMBOL_PRESETS
        info = SYMBOL_PRESETS.get(sid, {})
        self._image.setText(sid)
        self._name.setText(
            t(f"symbol.{sid}") if f"symbol.{sid}" in self._t_keys() else sid
        )
        if info:
            size = info.get("size_m") or info.get("radius_m")
            self._detail.setText(f"размер {size} м")

    @staticmethod
    def _t_keys():
        from core.i18n import _translations
        return _translations
