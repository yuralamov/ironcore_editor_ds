"""MainWindow: главное окно редактора."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from core.domain import (
    surface_fill_presets, sky_presets, texture_presets, map_presets,
)
from core.domain.layers_keys import ALL_LAYERS, LAYER_TITLES
from core.domain.map_model import IronCoreMap
from core.importers.sector import import_osm_sector
from core.pipeline.map_compiler import compile_map_bundle
from core.undo.commands import ReplaceBaseSurfaceCommand
from core import draft_io
from ui.canvas_2d import MapCanvas2D
from ui.inspector_panel import InspectorPanel
from ui.preview_panel import PreviewPanel
from ui.tools.palette import PrimitivePalette
from ui.widgets import SelectAllDoubleSpinBox


_IRONCORE_LOGO_SVG = b"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="steel" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#3A424A"/>
      <stop offset="100%" stop-color="#1E2328"/>
    </linearGradient>
    <linearGradient id="brass" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#D4A359"/>
      <stop offset="100%" stop-color="#8C6239"/>
    </linearGradient>
  </defs>
  <polygon points="128,12 228,54 214,174 128,244 42,174 28,54" fill="url(#steel)" stroke="url(#brass)" stroke-width="8"/>
  <path d="M52,155 Q95,130 128,150 T204,142" fill="none" stroke="#A57850" stroke-width="3" stroke-dasharray="6,4" opacity="0.75"/>
  <path d="M58,172 Q100,152 132,168 T198,162" fill="none" stroke="#A57850" stroke-width="2" opacity="0.55"/>
  <rect x="148" y="96" width="76" height="10" rx="2" fill="#EBE6D7"/>
  <rect x="216" y="93" width="12" height="16" rx="2" fill="url(#brass)"/>
  <path d="M74,114 L92,86 L144,86 L160,114 Z" fill="#EBE6D7"/>
  <rect x="64" y="114" width="114" height="16" rx="4" fill="url(#brass)"/>
  <text x="128" y="206" font-family="monospace, sans-serif" font-weight="bold" font-size="22" fill="#EBE6D7" text-anchor="middle" letter-spacing="2">IRONCORE</text>
</svg>
"""


def _make_logo_icon() -> QIcon:
    """Инлайн-SVG логотип → QIcon (без внешних файлов)."""
    try:
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtGui import QPixmap, QPainter
        renderer = QSvgRenderer(_IRONCORE_LOGO_SVG)
        pixmap = QPixmap(256, 256)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return QIcon(pixmap)
    except Exception:
        return QIcon()


def _scroll_wrap(widget, min_w=250, max_w=450, allow_horizontal=True) -> QScrollArea:
    sc = QScrollArea()
    sc.setWidget(widget)
    sc.setWidgetResizable(True)
    sc.setFrameShape(QScrollArea.NoFrame)
    if not allow_horizontal:
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sc.setMinimumWidth(min_w)
    sc.setMaximumWidth(max_w)
    return sc


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(_make_logo_icon())
        self.setWindowTitle("IronCore World & Vehicle Studio (DS)")
        self.resize(1380, 860)

        self.map_data = IronCoreMap(name="New_Sector")
        self.is_dirty = False
        self._draft_path: str = ""

        first_fill = surface_fill_presets.first_preset()
        if first_fill is not None and not self.map_data.base_bundle_key:
            self.map_data.base_bundle_key = first_fill.key
            self.map_data.base_surface_type = first_fill.surface_type

        first_sky = sky_presets.first_bundle()
        if first_sky is not None and not self.map_data.sky_asset:
            self.map_data.sky_asset = first_sky.folder_name

        self.canvas = MapCanvas2D(self.map_data)
        self.canvas.mapModified.connect(self._on_map_modified)
        self.canvas.toolChanged.connect(self._on_tool_changed)

        self._viewport_3d = None

        self._build_ui()
        self._build_menu_and_shortcuts()

        self.statusBar().showMessage(
            "Готов | Колесо: масштаб | Alt+ЛКМ: панорама | Ctrl+Z/Ctrl+Shift+Z: undo/redo"
        )

    # ---- UI ----

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        root.addWidget(_scroll_wrap(self._build_left_panel(), min_w=280, max_w=400))

        self._tabs = QTabWidget()
        self._tabs.addTab(self.canvas, "2D Тактический планшет")
        self._tabs.addTab(self._build_3d_tab(), "3D Поле боя (OpenGL)")
        self._tabs.currentChanged.connect(self._on_tab_changed)

        tabs_scroll = QScrollArea()
        tabs_scroll.setWidgetResizable(True)
        tabs_scroll.setWidget(self._tabs)
        root.addWidget(tabs_scroll, 1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.inspector = InspectorPanel(self.canvas)
        right_layout.addWidget(_scroll_wrap(self.inspector, min_w=260, max_w=400))

        self.preview = PreviewPanel(self.canvas)
        right_layout.addWidget(_scroll_wrap(self.preview, min_w=260, max_w=400))

        root.addWidget(right)

        if self._fill_combo.count() > 0:
            self.preview.show_fill_preset(self._fill_combo.currentData() or "")

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        v = QVBoxLayout(panel)

        # 1. Паспорт
        meta = QGroupBox("1. Паспорт локации [META]")
        mv = QVBoxLayout(meta)

        self._name_edit = QLineEdit(self.map_data.name)
        self._name_edit.textChanged.connect(self._on_name_changed)
        mv.addWidget(QLabel("Название карты:"))
        mv.addWidget(self._name_edit)

        row = QHBoxLayout()
        self._season_combo = QComboBox()
        for code in ("SUMMER", "AUTUMN", "WINTER", "SPRING"):
            self._season_combo.addItem(code, code)
        self._season_combo.currentIndexChanged.connect(
            lambda: self._set_meta("season", self._season_combo.currentData())
        )
        self._weather_combo = QComboBox()
        for code in ("CLEAR", "RAIN", "SNOW", "FOG"):
            self._weather_combo.addItem(code, code)
        self._weather_combo.currentIndexChanged.connect(
            lambda: self._set_meta("default_weather", self._weather_combo.currentData())
        )
        row.addWidget(self._season_combo)
        row.addWidget(self._weather_combo)
        mv.addWidget(QLabel("Сезон и погода:"))
        mv.addLayout(row)

        mv.addWidget(QLabel("Пресет карты:"))
        self._map_preset_combo = QComboBox()
        self._map_preset_combo.addItem("(не выбран)", "")
        for p in map_presets.list_presets():
            self._map_preset_combo.addItem(p.display_name, p.key)
        self._map_preset_combo.currentIndexChanged.connect(self._on_map_preset_changed)
        mv.addWidget(self._map_preset_combo)

        mv.addWidget(QLabel("Небо:"))
        self._sky_combo = QComboBox()
        for b in sky_presets.list_bundles():
            self._sky_combo.addItem(b.display_name, b.folder_name)
        self._sky_combo.currentIndexChanged.connect(self._on_sky_changed)
        mv.addWidget(self._sky_combo)

        v.addWidget(meta)

        # 2. Слои
        layers = QGroupBox("2. Слои карты")
        lv = QVBoxLayout(layers)
        for key in ALL_LAYERS:
            cb = QCheckBox(LAYER_TITLES[key])
            cb.setChecked(self.canvas.visible_layers[key])
            cb.toggled.connect(lambda checked, k=key: self._toggle_layer(k, checked))
            lv.addWidget(cb)
        v.addWidget(layers)

        # 3. Инструменты и палитра
        tools = QGroupBox("3. Инструменты и палитра")
        tv = QVBoxLayout(tools)

        # 3.1 Поверхность
        tv.addWidget(QLabel("3.1 Поверхность (заливка всей карты):"))
        self._fill_combo = QComboBox()
        for p in surface_fill_presets.list_presets():
            self._fill_combo.addItem(p.display_name, p.key)
        self._fill_combo.currentIndexChanged.connect(self._on_fill_combo_changed)
        tv.addWidget(self._fill_combo)

        self._fill_btn = QPushButton("Залить всю карту")
        self._fill_btn.setStyleSheet(
            "background-color: #B22222; color: white; font-weight: bold; padding: 6px;"
        )
        self._fill_btn.clicked.connect(self._on_fill_surface)
        tv.addWidget(self._fill_btn)

        from PySide6.QtWidgets import QFrame as _QFrame
        sep = _QFrame()
        sep.setFrameShape(_QFrame.HLine)
        sep.setFrameShadow(_QFrame.Sunken)
        tv.addWidget(sep)

        # 3.2 Активный инструмент
        tv.addWidget(QLabel("3.2 Активный инструмент:"))
        self._tool_combo = QComboBox()
        for key, label in (
            ("select", "Выделение / Перемещение"),
            ("height_brush", "Кисть рельефа"),
            ("texture_brush", "Кисть текстуры"),
            ("surface_rect", "Зона грунта (прямоугольник)"),
            ("surface_line", "Дорога (линия)"),
            ("vegetation_circle", "Лесной массив (круг)"),
            ("obstacle_place", "Здание / укрытие"),
            ("symbol_place", "Тактический знак"),
        ):
            self._tool_combo.addItem(label, key)
        self._tool_combo.currentIndexChanged.connect(self._on_tool_combo_changed)
        tv.addWidget(self._tool_combo)

        palette = PrimitivePalette.default()

        # --- Контекстные группы ---
        self._group_height = QWidget()
        hg = QVBoxLayout(self._group_height)
        hg.setContentsMargins(0, 0, 0, 0)
        hg.addWidget(QLabel("Режим кисти:"))
        self._brush_mode_combo = QComboBox()
        for item in palette.brush_modes:
            self._brush_mode_combo.addItem(item.label, item.data)
        self._brush_mode_combo.currentIndexChanged.connect(self._on_brush_mode_changed)
        hg.addWidget(self._brush_mode_combo)
        hg.addWidget(QLabel("Радиус кисти:"))
        self._brush_radius = SelectAllDoubleSpinBox()
        self._brush_radius.setRange(15.0, 500.0)
        self._brush_radius.setValue(100.0)
        self._brush_radius.setSuffix(" м")
        self._brush_radius.valueChanged.connect(
            lambda v: setattr(self.canvas, "brush_radius_m", v)
        )
        hg.addWidget(self._brush_radius)
        hg.addWidget(QLabel("Сила кисти:"))
        self._brush_strength = SelectAllDoubleSpinBox()
        self._brush_strength.setRange(10.0, 300.0)
        self._brush_strength.setValue(90.0)
        self._brush_strength.setSuffix(" м/сек")
        self._brush_strength.valueChanged.connect(
            lambda v: setattr(self.canvas, "brush_strength_per_sec", v)
        )
        hg.addWidget(self._brush_strength)
        tv.addWidget(self._group_height)

        self._group_surface = QWidget()
        sg = QVBoxLayout(self._group_surface)
        sg.setContentsMargins(0, 0, 0, 0)
        sg.addWidget(QLabel("Материал поверхности:"))
        self._surface_combo = QComboBox()
        for item in palette.surfaces:
            self._surface_combo.addItem(item.label, item.data)
        self._surface_combo.currentIndexChanged.connect(self._on_surface_changed)
        sg.addWidget(self._surface_combo)
        sg.addWidget(QLabel("Комплект:"))
        self._bundle_combo = QComboBox()
        self._bundle_combo.currentIndexChanged.connect(self._on_bundle_changed)
        sg.addWidget(self._bundle_combo)
        tv.addWidget(self._group_surface)

        self._group_veg = QWidget()
        vg = QVBoxLayout(self._group_veg)
        vg.setContentsMargins(0, 0, 0, 0)
        vg.addWidget(QLabel("Лесной биом:"))
        self._veg_combo = QComboBox()
        for item in palette.vegetation:
            self._veg_combo.addItem(item.label, item.data)
        self._veg_combo.currentIndexChanged.connect(
            lambda: setattr(self.canvas, "active_veg_asset", self._veg_combo.currentData())
        )
        vg.addWidget(self._veg_combo)
        tv.addWidget(self._group_veg)

        self._group_obstacle = QWidget()
        og = QVBoxLayout(self._group_obstacle)
        og.setContentsMargins(0, 0, 0, 0)
        og.addWidget(QLabel("Укрытие (Blender GLB):"))
        self._obstacle_combo = QComboBox()
        for item in palette.obstacles:
            self._obstacle_combo.addItem(item.label, item.data)
        self._obstacle_combo.currentIndexChanged.connect(
            lambda: setattr(self.canvas, "active_obstacle_asset", self._obstacle_combo.currentData())
        )
        og.addWidget(self._obstacle_combo)
        tv.addWidget(self._group_obstacle)

        self._group_symbol = QWidget()
        yg = QVBoxLayout(self._group_symbol)
        yg.setContentsMargins(0, 0, 0, 0)
        yg.addWidget(QLabel("Тактический знак:"))
        self._sym_combo = QComboBox()
        for item in palette.symbols:
            self._sym_combo.addItem(item.label, item.data)
        self._sym_combo.currentIndexChanged.connect(
            lambda: setattr(self.canvas, "active_symbol_id", self._sym_combo.currentData())
        )
        yg.addWidget(self._sym_combo)
        tv.addWidget(self._group_symbol)

        idx = self._surface_combo.findData(1)
        if idx >= 0:
            self._surface_combo.setCurrentIndex(idx)
            self.canvas.active_surface_type = 1
        self._refresh_bundle_combo()
        self._update_context_groups("select")

        v.addWidget(tools)

        # 4. Действия
        for label, style, handler in (
            ("Импорт из OSM", "#2B5B84", self._import_osm),
            ("Зимний клон", "#3B7A9E", self._make_winter_clone),
            ("Открыть карту", "#4A5568", self._open_map),
            ("Экспорт в IronCore", "#2E6E34", self._export_map),
        ):
            btn = QPushButton(label)
            btn.setStyleSheet(
                f"background-color: {style}; color: white; font-weight: bold; padding: 8px;"
            )
            btn.clicked.connect(handler)
            v.addWidget(btn)

        v.addStretch()
        return panel

    def _build_3d_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Вид:"))
        self._view_mode_combo = QComboBox()
        self._view_mode_combo.addItem("Общий вид", "orbit")
        self._view_mode_combo.addItem("Вид из люка", "commander")
        self._view_mode_combo.addItem("Вид через прицел", "gunner")
        self._view_mode_combo.currentIndexChanged.connect(self._on_view_mode_changed)
        bar.addWidget(self._view_mode_combo)
        bar.addStretch()
        bar.addWidget(QLabel("WASD: движение  |  Стрелки: поворот"))
        layout.addLayout(bar)

        self._viewport_placeholder = QLabel(
            "3D-вьюпорт инициализируется при переключении на вкладку."
        )
        self._viewport_placeholder.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._viewport_placeholder, 1)
        return tab

    def _ensure_3d_viewport(self) -> None:
        if self._viewport_3d is not None:
            return
        try:
            from ui.viewport.gl.viewport import MapViewport3D
            self._viewport_3d = MapViewport3D(self.map_data)
            layout = self._tabs.widget(1).layout()
            layout.replaceWidget(self._viewport_placeholder, self._viewport_3d)
            self._viewport_placeholder.deleteLater()
            self._viewport_3d.set_active_sky(self.map_data.sky_asset)
            self._sync_3d_from_default_bundle()
            if hasattr(self, "_view_mode_combo"):
                self._viewport_3d.set_view_mode(self._view_mode_combo.currentData())
        except Exception as e:
            self._viewport_placeholder.setText(f"3D недоступно: {e}")

    def _build_menu_and_shortcuts(self) -> None:
        menubar = self.menuBar()
        m_file = menubar.addMenu("Файл")

        a_open = QAction("Открыть карту", self)
        a_open.setShortcut(QKeySequence.Open)
        a_open.triggered.connect(self._open_map)
        m_file.addAction(a_open)

        a_open_draft = QAction("Открыть черновик…", self)
        a_open_draft.setShortcut(QKeySequence("Ctrl+Shift+O"))
        a_open_draft.triggered.connect(self._open_draft)
        m_file.addAction(a_open_draft)

        m_file.addSeparator()

        a_save_draft = QAction("Сохранить черновик", self)
        a_save_draft.setShortcut(QKeySequence("Ctrl+D"))
        a_save_draft.triggered.connect(self._save_draft)
        m_file.addAction(a_save_draft)

        a_save_draft_as = QAction("Сохранить черновик как…", self)
        a_save_draft_as.setShortcut(QKeySequence("Ctrl+Shift+D"))
        a_save_draft_as.triggered.connect(self._save_draft_as)
        m_file.addAction(a_save_draft_as)

        m_file.addSeparator()

        a_export = QAction("Экспорт в IronCore", self)
        a_export.setShortcut(QKeySequence.Save)
        a_export.triggered.connect(self._export_map)
        m_file.addAction(a_export)

        m_file.addSeparator()

        a_quit = QAction("Выход", self)
        a_quit.setShortcut(QKeySequence.Quit)
        a_quit.triggered.connect(self.close)
        m_file.addAction(a_quit)

        m_edit = menubar.addMenu("Правка")
        a_undo = QAction("Отменить", self)
        a_undo.setShortcut(QKeySequence.Undo)
        a_undo.triggered.connect(self.canvas.undo)
        m_edit.addAction(a_undo)
        a_redo = QAction("Повторить", self)
        a_redo.setShortcut(QKeySequence.Redo)
        a_redo.triggered.connect(self.canvas.redo)
        m_edit.addAction(a_redo)

    # ---- Обработчики ----

    def _toggle_layer(self, key: str, checked: bool) -> None:
        self.canvas.visible_layers[key] = checked
        self.canvas.update()

    def _set_meta(self, attr: str, value: str) -> None:
        setattr(self.map_data, attr, value)
        self._on_map_modified()

    def _on_name_changed(self, text: str) -> None:
        self.map_data.name = text
        self._on_map_modified()

    def _on_map_preset_changed(self) -> None:
        key = self._map_preset_combo.currentData()
        if not key:
            return
        preset = map_presets.get_preset(key)
        if preset is None:
            return
        map_presets.apply_preset(self.map_data, preset)
        idx = self._season_combo.findData(self.map_data.season)
        if idx >= 0:
            self._season_combo.blockSignals(True)
            self._season_combo.setCurrentIndex(idx)
            self._season_combo.blockSignals(False)
        idx = self._weather_combo.findData(self.map_data.default_weather)
        if idx >= 0:
            self._weather_combo.blockSignals(True)
            self._weather_combo.setCurrentIndex(idx)
            self._weather_combo.blockSignals(False)
        idx = self._sky_combo.findData(self.map_data.sky_asset)
        if idx >= 0:
            self._sky_combo.blockSignals(True)
            self._sky_combo.setCurrentIndex(idx)
            self._sky_combo.blockSignals(False)
        self._on_map_modified()
        if self._viewport_3d is not None:
            self._viewport_3d.set_active_sky(self.map_data.sky_asset)

    def _on_sky_changed(self) -> None:
        key = self._sky_combo.currentData() or ""
        self.map_data.sky_asset = key
        self._on_map_modified()
        if self._viewport_3d is not None:
            self._viewport_3d.set_active_sky(key)

    def _on_view_mode_changed(self) -> None:
        if self._viewport_3d is not None and hasattr(self, "_view_mode_combo"):
            self._viewport_3d.set_view_mode(self._view_mode_combo.currentData())

    def _on_tool_combo_changed(self) -> None:
        key = self._tool_combo.currentData()
        if key:
            self.canvas.set_tool(key)

    def _on_tool_changed(self, key: str) -> None:
        self._update_context_groups(key)
        if hasattr(self, "preview"):
            self.preview.update_from_tool()
        idx = self._tool_combo.findData(key)
        if idx >= 0 and self._tool_combo.currentIndex() != idx:
            self._tool_combo.blockSignals(True)
            self._tool_combo.setCurrentIndex(idx)
            self._tool_combo.blockSignals(False)

    def _update_context_groups(self, tool_key: str) -> None:
        self._group_height.setVisible(tool_key == "height_brush")
        self._group_surface.setVisible(tool_key in ("texture_brush", "surface_rect", "surface_line"))
        self._group_veg.setVisible(tool_key == "vegetation_circle")
        self._group_obstacle.setVisible(tool_key == "obstacle_place")
        self._group_symbol.setVisible(tool_key == "symbol_place")

    def _on_brush_mode_changed(self) -> None:
        self.canvas.brush_mode = self._brush_mode_combo.currentData()
        if hasattr(self, "preview"):
            self.preview.update_from_tool()

    def _on_surface_changed(self) -> None:
        self.canvas.active_surface_type = self._surface_combo.currentData()
        self._refresh_bundle_combo()

    def _on_bundle_changed(self) -> None:
        key = self._bundle_combo.currentData()
        self.canvas.active_bundle_key = key or ""
        if hasattr(self, "preview"):
            self.preview.update_from_tool()

    def _refresh_bundle_combo(self) -> None:
        surf = self.canvas.active_surface_type
        bundles = texture_presets.list_bundles(surf)
        self._bundle_combo.blockSignals(True)
        self._bundle_combo.clear()
        for b in bundles:
            self._bundle_combo.addItem(b.display_name, b.folder_name)
        self._bundle_combo.blockSignals(False)
        if bundles:
            self._bundle_combo.setEnabled(True)
            self._bundle_combo.setCurrentIndex(0)
            self.canvas.active_bundle_key = bundles[0].folder_name
        else:
            self._bundle_combo.setEnabled(False)
            self.canvas.active_bundle_key = ""
        if hasattr(self, "preview"):
            self.preview.update_from_tool()

    def _on_fill_surface(self) -> None:
        key = self._fill_combo.currentData()
        preset = surface_fill_presets.get_preset(key)
        if preset is None:
            QMessageBox.information(self, "Заливка поверхности", "Нет доступных пресетов.")
            return

        total = len(self.map_data.surfaces) + (
            0 if self.map_data.base_surface_type == 1 else 1
        )
        if total > 0:
            reply = QMessageBox.question(
                self, "Заливка поверхности",
                f"Будет заменено: {total} эл. Продолжить?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        cmd = ReplaceBaseSurfaceCommand(self.map_data, preset.surface_type, preset.key)
        self.canvas.undo_stack.push(cmd)
        self.canvas.mapModified.emit()
        if self._viewport_3d is not None:
            self._viewport_3d.set_active_texture(preset.surface_type, preset.key)
            self._viewport_3d.mark_dirty()
        self.canvas.update()

    def _on_fill_combo_changed(self) -> None:
        if hasattr(self, "preview"):
            self.preview.show_fill_preset(self._fill_combo.currentData() or "")

    def _on_map_modified(self) -> None:
        self.is_dirty = True
        if not self.windowTitle().endswith(" *"):
            self.setWindowTitle(self.windowTitle() + " *")
        if self._viewport_3d is not None:
            self._viewport_3d.mark_dirty()

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 1:
            self._ensure_3d_viewport()
            if self._viewport_3d is not None:
                self._viewport_3d.mark_dirty()

    # ---- Черновик ----

    def _collect_ui_state(self) -> dict:
        return {
            "active_tool": self.canvas.active_tool,
            "brush_mode": self.canvas.brush_mode,
            "brush_radius_m": self.canvas.brush_radius_m,
            "brush_strength_per_sec": self.canvas.brush_strength_per_sec,
            "active_surface_type": self.canvas.active_surface_type,
            "active_bundle_key": self.canvas.active_bundle_key,
            "active_obstacle_asset": self.canvas.active_obstacle_asset,
            "active_veg_asset": self.canvas.active_veg_asset,
            "active_symbol_id": self.canvas.active_symbol_id,
            "visible_layers": dict(self.canvas.visible_layers),
            "fill_preset_key": self._fill_combo.currentData() if hasattr(self, "_fill_combo") else "",
            "selection": self._collect_selection(),
        }

    def _collect_selection(self):
        sel = self.canvas.selection
        if sel is None:
            return None
        for attr in ("obstacles", "vegetation", "surfaces", "spawns",
                     "bases", "capture_points", "tactical_symbols"):
            coll = getattr(self.map_data, attr, None)
            if coll is not None:
                try:
                    return {"collection": attr, "index": coll.index(sel)}
                except ValueError:
                    continue
        return None

    def _apply_ui_state(self, state: dict) -> None:
        if not state:
            return
        idx = self._season_combo.findData(self.map_data.season)
        if idx >= 0:
            self._season_combo.blockSignals(True)
            self._season_combo.setCurrentIndex(idx)
            self._season_combo.blockSignals(False)
        idx = self._weather_combo.findData(self.map_data.default_weather)
        if idx >= 0:
            self._weather_combo.blockSignals(True)
            self._weather_combo.setCurrentIndex(idx)
            self._weather_combo.blockSignals(False)
        if hasattr(self, "_sky_combo"):
            idx = self._sky_combo.findData(self.map_data.sky_asset)
            if idx >= 0:
                self._sky_combo.blockSignals(True)
                self._sky_combo.setCurrentIndex(idx)
                self._sky_combo.blockSignals(False)
        if hasattr(self, "_map_preset_combo"):
            self._map_preset_combo.blockSignals(True)
            self._map_preset_combo.setCurrentIndex(0)
            self._map_preset_combo.blockSignals(False)

        if "brush_mode" in state:
            self.canvas.brush_mode = state["brush_mode"]
        if "brush_radius_m" in state:
            self.canvas.brush_radius_m = state["brush_radius_m"]
            self._brush_radius.blockSignals(True)
            self._brush_radius.setValue(state["brush_radius_m"])
            self._brush_radius.blockSignals(False)
        if "brush_strength_per_sec" in state:
            self.canvas.brush_strength_per_sec = state["brush_strength_per_sec"]
            self._brush_strength.blockSignals(True)
            self._brush_strength.setValue(state["brush_strength_per_sec"])
            self._brush_strength.blockSignals(False)

        if "active_surface_type" in state:
            self.canvas.active_surface_type = state["active_surface_type"]
            idx = self._surface_combo.findData(state["active_surface_type"])
            if idx >= 0:
                self._surface_combo.blockSignals(True)
                self._surface_combo.setCurrentIndex(idx)
                self._surface_combo.blockSignals(False)
            self._refresh_bundle_combo()
        if "active_bundle_key" in state and state["active_bundle_key"]:
            idx = self._bundle_combo.findData(state["active_bundle_key"])
            if idx >= 0:
                self._bundle_combo.blockSignals(True)
                self._bundle_combo.setCurrentIndex(idx)
                self._bundle_combo.blockSignals(False)
            self.canvas.active_bundle_key = state["active_bundle_key"]

        for attr_name, combo_name in (
            ("active_obstacle_asset", "_obstacle_combo"),
            ("active_veg_asset", "_veg_combo"),
            ("active_symbol_id", "_sym_combo"),
        ):
            if attr_name in state:
                setattr(self.canvas, attr_name, state[attr_name])
                combo = getattr(self, combo_name, None)
                if combo is not None:
                    idx = combo.findData(state[attr_name])
                    if idx >= 0:
                        combo.blockSignals(True)
                        combo.setCurrentIndex(idx)
                        combo.blockSignals(False)

        if "visible_layers" in state:
            self.canvas.visible_layers.update(state["visible_layers"])
            self.canvas.update()

        if "fill_preset_key" in state and hasattr(self, "_fill_combo"):
            idx = self._fill_combo.findData(state["fill_preset_key"])
            if idx >= 0:
                self._fill_combo.blockSignals(True)
                self._fill_combo.setCurrentIndex(idx)
                self._fill_combo.blockSignals(False)

        if "active_tool" in state:
            self.canvas.set_tool(state["active_tool"])
            self._update_context_groups(state["active_tool"])

        sel = state.get("selection")
        if sel:
            coll_name = sel.get("collection")
            idx = sel.get("index")
            if coll_name and idx is not None:
                coll = getattr(self.map_data, coll_name, None)
                if coll and 0 <= idx < len(coll):
                    self.canvas.set_selection(coll[idx])

        if hasattr(self, "preview"):
            self.preview.update_from_tool()

    def _save_draft(self) -> None:
        if self._draft_path:
            try:
                draft_io.save_draft(self._draft_path, self.map_data, self._collect_ui_state())
                self.is_dirty = False
                self.setWindowTitle("IronCore World & Vehicle Studio (DS)")
                self.statusBar().showMessage(f"Черновик сохранён: {self._draft_path}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка сохранения черновика", str(e))
            return
        self._save_draft_as()

    def _save_draft_as(self) -> None:
        default = f"./data/drafts/{self.map_data.name}.icdraft"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить черновик", default, "IronCore Draft (*.icdraft)"
        )
        if not path:
            return
        if not path.endswith(".icdraft"):
            path += ".icdraft"
        try:
            draft_io.save_draft(path, self.map_data, self._collect_ui_state())
            self._draft_path = path
            self.is_dirty = False
            self.setWindowTitle("IronCore World & Vehicle Studio (DS)")
            self.statusBar().showMessage(f"Черновик сохранён: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка сохранения черновика", str(e))

    def _open_draft(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть черновик", "./data/drafts", "IronCore Draft (*.icdraft)"
        )
        if not path:
            return
        try:
            map_obj, ui_state = draft_io.load_draft(path)
            self._set_map(map_obj, skip_sync=True)
            self._apply_ui_state(ui_state)
            self._draft_path = path
            self.canvas.undo_stack.clear()
            self.statusBar().showMessage(f"Черновик загружен: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка загрузки черновика", str(e))

    # ---- Карта ----

    def _set_map(self, new_map: IronCoreMap, skip_sync: bool = False) -> None:
        self.map_data = new_map
        self.canvas.map_data = new_map
        if self._viewport_3d is not None:
            self._viewport_3d.set_map(new_map)
        self._name_edit.setText(new_map.name)

        idx_s = self._season_combo.findData(new_map.season)
        if idx_s >= 0:
            self._season_combo.blockSignals(True)
            self._season_combo.setCurrentIndex(idx_s)
            self._season_combo.blockSignals(False)
        idx_w = self._weather_combo.findData(new_map.default_weather)
        if idx_w >= 0:
            self._weather_combo.blockSignals(True)
            self._weather_combo.setCurrentIndex(idx_w)
            self._weather_combo.blockSignals(False)
        if hasattr(self, "_sky_combo"):
            idx_sky = self._sky_combo.findData(new_map.sky_asset)
            if idx_sky >= 0:
                self._sky_combo.blockSignals(True)
                self._sky_combo.setCurrentIndex(idx_sky)
                self._sky_combo.blockSignals(False)
            elif self._sky_combo.count() > 0:
                self._sky_combo.setCurrentIndex(0)

        self.canvas.set_selection(None)
        self.canvas.update()
        self.is_dirty = False
        self.setWindowTitle("IronCore World & Vehicle Studio (DS)")
        if hasattr(self, "preview"):
            self.preview.update_from_tool()
        if not skip_sync and self._viewport_3d is not None:
            self._sync_3d_from_default_bundle()

    def _sync_3d_from_default_bundle(self) -> None:
        if self._viewport_3d is None:
            return
        base_type = self.map_data.base_surface_type
        key = self.map_data.base_bundle_key
        if not key:
            self._viewport_3d.set_active_texture(base_type, "")
            return
        fill = surface_fill_presets.get_preset(key)
        if fill:
            self._viewport_3d.set_active_texture(fill.surface_type, key)
            return
        for st in range(1, 10):
            if texture_presets.get_bundle(st, key):
                self._viewport_3d.set_active_texture(st, key)
                return
        self._viewport_3d.set_active_texture(base_type, "")

    def _import_osm(self) -> None:
        text, ok = QInputDialog.getText(
            self, "Импорт из OSM", "Широта, долгота (lat, lon):",
            text="54.865, 24.065",
        )
        if not ok or not text.strip():
            return
        try:
            parts = [float(x.strip()) for x in text.split(",")]
            if len(parts) != 2:
                raise ValueError("Нужно 2 числа через запятую")
            lat, lon = parts
            name, ok_n = QInputDialog.getText(
                self, "Имя сектора", "Без реальных топонимов:", text="River_Salient"
            )
            if not ok_n or not name.strip():
                return

            from PySide6.QtWidgets import QApplication, QProgressDialog
            progress = QProgressDialog("Подготовка...", None, 0, 100, self)
            progress.setWindowTitle("Импорт из OSM")
            progress.setWindowModality(Qt.WindowModal)
            progress.setMinimumDuration(0)
            progress.setAutoClose(False)
            progress.setAutoReset(False)
            progress.setCancelButton(None)
            progress.setValue(0)
            progress.show()
            QApplication.processEvents()

            def _cb(msg: str, pct: int) -> None:
                progress.setLabelText(msg)
                progress.setValue(pct)
                QApplication.processEvents()

            try:
                new_map = import_osm_sector(
                    lat, lon, name.strip(), half_size_m=1000,
                    progress_cb=_cb,
                )
            except Exception as e:
                progress.close()
                QMessageBox.critical(self, "Ошибка OSM", str(e))
                return

            progress.close()
            self._set_map(new_map)
            self.canvas.undo_stack.clear()
            QMessageBox.information(
                self, "Готово",
                f"Загружено: {len(new_map.surfaces)} зон, "
                f"{len(new_map.obstacles)} укрытий, {len(new_map.vegetation)} лесов",
            )
        except Exception as e:
            QMessageBox.critical(self, "Ошибка OSM", str(e))

    def _make_winter_clone(self) -> None:
        clone = self.map_data.create_winter_frozen_clone()
        self._set_map(clone)
        self.canvas.undo_stack.clear()
        QMessageBox.information(self, "Готово", f"Зимний клон '{clone.name}' создан.")

    def _open_map(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть карту", "./data/maps", "IronCore Map (*.icmap)"
        )
        if not path:
            return
        try:
            self._set_map(IronCoreMap.load_icmap(path))
            self.canvas.undo_stack.clear()
            self.statusBar().showMessage(f"Загружено: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def _export_map(self) -> None:
        name, ok = QInputDialog.getText(
            self, "Экспорт Map Bundle", "Имя пакета:", text=self.map_data.name
        )
        if not ok or not name.strip():
            return
        self.map_data.name = name.strip()
        try:
            out = compile_map_bundle(self.map_data, base_dir="./data/maps")
            self.is_dirty = False
            self.setWindowTitle("IronCore World & Vehicle Studio (DS)")
            QMessageBox.information(self, "Готово", f"Экспортировано в:\n{out}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", str(e))

    def closeEvent(self, event):
        if self._viewport_3d is not None:
            self._viewport_3d.shutdown()
        if not self.is_dirty:
            event.accept()
            return
        reply = QMessageBox.question(
            self, "Несохранённые изменения",
            "Есть несохранённые изменения. Сохранить черновик?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if reply == QMessageBox.Save:
            self._save_draft()
            event.accept()
        elif reply == QMessageBox.Discard:
            event.accept()
        else:
            event.ignore()
