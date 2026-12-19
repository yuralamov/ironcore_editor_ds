"""Матрицы: perspective и look_at без OpenGL."""
import numpy as np
import pytest

from ui.viewport.gl.viewport_math import look_at, perspective


def test_perspective_shape_and_properties():
    m = perspective(55.0, 16.0 / 9.0, 1.0, 6000.0)
    assert m.shape == (4, 4)
    assert m.dtype == np.float32
    assert m[3, 2] == -1.0
    m_narrow = perspective(30.0, 16.0 / 9.0, 1.0, 6000.0)
    assert m_narrow[1, 1] > m[1, 1]


def test_perspective_degenerate_aspect_no_nan():
    m = perspective(55.0, 0.0, 1.0, 6000.0)
    assert np.all(np.isfinite(m))


def test_look_at_identity_when_eye_on_plus_z():
    eye = np.array([0.0, 0.0, 5.0], dtype=np.float32)
    target = np.array([0.0, 0.0, 0.0], dtype=np.float32)
    up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    m = look_at(eye, target, up)
    origin_view = m @ np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32)
    assert origin_view[2] == pytest.approx(-5.0)
    eye_view = m @ np.array([0.0, 0.0, 5.0, 1.0], dtype=np.float32)
    assert eye_view[2] == pytest.approx(0.0, abs=1e-5)


def test_look_at_orthonormal_rotation_block():
    eye = np.array([3.0, 4.0, 5.0], dtype=np.float32)
    target = np.array([0.0, 0.0, 0.0], dtype=np.float32)
    up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    m = look_at(eye, target, up)
    R = m[:3, :3]
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-5)
    assert float(np.linalg.det(R)) == pytest.approx(1.0, abs=1e-5)


def test_look_at_collinear_up_does_not_produce_nan():
    eye = np.array([0.0, 5.0, 0.0], dtype=np.float32)
    target = np.array([0.0, 0.0, 0.0], dtype=np.float32)
    up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    m = look_at(eye, target, up)
    assert np.all(np.isfinite(m))
