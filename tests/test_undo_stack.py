"""UndoStack: push/push_applied/undo/redo, лимит, очистка redo при push."""
import pytest

from core.domain.layers import ObstacleBox
from core.domain.map_model import IronCoreMap
from core.undo.commands import AddObjectCommand, RemoveObjectCommand
from core.undo.stack import UndoStack


def test_push_apply_and_undo():
    m = IronCoreMap()
    stack = UndoStack()
    obs = ObstacleBox("x", 0, 0, 10, 10, 5)
    stack.push(AddObjectCommand(m, "obstacles", obs))
    assert len(m.obstacles) == 1
    assert stack.can_undo is True
    assert stack.can_redo is False
    stack.undo()
    assert len(m.obstacles) == 0
    assert stack.can_undo is False
    assert stack.can_redo is True


def test_redo_after_undo():
    m = IronCoreMap()
    stack = UndoStack()
    obs = ObstacleBox("x", 0, 0, 10, 10, 5)
    stack.push(AddObjectCommand(m, "obstacles", obs))
    stack.undo()
    stack.redo()
    assert len(m.obstacles) == 1
    assert stack.can_redo is False


def test_push_after_undo_clears_redo():
    m = IronCoreMap()
    stack = UndoStack()
    stack.push(AddObjectCommand(m, "obstacles", ObstacleBox("a", 0, 0, 10, 10, 5)))
    stack.push(AddObjectCommand(m, "obstacles", ObstacleBox("b", 1, 1, 10, 10, 5)))
    stack.undo()
    assert stack.can_redo is True
    stack.push(AddObjectCommand(m, "obstacles", ObstacleBox("c", 2, 2, 10, 10, 5)))
    assert stack.can_redo is False
    assert len(m.obstacles) == 2


def test_undo_on_empty_returns_none():
    stack = UndoStack()
    assert stack.undo() is None
    assert stack.redo() is None


def test_limit_drops_oldest():
    m = IronCoreMap()
    stack = UndoStack(limit=3)
    for i in range(5):
        stack.push(AddObjectCommand(m, "obstacles", ObstacleBox(f"o{i}", i, i, 10, 10, 5)))
    assert len(stack) == 3
    for _ in range(3):
        stack.undo()
    assert stack.can_undo is False
    assert len(m.obstacles) == 2


def test_limit_must_be_positive():
    with pytest.raises(ValueError):
        UndoStack(limit=0)


def test_push_applied_does_not_call_apply():
    """push_applied — команда уже применена, apply() не вызывается повторно."""
    m = IronCoreMap()
    stack = UndoStack()
    obs = ObstacleBox("x", 0, 0, 10, 10, 5)
    m.obstacles.append(obs)  # уже применено
    stack.push_applied(AddObjectCommand(m, "obstacles", obs))
    # Должно быть 1, не 2
    assert len(m.obstacles) == 1
