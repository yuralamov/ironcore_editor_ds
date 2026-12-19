"""ReplaceBaseSurfaceCommand: смена базы + очистка surfaces, undo."""
from core.domain.layers import SurfaceZone
from core.domain.map_model import IronCoreMap
from core.undo.commands import ReplaceBaseSurfaceCommand


def test_apply_clears_surfaces_and_sets_base():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    m.surfaces = [SurfaceZone(2, -100, -100, 100, 100)]
    m.base_surface_type = 1
    m.base_bundle_key = "old_bundle"

    cmd = ReplaceBaseSurfaceCommand(m, 3, "new_bundle")
    cmd.apply()

    assert m.base_surface_type == 3
    assert m.base_bundle_key == "new_bundle"
    assert m.surfaces == []


def test_revert_restores():
    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    m.surfaces = [SurfaceZone(2, -100, -100, 100, 100)]
    m.base_surface_type = 1
    m.base_bundle_key = "old"

    cmd = ReplaceBaseSurfaceCommand(m, 3, "new")
    cmd.apply()
    cmd.revert()

    assert m.base_surface_type == 1
    assert m.base_bundle_key == "old"
    assert len(m.surfaces) == 1
    assert m.surfaces[0].surface_type == 2


def test_via_undo_stack():
    from core.undo.stack import UndoStack

    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    m.surfaces = [SurfaceZone(2, -100, -100, 100, 100)]
    m.base_surface_type = 1
    m.base_bundle_key = "old"

    stack = UndoStack()
    stack.push(ReplaceBaseSurfaceCommand(m, 3, "new"))
    assert m.base_surface_type == 3

    stack.undo()
    assert m.base_surface_type == 1
    assert len(m.surfaces) == 1

    stack.redo()
    assert m.base_surface_type == 3
    assert m.surfaces == []
