"""MainWindow: конструктор, переключение вкладок, propagate map."""
import pytest

from core.domain.map_model import IronCoreMap
from ui.main_window import MainWindow


@pytest.fixture
def win():
    return MainWindow()


def test_main_window_creates(win):
    assert win.windowTitle().startswith("IronCore World")
    assert win.canvas is not None
    assert win.inspector is not None
    assert win.preview is not None


def test_main_window_has_two_tabs(win):
    assert win._tabs.count() == 2
    assert "2D" in win._tabs.tabText(0)
    assert "3D" in win._tabs.tabText(1)


def test_main_window_tool_combo_has_all(win):
    keys = {win._tool_combo.itemData(i) for i in range(win._tool_combo.count())}
    assert {"select", "height_brush", "surface_line", "obstacle_place", "symbol_place"} <= keys


def test_main_window_layers_checkboxes(win):
    from core.domain.layers_keys import ALL_LAYERS
    for key in ALL_LAYERS:
        assert key in win.canvas.visible_layers


def test_main_window_set_map_propagates(win):
    new_map = IronCoreMap(name="Loaded", half_width_m=300, half_height_m=300)
    win._set_map(new_map)
    assert win.map_data is new_map
    assert win.canvas.map_data is new_map
    assert win._name_edit.text() == "Loaded"


def test_main_window_name_edit_marks_dirty(win):
    win._name_edit.setText("Renamed")
    assert win.is_dirty is True
    assert win.windowTitle().endswith(" *")


def test_main_window_season_change_updates_map(win):
    idx = win._season_combo.findData("WINTER")
    assert idx >= 0
    win._season_combo.setCurrentIndex(idx)
    assert win.map_data.season == "WINTER"


def test_main_window_tab_switch_no_crash(win):
    win._tabs.setCurrentIndex(1)
    assert win._tabs.currentIndex() == 1


def test_main_does_not_force_offscreen():
    import importlib
    import os
    import sys

    saved = os.environ.pop("QT_QPA_PLATFORM", None)
    try:
        if "core.render.qt_context" in sys.modules:
            importlib.reload(sys.modules["core.render.qt_context"])
        assert "QT_QPA_PLATFORM" not in os.environ
    finally:
        if saved is not None:
            os.environ["QT_QPA_PLATFORM"] = saved
