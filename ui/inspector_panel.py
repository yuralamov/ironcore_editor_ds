"""InspectorPanel: свойства выделенного объекта с undo.

Подход:
  * каждое редактирование спиннера группируется по editingFinished —
    drag спиннера от 0 до 100 = одна команда undo, а не сотня;
  * checkbox (destructible) коммитится сразу на stateChanged;
  * _populate — per-field setEnabled (НЕ blanket-disable всех полей сразу).
    При blanket-disable Qt теряет фокус (focusNextChild) и каждый focusInEvent
    запускает selectAll → визуально «выделяются все поля».
"""
from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel,
    QSpinBox, QVBoxLayout, QWidget,
)

from core.domain.layers import ObstacleBox, VegetationZone
from core.domain.tactical import TacticalBase, TacticalSpawn
from core.domain.tactical_symbol import TacticalSymbol
from core.undo.commands import MoveObjectCommand
from ui.widgets import SelectAllDoubleSpinBox, SelectAllSpinBox


class InspectorPanel(QWidget):
    """Правая панель свойств. Работает через canvas.selection."""

    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self._canvas = canvas
        self._insp_updating = False
        self._snapshot: Optional[dict] = None
        self._selection = None

        layout = QVBoxLayout(self)

        group = QGroupBox("Инспектор объекта")
        form = QFormLayout(group)

        self._type_lbl = QLabel("Не выбран")
        self._type_lbl.setStyleSheet("font-weight: bold; color: #2B5B84;")
        form.addRow("Объект:", self._type_lbl)

        def _dspin(minv, maxv, suffix=" м"):
            sp = SelectAllDoubleSpinBox()
            sp.setRange(minv, maxv)
            sp.setDecimals(2)
            sp.setSuffix(suffix)
            sp.setSingleStep(1.0)
            sp.editingFinished.connect(self._on_spin_committed)
            return sp

        self._spin_x = _dspin(-10000.0, 10000.0)
        self._spin_y = _dspin(-10000.0, 10000.0)
        self._spin_yaw = _dspin(0.0, 359.9, " °")
        self._spin_yaw.setSingleStep(5.0)
        self._spin_w = _dspin(0.1, 5000.0)
        self._spin_l = _dspin(0.1, 5000.0)
        self._spin_h = _dspin(0.5, 500.0)
        self._spin_armor = SelectAllSpinBox()
        self._spin_armor.setRange(0, 999)
        self._spin_armor.setSuffix(" мм")
        self._spin_armor.editingFinished.connect(self._on_spin_committed)

        form.addRow("X:", self._spin_x)
        form.addRow("Y:", self._spin_y)
        form.addRow("Курс:", self._spin_yaw)
        form.addRow("Ширина / R:", self._spin_w)
        form.addRow("Длина:", self._spin_l)
        form.addRow("Высота:", self._spin_h)
        form.addRow("Броня/Маск.:", self._spin_armor)

        self._chk_destr = QCheckBox("Разрушаемый")
        self._chk_destr.stateChanged.connect(self._on_checkbox_committed)
        form.addRow("", self._chk_destr)

        layout.addWidget(group)
        layout.addStretch()

        self._set_enabled(False)
        canvas.selectionChanged.connect(self._on_selection_changed)
        canvas.mapModified.connect(self._refresh_if_selection_changed)

    # ---- Заполнение формы ----

    def _on_selection_changed(self, obj) -> None:
        self._insp_updating = True
        try:
            self._populate(obj)
        finally:
            self._insp_updating = False

    def _refresh_if_selection_changed(self) -> None:
        self._on_selection_changed(self._canvas.selection)

    def _populate(self, obj) -> None:
        self._selection = obj
        if obj is None:
            self._type_lbl.setText("Не выбран")
            self._set_enabled(False)
            self._snapshot = None
            return

        # Определяем, какие поля активны для этого типа.
        if isinstance(obj, ObstacleBox):
            enabled = {self._spin_x, self._spin_y, self._spin_yaw, self._spin_w,
                       self._spin_l, self._spin_h, self._spin_armor, self._chk_destr}
        elif isinstance(obj, VegetationZone):
            enabled = {self._spin_x, self._spin_y, self._spin_w, self._spin_armor}
        elif isinstance(obj, TacticalSpawn):
            enabled = {self._spin_x, self._spin_y, self._spin_yaw}
        elif isinstance(obj, TacticalBase):
            enabled = {self._spin_x, self._spin_y, self._spin_w, self._spin_l}
        elif isinstance(obj, TacticalSymbol):
            enabled = {self._spin_x, self._spin_y, self._spin_w, self._spin_yaw}
        else:
            self._type_lbl.setText(type(obj).__name__)
            self._set_enabled(False)
            self._snapshot = None
            return

        all_widgets = (self._spin_x, self._spin_y, self._spin_yaw, self._spin_w,
                       self._spin_l, self._spin_h, self._spin_armor, self._chk_destr)
        for w in all_widgets:
            w.setEnabled(w in enabled)

        if isinstance(obj, ObstacleBox):
            self._type_lbl.setText(f"Укрытие: {obj.asset_id}")
            self._spin_x.setValue(obj.center_x_m)
            self._spin_y.setValue(obj.center_y_m)
            self._spin_yaw.setValue(obj.yaw_deg)
            self._spin_w.setValue(obj.width_m)
            self._spin_l.setValue(obj.length_m)
            self._spin_h.setValue(obj.height_m)
            self._spin_armor.setValue(obj.wall_armor_mm)
            self._chk_destr.setChecked(bool(obj.destructible))
            self._snapshot = {
                "center_x_m": obj.center_x_m, "center_y_m": obj.center_y_m,
                "yaw_deg": obj.yaw_deg, "width_m": obj.width_m,
                "length_m": obj.length_m, "height_m": obj.height_m,
                "wall_armor_mm": obj.wall_armor_mm, "destructible": obj.destructible,
            }
        elif isinstance(obj, VegetationZone):
            self._type_lbl.setText(f"Лес: {obj.asset_id}")
            self._spin_x.setValue(obj.center_x_m)
            self._spin_y.setValue(obj.center_y_m)
            self._spin_w.setValue(obj.radius_m)
            self._spin_armor.setValue(obj.concealment_pct)
            self._snapshot = {
                "center_x_m": obj.center_x_m, "center_y_m": obj.center_y_m,
                "radius_m": obj.radius_m, "concealment_pct": obj.concealment_pct,
            }
        elif isinstance(obj, TacticalSpawn):
            self._type_lbl.setText(f"Спавн {obj.team}")
            self._spin_x.setValue(obj.x_m)
            self._spin_y.setValue(obj.y_m)
            self._spin_yaw.setValue(obj.yaw_deg)
            self._snapshot = {"x_m": obj.x_m, "y_m": obj.y_m, "yaw_deg": obj.yaw_deg}
        elif isinstance(obj, TacticalBase):
            self._type_lbl.setText(f"База {obj.team}")
            self._spin_x.setValue(obj.min_x_m)
            self._spin_y.setValue(obj.min_y_m)
            self._spin_w.setValue(obj.max_x_m)
            self._spin_l.setValue(obj.max_y_m)
            self._snapshot = {
                "min_x_m": obj.min_x_m, "min_y_m": obj.min_y_m,
                "max_x_m": obj.max_x_m, "max_y_m": obj.max_y_m,
            }
        elif isinstance(obj, TacticalSymbol):
            self._type_lbl.setText(f"Знак: {obj.symbol_id}")
            self._spin_x.setValue(obj.center_x_m)
            self._spin_y.setValue(obj.center_y_m)
            self._spin_w.setValue(obj.radius_m)
            self._spin_yaw.setValue(obj.yaw_deg)
            self._snapshot = {
                "center_x_m": obj.center_x_m, "center_y_m": obj.center_y_m,
                "radius_m": obj.radius_m, "yaw_deg": obj.yaw_deg,
            }

    def _set_enabled(self, enabled: bool) -> None:
        for w in (self._spin_x, self._spin_y, self._spin_yaw, self._spin_w,
                  self._spin_l, self._spin_h, self._spin_armor, self._chk_destr):
            w.setEnabled(enabled)

    # ---- Коммит изменений ----

    def _read_form(self, obj) -> dict:
        if isinstance(obj, ObstacleBox):
            return {
                "center_x_m": self._spin_x.value(), "center_y_m": self._spin_y.value(),
                "yaw_deg": self._spin_yaw.value(), "width_m": self._spin_w.value(),
                "length_m": self._spin_l.value(), "height_m": self._spin_h.value(),
                "wall_armor_mm": self._spin_armor.value(),
                "destructible": 1 if self._chk_destr.isChecked() else 0,
            }
        if isinstance(obj, VegetationZone):
            return {
                "center_x_m": self._spin_x.value(), "center_y_m": self._spin_y.value(),
                "radius_m": self._spin_w.value(),
                "concealment_pct": self._spin_armor.value(),
            }
        if isinstance(obj, TacticalSpawn):
            return {"x_m": self._spin_x.value(), "y_m": self._spin_y.value(),
                    "yaw_deg": self._spin_yaw.value()}
        if isinstance(obj, TacticalBase):
            return {"min_x_m": self._spin_x.value(), "min_y_m": self._spin_y.value(),
                    "max_x_m": self._spin_w.value(), "max_y_m": self._spin_l.value()}
        if isinstance(obj, TacticalSymbol):
            return {"center_x_m": self._spin_x.value(), "center_y_m": self._spin_y.value(),
                    "radius_m": self._spin_w.value(), "yaw_deg": self._spin_yaw.value()}
        return {}

    def _commit(self) -> None:
        obj = self._canvas.selection
        if obj is None or self._snapshot is None:
            return
        after = self._read_form(obj)
        before = dict(self._snapshot)
        if after == before:
            return
        for k, v in after.items():
            setattr(obj, k, v)
        cmd = MoveObjectCommand(obj, before, after)
        self._canvas.undo_stack.push_applied(cmd)
        self._snapshot = dict(after)
        self._canvas.mapModified.emit()
        self._canvas.update()

    def _on_spin_committed(self) -> None:
        if self._insp_updating:
            return
        self._commit()

    def _on_checkbox_committed(self, _state) -> None:
        if self._insp_updating:
            return
        self._commit()
