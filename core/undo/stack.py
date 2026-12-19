"""UndoStack: push/push_applied/undo/redo с лимитом."""
from typing import List, Optional

from core.undo.commands import BaseCommand

DEFAULT_LIMIT = 200


class UndoStack:
    """Стек Undo/Redo. Один экземпляр на MainWindow.

    * push(cmd) — выполняет apply() и кладёт в undo-стек;
    * push_applied(cmd) — команда УЖЕ применена (например, кисть применилась
      во время stroke) — не вызывает apply() повторно;
    * undo() — pop из undo, revert(), push в redo;
    * redo() — pop из redo, apply(), push в undo;
    * push после undo — очищает redo-ветку;
    * лимит: при переполнении самый старый undo-элемент выпадает.
    """

    def __init__(self, limit: int = DEFAULT_LIMIT):
        if limit < 1:
            raise ValueError("limit must be >= 1")
        self._limit = limit
        self._undo: List[BaseCommand] = []
        self._redo: List[BaseCommand] = []

    def push(self, cmd: BaseCommand) -> None:
        cmd.apply()
        self._undo.append(cmd)
        self._redo.clear()
        if len(self._undo) > self._limit:
            self._undo.pop(0)

    def push_applied(self, cmd: BaseCommand) -> None:
        """Команда УЖЕ применена — не вызывать apply()."""
        self._undo.append(cmd)
        self._redo.clear()
        if len(self._undo) > self._limit:
            self._undo.pop(0)

    def undo(self) -> Optional[BaseCommand]:
        if not self._undo:
            return None
        cmd = self._undo.pop()
        cmd.revert()
        self._redo.append(cmd)
        return cmd

    def redo(self) -> Optional[BaseCommand]:
        if not self._redo:
            return None
        cmd = self._redo.pop()
        cmd.apply()
        self._undo.append(cmd)
        return cmd

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_name(self) -> str:
        return self._undo[-1].name if self._undo else ""

    @property
    def redo_name(self) -> str:
        return self._redo[-1].name if self._redo else ""

    def __len__(self) -> int:
        return len(self._undo)
