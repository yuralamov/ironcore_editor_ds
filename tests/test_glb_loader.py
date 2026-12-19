"""Загрузчик .glb: кэш, fallback при отсутствии файла."""
import os

import pytest


def test_load_glb_missing_file_returns_none():
    from ui.viewport.gl.mesh_builder import _load_glb_mesh
    assert _load_glb_mesh("/nonexistent/path/to/model.glb") is None


def test_load_glb_if_exists():
    """Если pine_tree_lod0.glb есть — загружается и содержит вершины."""
    from ui.viewport.gl.mesh_builder import _load_glb_mesh
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    path = os.path.join(root, "data", "assets", "models", "env", "pine_tree_lod0.glb")
    if not os.path.exists(path):
        pytest.skip("pine_tree_lod0.glb отсутствует")
    mesh = _load_glb_mesh(path)
    assert mesh is not None
    assert mesh.vertex_count > 0
    assert mesh.layout == [(0, 3), (1, 3), (2, 3)]


def test_load_glb_cached():
    """Повторный вызов возвращает тот же объект из кэша."""
    from ui.viewport.gl.mesh_builder import _load_glb_mesh
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    path = os.path.join(root, "data", "assets", "models", "env", "pine_tree_lod0.glb")
    if not os.path.exists(path):
        pytest.skip("pine_tree_lod0.glb отсутствует")
    a = _load_glb_mesh(path)
    b = _load_glb_mesh(path)
    assert a is b
