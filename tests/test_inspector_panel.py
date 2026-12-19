"""InspectorPanel: заполнение, коммит, undo."""
import pytest

from core.domain.layers import ObstacleBox, VegetationZone
from core.domain.map_model import IronCoreMap
from core.domain.tactical import TacticalSpawn
from ui.canvas_2d import MapCanvas2D
from ui.inspector_panel import InspectorPanel


@pytest.fixture
def ctx():
    m = IronCoreMap(name="Insp", half_width_m=500, half_height_m=500, height_step_m=25)
    c = MapCanvas2D(m)
    panel = InspectorPanel(c)
    return m, c, panel


def test_inspector_disabled_when_no_selection(ctx):
    m, c, panel = ctx
    assert not panel._spin_x.isEnabled()
    assert "Не выбран" in panel._type_lbl.text()


def test_inspector_populates_obstacle(ctx):
    m, c, panel = ctx
    obs = ObstacleBox("brick_house", 100.0, 50.0, 14, 22, 8, 45.0, 180, 1)
    m.obstacles.append(obs)
    c.set_selection(obs)
    assert "brick_house" in panel._type_lbl.text()
    assert panel._spin_x.value() == 100.0
    assert panel._spin_yaw.value() == 45.0
    assert panel._spin_w.isEnabled()


def test_inspector_commit_spin_creates_undo(ctx):
    m, c, panel = ctx
    obs = ObstacleBox("brick_house", 100.0, 50.0, 14, 22, 8, 45.0, 180, 1)
    m.obstacles.append(obs)
    c.set_selection(obs)

    panel._spin_x.setValue(200.0)
    panel._on_spin_committed()

    assert obs.center_x_m == 200.0
    assert len(c.undo_stack) == 1
    c.undo()
    assert obs.center_x_m == 100.0


def test_inspector_no_change_no_undo(ctx):
    m, c, panel = ctx
    obs = ObstacleBox("brick_house", 100.0, 50.0, 14, 22, 8, 45.0, 180, 1)
    m.obstacles.append(obs)
    c.set_selection(obs)
    panel._on_spin_committed()
    assert len(c.undo_stack) == 0


def test_inspector_populates_vegetation(ctx):
    m, c, panel = ctx
    v = VegetationZone("pine_forest", 0.0, 0.0, 80.0, 50, 0.8)
    m.vegetation.append(v)
    c.set_selection(v)
    assert "pine_forest" in panel._type_lbl.text()
    assert panel._spin_w.value() == 80.0
    assert panel._spin_armor.value() == 50


def test_inspector_populates_spawn(ctx):
    m, c, panel = ctx
    sp = TacticalSpawn("ALPHA", -100.0, 50.0, 90.0)
    c.set_selection(sp)
    assert "ALPHA" in panel._type_lbl.text()
    assert panel._spin_x.value() == -100.0


def test_inspector_checkbox_commits_immediately(ctx):
    m, c, panel = ctx
    obs = ObstacleBox("brick_house", 0.0, 0.0, 14, 22, 8, 0.0, 180, 1)
    m.obstacles.append(obs)
    c.set_selection(obs)
    panel._chk_destr.setChecked(False)
    assert obs.destructible == 0
    assert len(c.undo_stack) == 1


def test_inspector_refresh_after_undo(ctx):
    m, c, panel = ctx
    obs = ObstacleBox("brick_house", 100.0, 50.0, 14, 22, 8, 0.0, 180, 1)
    m.obstacles.append(obs)
    c.set_selection(obs)
    panel._spin_x.setValue(200.0)
    panel._on_spin_committed()
    c.undo()
    assert panel._spin_x.value() == 100.0
