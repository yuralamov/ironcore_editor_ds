"""surface_mask.bin: заголовок 16 байт (ICSM + cols + rows + step_mm)."""
import struct

import numpy as np

from core.exporters.mask_bin import (
    MASK_HEADER_FMT, MASK_HEADER_SIZE, save_surface_mask_bin,
)


def test_header_size_is_16(tmp_path):
    mask = np.ones((100, 100), dtype=np.uint8)
    path = tmp_path / "m.bin"
    save_surface_mask_bin(str(path), mask, step_m=5)

    data = path.read_bytes()
    assert len(data) >= MASK_HEADER_SIZE

    magic, cols, rows, step_mm = struct.unpack(MASK_HEADER_FMT, data[:16])
    assert magic == b"ICSM"
    assert cols == 100
    assert rows == 100
    assert step_mm == 5000


def test_step_mm_is_not_lost(tmp_path):
    mask = np.ones((50, 50), dtype=np.uint8)
    path = tmp_path / "m.bin"
    save_surface_mask_bin(str(path), mask, step_m=10)

    data = path.read_bytes()
    assert len(data) == 16 + 50 * 50
    assert data[16] == 1


def test_body_size_matches_rows_cols(tmp_path):
    mask = np.full((64, 96), 3, dtype=np.uint8)
    path = tmp_path / "m.bin"
    save_surface_mask_bin(str(path), mask, step_m=5)
    data = path.read_bytes()
    magic, cols, rows, step_mm = struct.unpack("<4sIII", data[:16])
    assert cols == 96
    assert rows == 64
    assert len(data) == 16 + 64 * 96
