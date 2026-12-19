"""MapViewport3D реализует контракт ViewportRenderer (без GL)."""
import pytest


def test_viewport_renderer_is_abc():
    from ui.viewport.base import ViewportRenderer
    with pytest.raises(TypeError):
        ViewportRenderer()


def test_camera_state_defaults():
    from ui.viewport.base import CameraState
    cam = CameraState()
    assert cam.distance == 850.0
    assert cam.yaw_deg == 45.0
    assert cam.pitch_deg == 38.0
    assert cam.view_mode == "orbit"


def test_map_viewport_3d_inherits_contract():
    from ui.viewport.gl.viewport import MapViewport3D
    for method in ("set_map", "mark_dirty", "set_camera", "shutdown"):
        assert hasattr(MapViewport3D, method)
    assert callable(MapViewport3D.set_map)
    assert callable(MapViewport3D.shutdown)
