"""StrokeRecorder: один stroke кисти = одна команда undo.

Стратегия:
  * begin()   — снимок всего heightmap в память;
  * expand(bbox) — расширяет union bbox по мере движения кисти;
  * end()     — вычисляет before/after только для union bbox,
                создаёт PaintHeightmapCommand и кладёт в undo_stack
                через push_applied (heightmap уже в состоянии after).
"""
from typing import Optional

import numpy as np

from core.undo.commands import PaintHeightmapCommand


class StrokeRecorder:
    """Записывает один stroke кисти как атомарную команду undo."""

    def __init__(self, heightmap: np.ndarray, undo_stack):
        self._heightmap = heightmap
        self._stack = undo_stack
        self._before_snapshot: Optional[np.ndarray] = None
        self._union_bbox: Optional[tuple] = None
        self._active = False

    @property
    def is_active(self) -> bool:
        return self._active

    def begin(self) -> None:
        self._before_snapshot = self._heightmap.copy()
        self._union_bbox = None
        self._active = True

    def expand(self, bbox: tuple) -> None:
        if not self._active:
            return
        if self._union_bbox is None:
            self._union_bbox = (bbox[0], bbox[1])
            return
        rs1, cs1 = self._union_bbox
        rs2, cs2 = bbox
        rs = slice(min(rs1.start, rs2.start), max(rs1.stop, rs2.stop))
        cs = slice(min(cs1.start, cs2.start), max(cs1.stop, cs2.stop))
        self._union_bbox = (rs, cs)

    def end(self) -> bool:
        if not self._active:
            return False
        self._active = False

        if self._union_bbox is None or self._before_snapshot is None:
            self._before_snapshot = None
            self._union_bbox = None
            return False

        rs, cs = self._union_bbox
        before = self._before_snapshot[rs, cs].copy()
        after = self._heightmap[rs, cs].copy()
        self._before_snapshot = None
        self._union_bbox = None

        if np.array_equal(before, after):
            return False

        cmd = PaintHeightmapCommand(self._heightmap, (rs, cs), before, after)
        self._stack.push_applied(cmd)
        return True

    def cancel(self) -> None:
        if self._before_snapshot is not None:
            self._heightmap[:] = self._before_snapshot
        self._before_snapshot = None
        self._union_bbox = None
        self._active = False
